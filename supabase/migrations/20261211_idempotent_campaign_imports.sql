-- Phase 4: idempotent campaign imports.
-- A repeated organization + filename + exact normalized payload is a no-op.
-- Corrected payloads create a new fingerprint, even when the filename is unchanged.

BEGIN;

CREATE TABLE IF NOT EXISTS public.campaign_import_batches (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id uuid NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
    uploaded_by uuid NOT NULL REFERENCES auth.users(id) ON DELETE RESTRICT,
    source_filename text NOT NULL,
    content_hash text NOT NULL,
    rows_inserted integer NOT NULL DEFAULT 0 CHECK (rows_inserted >= 0),
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT campaign_import_batches_org_hash_unique UNIQUE (organization_id, content_hash)
);

ALTER TABLE public.campaign_import_batches ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.campaign_import_batches FROM PUBLIC, anon, authenticated;

CREATE OR REPLACE FUNCTION public.import_campaign_metrics_idempotent(
    target_org uuid,
    target_source_filename text,
    rows_payload jsonb
)
RETURNS integer
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
    inserted_count integer;
    batch_id uuid;
    normalized_filename text;
    payload_hash text;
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

    normalized_filename := left(coalesce(nullif(trim(target_source_filename), ''), 'import'), 240);
    payload_hash := encode(
        extensions.digest(
            convert_to(normalized_filename || ':' || rows_payload::text, 'UTF8'),
            'sha256'
        ),
        'hex'
    );

    INSERT INTO public.campaign_import_batches (
        organization_id, uploaded_by, source_filename, content_hash, rows_inserted
    ) VALUES (
        target_org, auth.uid(), normalized_filename, payload_hash, 0
    )
    ON CONFLICT (organization_id, content_hash) DO NOTHING
    RETURNING id INTO batch_id;

    -- Returning zero means this exact file/payload was already imported.
    IF batch_id IS NULL THEN
        RETURN 0;
    END IF;

    INSERT INTO public.campaign_daily_metrics (
        organization_id, uploaded_by, source_filename, date, campaign,
        spend, impressions, clicks, conversions, revenue
    )
    SELECT
        target_org,
        auth.uid(),
        normalized_filename,
        row_data.date,
        left(trim(row_data.campaign), 240),
        row_data.spend,
        row_data.impressions,
        row_data.clicks,
        row_data.conversions,
        row_data.revenue
    FROM jsonb_to_recordset(rows_payload) AS row_data(
        date date,
        campaign text,
        spend numeric,
        impressions bigint,
        clicks bigint,
        conversions numeric,
        revenue numeric
    );

    GET DIAGNOSTICS inserted_count = ROW_COUNT;

    UPDATE public.campaign_import_batches
    SET rows_inserted = inserted_count
    WHERE id = batch_id;

    RETURN inserted_count;
END;
$function$;

REVOKE ALL ON FUNCTION public.import_campaign_metrics_idempotent(uuid, text, jsonb)
    FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.import_campaign_metrics_idempotent(uuid, text, jsonb)
    TO authenticated;

COMMIT;
