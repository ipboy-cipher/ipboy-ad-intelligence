-- IPBOY Ad Intelligence: explicitly harden tenant table and atomic import RPC grants.
-- Apply through the normal Supabase migration process after reviewing and backing up.
-- RLS policies remain the row-level enforcement layer for authenticated users.

BEGIN;

REVOKE ALL PRIVILEGES ON TABLE
    public.organizations,
    public.organization_members,
    public.campaign_daily_metrics
FROM PUBLIC, anon;

GRANT SELECT ON TABLE public.organizations TO authenticated;
GRANT UPDATE (name) ON TABLE public.organizations TO authenticated;

GRANT SELECT ON TABLE public.organization_members TO authenticated;
-- No direct INSERT/UPDATE/DELETE for memberships: use authorized RPCs.

GRANT SELECT, INSERT, UPDATE, DELETE
ON TABLE public.campaign_daily_metrics TO authenticated;

CREATE OR REPLACE FUNCTION public.import_campaign_metrics_atomic(
    target_org uuid,
    target_source_filename text,
    rows_payload jsonb
)
RETURNS integer
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = ''
AS $function$
DECLARE
    inserted_count integer;
BEGIN
    IF auth.uid() IS NULL THEN
        RAISE EXCEPTION 'Authentication required' USING ERRCODE = '28000';
    END IF;
    IF target_org IS NULL THEN
        RAISE EXCEPTION 'Organization is required' USING ERRCODE = '22023';
    END IF;
    IF rows_payload IS NULL
       OR jsonb_typeof(rows_payload) <> 'array'
       OR jsonb_array_length(rows_payload) < 1
       OR jsonb_array_length(rows_payload) > 5000 THEN
        RAISE EXCEPTION 'Import must contain between 1 and 5000 rows'
            USING ERRCODE = '22023';
    END IF;
    IF NOT public.has_org_role(target_org, ARRAY['owner', 'admin', 'analyst']::text[]) THEN
        RAISE EXCEPTION 'Insufficient organization permissions'
            USING ERRCODE = '42501';
    END IF;

    INSERT INTO public.campaign_daily_metrics (
        organization_id, uploaded_by, source_filename, date, campaign,
        spend, impressions, clicks, conversions, revenue
    )
    SELECT target_org, auth.uid(),
           left(coalesce(target_source_filename, 'import'), 240),
           row_data.date, left(trim(row_data.campaign), 240),
           row_data.spend, row_data.impressions, row_data.clicks,
           row_data.conversions, row_data.revenue
    FROM jsonb_to_recordset(rows_payload) AS row_data(
        date date, campaign text, spend numeric, impressions bigint,
        clicks bigint, conversions numeric, revenue numeric
    );

    GET DIAGNOSTICS inserted_count = ROW_COUNT;
    RETURN inserted_count;
END;
$function$;

REVOKE ALL ON FUNCTION public.import_campaign_metrics_atomic(uuid, text, jsonb)
    FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.import_campaign_metrics_atomic(uuid, text, jsonb)
    TO authenticated;

COMMIT;
