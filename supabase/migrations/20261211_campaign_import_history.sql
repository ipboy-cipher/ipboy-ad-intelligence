-- Phase 5: organization-scoped import history.
-- The batch table remains inaccessible directly; users query history through this guarded RPC.

BEGIN;

CREATE OR REPLACE FUNCTION public.get_campaign_import_history(target_org uuid)
RETURNS TABLE (
    source_filename text,
    rows_inserted integer,
    imported_at timestamptz
)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
BEGIN
    IF auth.uid() IS NULL THEN
        RAISE EXCEPTION 'Authentication required' USING ERRCODE = '28000';
    END IF;

    IF target_org IS NULL OR NOT public.is_org_member(target_org) THEN
        RAISE EXCEPTION 'Organization membership required' USING ERRCODE = '42501';
    END IF;

    RETURN QUERY
    SELECT b.source_filename, b.rows_inserted, b.created_at
    FROM public.campaign_import_batches AS b
    WHERE b.organization_id = target_org
    ORDER BY b.created_at DESC
    LIMIT 100;
END;
$function$;

REVOKE ALL ON FUNCTION public.get_campaign_import_history(uuid) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.get_campaign_import_history(uuid) TO authenticated;

COMMIT;
