-- Phase 7: organization-scoped campaign goals.
BEGIN;

CREATE TABLE IF NOT EXISTS public.campaign_goals (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id uuid NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
    created_by uuid NOT NULL REFERENCES auth.users(id) ON DELETE RESTRICT,
    campaign text NOT NULL CHECK (char_length(trim(campaign)) BETWEEN 1 AND 240),
    metric text NOT NULL CHECK (metric IN ('spend_max','conversions_min','revenue_min','roas_min','ctr_min')),
    target_value numeric(18,4) NOT NULL CHECK (target_value > 0),
    start_date date NOT NULL,
    end_date date NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT campaign_goals_valid_period CHECK (end_date >= start_date),
    CONSTRAINT campaign_goals_unique UNIQUE (organization_id, campaign, metric, start_date, end_date)
);

CREATE INDEX IF NOT EXISTS idx_campaign_goals_org_period
    ON public.campaign_goals (organization_id, start_date, end_date);

ALTER TABLE public.campaign_goals ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "members can read goals in their org" ON public.campaign_goals;
CREATE POLICY "members can read goals in their org"
ON public.campaign_goals FOR SELECT TO authenticated
USING (public.is_org_member(organization_id));

DROP POLICY IF EXISTS "editors can create goals" ON public.campaign_goals;
CREATE POLICY "editors can create goals"
ON public.campaign_goals FOR INSERT TO authenticated
WITH CHECK (
    created_by = auth.uid()
    AND public.has_org_role(organization_id, ARRAY['owner','admin','analyst']::text[])
);

DROP POLICY IF EXISTS "editors can update goals" ON public.campaign_goals;
CREATE POLICY "editors can update goals"
ON public.campaign_goals FOR UPDATE TO authenticated
USING (public.has_org_role(organization_id, ARRAY['owner','admin','analyst']::text[]))
WITH CHECK (public.has_org_role(organization_id, ARRAY['owner','admin','analyst']::text[]));

DROP POLICY IF EXISTS "editors can delete goals" ON public.campaign_goals;
CREATE POLICY "editors can delete goals"
ON public.campaign_goals FOR DELETE TO authenticated
USING (public.has_org_role(organization_id, ARRAY['owner','admin','analyst']::text[]));

GRANT SELECT, INSERT, UPDATE, DELETE ON public.campaign_goals TO authenticated;
REVOKE ALL ON public.campaign_goals FROM anon, PUBLIC;

COMMIT;
