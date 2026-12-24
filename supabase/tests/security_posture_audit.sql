-- Read-only security posture audit for IPBOY Ad Intelligence.
-- Run in the Supabase SQL Editor after all migrations have been applied.
-- Each row is a check. Any status='FAIL' requires investigation before production use.
-- This checks database configuration; it does NOT replace two-user live RLS tests.

WITH required_tables(table_name) AS (
    VALUES ('organizations'), ('organization_members'), ('campaign_daily_metrics')
),
table_checks AS (
    SELECT
        'RLS enabled: ' || t.table_name AS check_name,
        CASE WHEN COALESCE(c.relrowsecurity, false) THEN 'PASS' ELSE 'FAIL' END AS status,
        CASE WHEN COALESCE(c.relrowsecurity, false) THEN 'RLS is enabled' ELSE 'RLS IS DISABLED OR TABLE IS MISSING' END AS details
    FROM required_tables t
    LEFT JOIN pg_namespace n ON n.nspname = 'public'
    LEFT JOIN pg_class c ON c.relnamespace = n.oid AND c.relname = t.table_name
),
anon_grants AS (
    SELECT
        'No anon table privileges: ' || t.table_name AS check_name,
        CASE WHEN has_table_privilege('anon', 'public.' || t.table_name, 'SELECT')
                   OR has_table_privilege('anon', 'public.' || t.table_name, 'INSERT')
                   OR has_table_privilege('anon', 'public.' || t.table_name, 'UPDATE')
                   OR has_table_privilege('anon', 'public.' || t.table_name, 'DELETE')
             THEN 'FAIL' ELSE 'PASS' END AS status,
        'anon must not directly read or mutate tenant tables' AS details
    FROM required_tables t
),
member_write_grants AS (
    SELECT
        'No direct authenticated membership writes' AS check_name,
        CASE WHEN has_table_privilege('authenticated', 'public.organization_members', 'INSERT')
                   OR has_table_privilege('authenticated', 'public.organization_members', 'UPDATE')
                   OR has_table_privilege('authenticated', 'public.organization_members', 'DELETE')
             THEN 'FAIL' ELSE 'PASS' END AS status,
        'Membership mutations must use authorized RPCs' AS details
),
policy_checks AS (
    SELECT
        'RLS policy exists: ' || t.table_name AS check_name,
        CASE WHEN count(p.policyname) > 0 THEN 'PASS' ELSE 'FAIL' END AS status,
        'Policies found: ' || count(p.policyname)::text AS details
    FROM required_tables t
    LEFT JOIN pg_policies p ON p.schemaname = 'public' AND p.tablename = t.table_name
    GROUP BY t.table_name
),
expected_policies(table_name, policyname, cmd) AS (
    VALUES
      ('organizations', 'members or creator can read organizations', 'SELECT'),
      ('organizations', 'owners can update organizations', 'UPDATE'),
      ('organization_members', 'members can read memberships in their org', 'SELECT'),
      ('campaign_daily_metrics', 'members can read campaign metrics in their org', 'SELECT'),
      ('campaign_daily_metrics', 'editors can add campaign metrics', 'INSERT'),
      ('campaign_daily_metrics', 'owners and admins can update campaign metrics', 'UPDATE'),
      ('campaign_daily_metrics', 'owners and admins can delete campaign metrics', 'DELETE')
),
expected_policy_checks AS (
    SELECT
        'Expected policy: ' || e.table_name || '.' || e.policyname AS check_name,
        CASE WHEN p.policyname IS NOT NULL
                   AND e.cmd = p.cmd
                   AND 'authenticated' = ANY(p.roles)
             THEN 'PASS' ELSE 'FAIL' END AS status,
        CASE WHEN p.policyname IS NULL THEN 'Policy missing'
             ELSE 'Found command=' || p.cmd || ', roles=' || p.roles::text END AS details
    FROM expected_policies e
    LEFT JOIN pg_policies p
      ON p.schemaname = 'public'
     AND p.tablename = e.table_name
     AND p.policyname = e.policyname
),
rpc_checks AS (
    SELECT
        'Authenticated RPC exists and callable: ' || f.signature AS check_name,
        CASE WHEN p.oid IS NOT NULL
                  AND has_function_privilege('authenticated', p.oid, 'EXECUTE')
                  AND NOT has_function_privilege('anon', p.oid, 'EXECUTE')
             THEN 'PASS' ELSE 'FAIL' END AS status,
        'Authenticated should execute; anon should not' AS details
    FROM (VALUES
        ('public.create_organization_and_owner(text)'),
        ('public.import_campaign_metrics_atomic(uuid,text,jsonb)'),
        ('public.manage_org_member_add_by_email(uuid,text,text)'),
        ('public.get_org_members(uuid)')
    ) AS f(signature)
    LEFT JOIN pg_proc p ON p.oid = to_regprocedure(f.signature)
),
function_search_path_checks AS (
    SELECT
        'Safe search_path: ' || p.oid::regprocedure::text AS check_name,
        CASE WHEN EXISTS (
            SELECT 1
              FROM unnest(COALESCE(p.proconfig, ARRAY[]::text[])) AS setting
             WHERE setting IN ('search_path=', 'search_path=""')
        ) THEN 'PASS' ELSE 'FAIL' END AS status,
        'SECURITY DEFINER helpers/RPCs should pin search_path to empty and schema-qualify objects' AS details
    FROM pg_proc p
    JOIN pg_namespace n ON n.oid = p.pronamespace
    WHERE n.nspname = 'public'
      AND p.prosecdef
      AND p.proname IN (
        'is_org_member', 'has_org_role', 'create_organization_and_owner',
        'manage_org_member_add', 'manage_org_member_update',
        'manage_org_member_remove', 'manage_org_member_add_by_email',
        'get_org_members', 'import_campaign_metrics_atomic',
        'import_campaign_metrics_idempotent'
      )
)
SELECT * FROM table_checks
UNION ALL SELECT * FROM anon_grants
UNION ALL SELECT * FROM member_write_grants
UNION ALL SELECT * FROM policy_checks
UNION ALL SELECT * FROM expected_policy_checks
UNION ALL SELECT * FROM rpc_checks
UNION ALL SELECT * FROM function_search_path_checks
ORDER BY status, check_name;
