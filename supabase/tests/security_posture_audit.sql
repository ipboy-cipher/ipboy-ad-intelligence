-- Read-only security posture audit for IPBOY Ad Intelligence.
-- Run in the Supabase SQL Editor after all migrations have been applied.
-- Each row is a check. Any status='FAIL' requires investigation before production use.

WITH required_tables(table_name) AS (
    VALUES ('organizations'), ('organization_members'), ('campaign_daily_metrics')
),
table_checks AS (
    SELECT
        'RLS enabled: ' || t.table_name AS check_name,
        CASE WHEN c.relrowsecurity THEN 'PASS' ELSE 'FAIL' END AS status,
        CASE WHEN c.relrowsecurity THEN 'RLS is enabled' ELSE 'RLS IS DISABLED' END AS details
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
)
SELECT * FROM table_checks
UNION ALL SELECT * FROM anon_grants
UNION ALL SELECT * FROM member_write_grants
UNION ALL SELECT * FROM policy_checks
UNION ALL SELECT * FROM rpc_checks
ORDER BY status DESC, check_name;
