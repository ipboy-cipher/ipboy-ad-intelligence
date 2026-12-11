-- IPBOY AD INTELLIGENCE
-- Harden organization member management.
-- Apply after reviewing the migration and taking a Supabase database backup.
-- This migration keeps member SELECT access and campaign dashboard policies intact.
-- Member mutations must go through the authenticated SECURITY DEFINER RPCs below.

BEGIN;

-- Keep the owner-recovery path from bypassing the new member-management
-- hierarchy: repair only a truly orphaned organization (zero memberships).
-- If the creator is already a member, do not change their role. If other
-- memberships exist and the creator is absent, require normal owner-managed recovery.
CREATE OR REPLACE FUNCTION public.create_organization_and_owner(organization_name text)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
    caller_id uuid := auth.uid();
    normalized_name text := trim(organization_name);
    v_organization_id uuid;
BEGIN
    IF caller_id IS NULL THEN
        RAISE EXCEPTION 'Authentication required' USING ERRCODE = '28000';
    END IF;

    IF normalized_name IS NULL
       OR char_length(normalized_name) < 2
       OR char_length(normalized_name) > 120 THEN
        RAISE EXCEPTION 'Organization name must contain 2 to 120 characters'
            USING ERRCODE = '22023';
    END IF;

    SELECT o.id
      INTO v_organization_id
      FROM public.organizations AS o
     WHERE o.created_by = caller_id
       AND lower(o.name) = lower(normalized_name)
     ORDER BY o.created_at DESC
     LIMIT 1
     FOR UPDATE;

    IF v_organization_id IS NOT NULL THEN
        -- A current membership must never be promoted by this recovery RPC.
        IF EXISTS (
            SELECT 1
              FROM public.organization_members AS m
             WHERE m.organization_id = v_organization_id
               AND m.user_id = caller_id
        ) THEN
            RETURN v_organization_id;
        END IF;

        -- Recover only a fully orphaned organization, not one that has an
        -- established membership hierarchy.
        IF EXISTS (
            SELECT 1
              FROM public.organization_members AS m
             WHERE m.organization_id = v_organization_id
        ) THEN
            RAISE EXCEPTION 'Organization already has members; owner recovery requires an existing owner'
                USING ERRCODE = '42501';
        END IF;
    ELSE
        INSERT INTO public.organizations (name, created_by)
        VALUES (normalized_name, caller_id)
        RETURNING id INTO v_organization_id;
    END IF;

    INSERT INTO public.organization_members (organization_id, user_id, role)
    VALUES (v_organization_id, caller_id, 'owner')
    ON CONFLICT (organization_id, user_id) DO NOTHING;

    RETURN v_organization_id;
END;
$function$;

