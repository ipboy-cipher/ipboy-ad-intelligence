# Phase 7 — Campaign goals

## Included
- Persistent campaign goals scoped to each organization.
- Maximum investment or minimum conversions, revenue, ROAS and CTR targets.
- Current-period progress and simple status labels.
- PostgreSQL RLS: all organization members can read goals; owner/admin/analyst can create, update or delete.

## Deployment
1. Review the migration `supabase/migrations/20261211_campaign_goals.sql`.
2. Apply it in Supabase SQL Editor before deploying the Streamlit UI.
3. Run `pytest -q`.
4. Test with two organizations and at least one viewer account. Confirm cross-organization reads are denied and viewers cannot write.

## Interpretation
A goal status is a monitoring aid, not proof of causality or profitability. ROAS is not profit. Goals are evaluated over the exact selected dates; ensure data coverage is adequate.
