-- Prevent email enumeration through manage_org_member_add_by_email().
-- Authorization is checked before auth.users is queried.
-- Apply through the normal migration process after reviewing in a non-production environment.

BEGIN;

CREATE OR REPLACE FUNCTION public.manage_org_member_add_by_email(
    target_org uuid,
    target_email text,
    target_role text
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
    caller_id uuid := auth.uid();
    caller_role text;
    target_user_id uuid;
    normalized_email text := lower(trim(coalesce(target_email, '')));
BEGIN
    IF caller_id IS NULL THEN
        RAISE EXCEPTION 'Authentication required'
            USING ERRCODE = '28000';
    END IF;

    IF target_org IS NULL THEN
        RAISE EXCEPTION 'Organization is required'
            USING ERRCODE = '22023';
    END IF;

    IF target_role IS NULL
       OR target_role NOT IN ('owner', 'admin', 'analyst', 'viewer') THEN
        RAISE EXCEPTION 'Invalid organization role'
            USING ERRCODE = '22023';
    END IF;

    -- Authorize the caller before querying auth.users, so unauthorized callers
    -- cannot distinguish registered addresses from unregistered addresses.
    SELECT m.role
      INTO caller_role
      FROM public.organization_members AS m
     WHERE m.organization_id = target_org
       AND m.user_id = caller_id;

    IF caller_role IS NULL THEN
        RAISE EXCEPTION 'Insufficient organization permissions'
            USING ERRCODE = '42501';
    END IF;

    IF caller_role = 'admin' THEN
        IF target_role NOT IN ('analyst', 'viewer') THEN
            RAISE EXCEPTION 'Admins may only add analyst or viewer members'
                USING ERRCODE = '42501';
        END IF;
    ELSIF caller_role <> 'owner' THEN
        RAISE EXCEPTION 'Insufficient organization permissions'
            USING ERRCODE = '42501';
    END IF;

    IF char_length(normalized_email) < 3
       OR char_length(normalized_email) > 320 THEN
        RAISE EXCEPTION 'A valid email address is required'
            USING ERRCODE = '22023';
    END IF;

    SELECT u.id
      INTO target_user_id
      FROM auth.users AS u
     WHERE lower(u.email) = normalized_email
     LIMIT 1;

    IF target_user_id IS NULL THEN
        -- This response is only reached after the caller is authorized for
        -- this organization and allowed to assign the requested role.
        RAISE EXCEPTION 'No registered account found for this email'
            USING ERRCODE = 'P0002';
    END IF;

    -- Keep the lower-level RPC as the final authorization and mutation gate.
    PERFORM public.manage_org_member_add(
        target_org,
        target_user_id,
        target_role
    );
END;
$function$;

REVOKE ALL ON FUNCTION public.manage_org_member_add_by_email(uuid, text, text)
    FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.manage_org_member_add_by_email(uuid, text, text)
    TO authenticated;

COMMIT;