REVOKE ALL ON FUNCTION public.create_organization_and_owner(text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.create_organization_and_owner(text) TO authenticated;

-- Serialize all membership-management operations for a given organization by
-- locking its organizations row before checking actor privileges or owner count.
CREATE OR REPLACE FUNCTION public.manage_org_member_add(
    target_org uuid,
    target_user uuid,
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
    locked_org uuid;
BEGIN
    IF caller_id IS NULL THEN
        RAISE EXCEPTION 'Authentication required' USING ERRCODE = '28000';
    END IF;

    IF target_org IS NULL OR target_user IS NULL THEN
        RAISE EXCEPTION 'Organization and user are required' USING ERRCODE = '22023';
    END IF;

    IF target_role IS NULL OR target_role NOT IN ('owner', 'admin', 'analyst', 'viewer') THEN
        RAISE EXCEPTION 'Invalid organization role' USING ERRCODE = '22023';
    END IF;

    SELECT o.id
      INTO locked_org
      FROM public.organizations AS o
     WHERE o.id = target_org
     FOR UPDATE;

    IF locked_org IS NULL THEN
        RAISE EXCEPTION 'Organization not found' USING ERRCODE = 'P0002';
    END IF;

    SELECT m.role
      INTO caller_role
      FROM public.organization_members AS m
     WHERE m.organization_id = target_org
       AND m.user_id = caller_id;

    IF caller_role IS NULL THEN
        RAISE EXCEPTION 'Not a member of this organization' USING ERRCODE = '42501';
    END IF;

    IF caller_role = 'owner' THEN
        -- Owners may assign any supported role.
        NULL;
    ELSIF caller_role = 'admin' THEN
        -- Admins cannot grant owner/admin privileges.
        IF target_role NOT IN ('analyst', 'viewer') THEN
            RAISE EXCEPTION 'Admins may only add analyst or viewer members' USING ERRCODE = '42501';
        END IF;
    ELSE
        RAISE EXCEPTION 'Insufficient organization permissions' USING ERRCODE = '42501';
    END IF;

    INSERT INTO public.organization_members (organization_id, user_id, role)
    VALUES (target_org, target_user, target_role);
EXCEPTION
    WHEN unique_violation THEN
        RAISE EXCEPTION 'User is already a member of this organization' USING ERRCODE = '23505';
END;
$function$;


CREATE OR REPLACE FUNCTION public.manage_org_member_update(
    target_org uuid,
    target_user uuid,
    new_role text
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
    caller_id uuid := auth.uid();
    caller_role text;
    current_target_role text;
    locked_org uuid;
    owner_count bigint;
BEGIN
    IF caller_id IS NULL THEN
        RAISE EXCEPTION 'Authentication required' USING ERRCODE = '28000';
    END IF;

    IF target_org IS NULL OR target_user IS NULL THEN
        RAISE EXCEPTION 'Organization and user are required' USING ERRCODE = '22023';
    END IF;

    IF new_role IS NULL OR new_role NOT IN ('owner', 'admin', 'analyst', 'viewer') THEN
        RAISE EXCEPTION 'Invalid organization role' USING ERRCODE = '22023';
    END IF;

    SELECT o.id
      INTO locked_org
      FROM public.organizations AS o
     WHERE o.id = target_org
     FOR UPDATE;

    IF locked_org IS NULL THEN
        RAISE EXCEPTION 'Organization not found' USING ERRCODE = 'P0002';
    END IF;

    SELECT m.role
      INTO caller_role
      FROM public.organization_members AS m
     WHERE m.organization_id = target_org
       AND m.user_id = caller_id;

    IF caller_role IS NULL THEN
        RAISE EXCEPTION 'Not a member of this organization' USING ERRCODE = '42501';
    END IF;

    SELECT m.role
      INTO current_target_role
      FROM public.organization_members AS m
     WHERE m.organization_id = target_org
       AND m.user_id = target_user
     FOR UPDATE;

    IF current_target_role IS NULL THEN
        RAISE EXCEPTION 'Target user is not a member of this organization' USING ERRCODE = 'P0002';
    END IF;

    IF caller_role = 'owner' THEN
        IF current_target_role = 'owner' AND new_role <> 'owner' THEN
            SELECT count(*)
              INTO owner_count
              FROM public.organization_members AS m
             WHERE m.organization_id = target_org
               AND m.role = 'owner';

            IF owner_count <= 1 THEN
                RAISE EXCEPTION 'Cannot demote the last owner' USING ERRCODE = '23514';
            END IF;
        END IF;
    ELSIF caller_role = 'admin' THEN
        -- Admins may only manage non-privileged analyst/viewer memberships.
        IF current_target_role NOT IN ('analyst', 'viewer')
           OR new_role NOT IN ('analyst', 'viewer') THEN
            RAISE EXCEPTION 'Admins cannot change owner/admin privileges' USING ERRCODE = '42501';
        END IF;
    ELSE
        RAISE EXCEPTION 'Insufficient organization permissions' USING ERRCODE = '42501';
    END IF;

    UPDATE public.organization_members
       SET role = new_role
     WHERE organization_id = target_org
       AND user_id = target_user;
END;
$function$;


CREATE OR REPLACE FUNCTION public.manage_org_member_remove(
    target_org uuid,
    target_user uuid
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
    caller_id uuid := auth.uid();
    caller_role text;
    target_role text;
    locked_org uuid;
    owner_count bigint;
BEGIN
    IF caller_id IS NULL THEN
        RAISE EXCEPTION 'Authentication required' USING ERRCODE = '28000';
    END IF;

    IF target_org IS NULL OR target_user IS NULL THEN
        RAISE EXCEPTION 'Organization and user are required' USING ERRCODE = '22023';
    END IF;

    SELECT o.id
      INTO locked_org
      FROM public.organizations AS o
     WHERE o.id = target_org
     FOR UPDATE;

    IF locked_org IS NULL THEN
        RAISE EXCEPTION 'Organization not found' USING ERRCODE = 'P0002';
    END IF;

    SELECT m.role
      INTO caller_role
      FROM public.organization_members AS m
     WHERE m.organization_id = target_org
       AND m.user_id = caller_id;

    IF caller_role IS NULL THEN
        RAISE EXCEPTION 'Not a member of this organization' USING ERRCODE = '42501';
    END IF;

    SELECT m.role
      INTO target_role
      FROM public.organization_members AS m
     WHERE m.organization_id = target_org
       AND m.user_id = target_user
     FOR UPDATE;

    IF target_role IS NULL THEN
        RAISE EXCEPTION 'Target user is not a member of this organization' USING ERRCODE = 'P0002';
    END IF;

    IF caller_role = 'owner' THEN
        IF target_role = 'owner' THEN
            SELECT count(*)
              INTO owner_count
              FROM public.organization_members AS m
             WHERE m.organization_id = target_org
               AND m.role = 'owner';

            IF owner_count <= 1 THEN
                RAISE EXCEPTION 'Cannot remove the last owner' USING ERRCODE = '23514';
            END IF;
        END IF;
    ELSIF caller_role = 'admin' THEN
        IF target_role NOT IN ('analyst', 'viewer') THEN
            RAISE EXCEPTION 'Admins cannot remove owner/admin members' USING ERRCODE = '42501';
        END IF;
    ELSE
        RAISE EXCEPTION 'Insufficient organization permissions' USING ERRCODE = '42501';
    END IF;

    DELETE FROM public.organization_members
     WHERE organization_id = target_org
       AND user_id = target_user;
END;
$function$;


-- Remove legacy direct-mutation policies. RLS remains enabled; membership reads
-- continue through the existing "members can read memberships in their org" policy.
DROP POLICY IF EXISTS "creator can add self as owner" ON public.organization_members;
DROP POLICY IF EXISTS "owners and admins can add members" ON public.organization_members;
DROP POLICY IF EXISTS "owners and admins can update memberships" ON public.organization_members;
DROP POLICY IF EXISTS "owners and admins can remove memberships" ON public.organization_members;

-- Do not allow direct table writes to bypass the serialized RPC checks.
REVOKE INSERT, UPDATE, DELETE
    ON TABLE public.organization_members
    FROM PUBLIC, anon, authenticated;

GRANT SELECT ON TABLE public.organization_members TO authenticated;

-- Prevent administrators from changing organizations.created_by to themselves.
-- Keep the existing name-edit capability while denying direct writes to identity fields.
REVOKE UPDATE ON TABLE public.organizations FROM PUBLIC, anon, authenticated;
GRANT UPDATE (name) ON TABLE public.organizations TO authenticated;

-- RPCs are the only authenticated mutation path for organization memberships.
REVOKE ALL ON FUNCTION public.manage_org_member_add(uuid, uuid, text) FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.manage_org_member_update(uuid, uuid, text) FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.manage_org_member_remove(uuid, uuid) FROM PUBLIC, anon;

GRANT EXECUTE ON FUNCTION public.manage_org_member_add(uuid, uuid, text) TO authenticated;
GRANT EXECUTE ON FUNCTION public.manage_org_member_update(uuid, uuid, text) TO authenticated;
GRANT EXECUTE ON FUNCTION public.manage_org_member_remove(uuid, uuid) TO authenticated;

COMMIT;

-- Post-migration checks (run separately in the SQL Editor):
-- 1) Confirm RLS is still enabled:
-- SELECT relname, relrowsecurity FROM pg_class
-- WHERE oid IN ('public.organization_members'::regclass);
--
-- 2) Confirm only the SELECT policy remains on organization_members:
-- SELECT policyname, cmd, roles, qual, with_check
-- FROM pg_policies
-- WHERE schemaname = 'public' AND tablename = 'organization_members'
-- ORDER BY policyname;
--
-- 3) Confirm function ACLs and safe search_path:
-- SELECT p.proname, p.prosecdef, p.proconfig, p.proacl
-- FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
-- WHERE n.nspname = 'public'
--   AND p.proname IN ('manage_org_member_add','manage_org_member_update','manage_org_member_remove');
--
-- Note: Existing application code that directly inserts/updates/deletes
-- organization_members must be changed to call these RPCs. Current dashboard
-- read paths and create_organization_and_owner remain compatible.
