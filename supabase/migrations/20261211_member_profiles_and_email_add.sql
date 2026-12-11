-- Member directory, display names and email-based member addition.
-- Run in Supabase SQL Editor before deploying the matching app version.
BEGIN;

CREATE TABLE IF NOT EXISTS public.user_profiles (
    user_id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    first_name text NOT NULL CHECK (char_length(trim(first_name)) BETWEEN 1 AND 80),
    last_name text NOT NULL CHECK (char_length(trim(last_name)) BETWEEN 1 AND 80),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE public.user_profiles ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.user_profiles FROM PUBLIC, anon, authenticated;
GRANT SELECT ON TABLE public.user_profiles TO authenticated;

CREATE OR REPLACE FUNCTION public.sync_user_profile_from_auth()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
    v_first text := trim(coalesce(NEW.raw_user_meta_data ->> 'first_name', ''));
    v_last text := trim(coalesce(NEW.raw_user_meta_data ->> 'last_name', ''));
BEGIN
    IF v_first = '' THEN v_first := 'Novo'; END IF;
    IF v_last = '' THEN v_last := 'Membro'; END IF;
    INSERT INTO public.user_profiles (user_id, first_name, last_name)
    VALUES (NEW.id, left(v_first, 80), left(v_last, 80))
    ON CONFLICT (user_id) DO UPDATE
      SET first_name = EXCLUDED.first_name,
          last_name = EXCLUDED.last_name,
          updated_at = now();
    RETURN NEW;
END;
$function$;

DROP TRIGGER IF EXISTS on_auth_user_profile_created ON auth.users;
CREATE TRIGGER on_auth_user_profile_created
AFTER INSERT OR UPDATE OF raw_user_meta_data ON auth.users
FOR EACH ROW EXECUTE FUNCTION public.sync_user_profile_from_auth();

-- Backfill existing accounts; users created before this feature get a safe fallback
-- until they update their profile or register again with their chosen name.
INSERT INTO public.user_profiles (user_id, first_name, last_name)
SELECT u.id,
       left(coalesce(nullif(trim(u.raw_user_meta_data ->> 'first_name'), ''), 'Membro'), 80),
       left(coalesce(nullif(trim(u.raw_user_meta_data ->> 'last_name'), ''), 'sem nome'), 80)
FROM auth.users AS u
ON CONFLICT (user_id) DO NOTHING;

CREATE OR REPLACE FUNCTION public.get_org_members(target_org uuid)
RETURNS TABLE(user_id uuid, display_name text, role text)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
    caller_id uuid := auth.uid();
BEGIN
    IF caller_id IS NULL THEN
        RAISE EXCEPTION 'Authentication required' USING ERRCODE = '28000';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM public.organization_members m
        WHERE m.organization_id = target_org AND m.user_id = caller_id
    ) THEN
        RAISE EXCEPTION 'Not a member of this organization' USING ERRCODE = '42501';
    END IF;
    RETURN QUERY
    SELECT m.user_id,
           trim(coalesce(p.first_name, 'Membro') || ' ' || coalesce(p.last_name, 'sem nome')) AS display_name,
           m.role
    FROM public.organization_members m
    LEFT JOIN public.user_profiles p ON p.user_id = m.user_id
    WHERE m.organization_id = target_org
    ORDER BY lower(coalesce(p.first_name, '')), lower(coalesce(p.last_name, ''));
END;
$function$;

REVOKE ALL ON FUNCTION public.get_org_members(uuid) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.get_org_members(uuid) TO authenticated;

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
    target_user_id uuid;
BEGIN
    IF auth.uid() IS NULL THEN
        RAISE EXCEPTION 'Authentication required' USING ERRCODE = '28000';
    END IF;
    IF target_email IS NULL OR length(trim(target_email)) < 3 OR length(trim(target_email)) > 320 THEN
        RAISE EXCEPTION 'A valid email address is required' USING ERRCODE = '22023';
    END IF;
    SELECT u.id INTO target_user_id
    FROM auth.users u
    WHERE lower(u.email) = lower(trim(target_email))
    LIMIT 1;
    IF target_user_id IS NULL THEN
        RAISE EXCEPTION 'No registered account found for this email' USING ERRCODE = 'P0002';
    END IF;
    PERFORM public.manage_org_member_add(target_org, target_user_id, target_role);
END;
$function$;

REVOKE ALL ON FUNCTION public.manage_org_member_add_by_email(uuid, text, text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.manage_org_member_add_by_email(uuid, text, text) TO authenticated;

-- The profile table is not directly readable through PostgREST; names are exposed
-- only by get_org_members after the caller's membership is checked.
CREATE POLICY "users can read own profile" ON public.user_profiles
FOR SELECT TO authenticated USING (user_id = (SELECT auth.uid()));


CREATE OR REPLACE FUNCTION public.get_my_profile()
RETURNS TABLE(first_name text, last_name text)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
BEGIN
    IF auth.uid() IS NULL THEN
        RAISE EXCEPTION 'Authentication required' USING ERRCODE = '28000';
    END IF;
    RETURN QUERY
    SELECT p.first_name, p.last_name
    FROM public.user_profiles p
    WHERE p.user_id = auth.uid();
END;
$function$;

REVOKE ALL ON FUNCTION public.get_my_profile() FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.get_my_profile() TO authenticated;

CREATE OR REPLACE FUNCTION public.update_my_profile(new_first_name text, new_last_name text)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
    caller_id uuid := auth.uid();
    v_first text := trim(coalesce(new_first_name, ''));
    v_last text := trim(coalesce(new_last_name, ''));
BEGIN
    IF caller_id IS NULL THEN
        RAISE EXCEPTION 'Authentication required' USING ERRCODE = '28000';
    END IF;
    IF char_length(v_first) NOT BETWEEN 1 AND 80
       OR char_length(v_last) NOT BETWEEN 1 AND 80 THEN
        RAISE EXCEPTION 'First and last name must contain 1 to 80 characters' USING ERRCODE = '22023';
    END IF;
    INSERT INTO public.user_profiles(user_id, first_name, last_name, updated_at)
    VALUES (caller_id, v_first, v_last, now())
    ON CONFLICT (user_id) DO UPDATE
      SET first_name = EXCLUDED.first_name,
          last_name = EXCLUDED.last_name,
          updated_at = now();
END;
$function$;

REVOKE ALL ON FUNCTION public.update_my_profile(text, text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.update_my_profile(text, text) TO authenticated;

COMMIT;
