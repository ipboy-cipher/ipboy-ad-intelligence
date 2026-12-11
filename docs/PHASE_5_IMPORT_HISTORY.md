# Phase 5 — Import history and audit visibility

## Purpose
Give each organization a read-only view of its latest import batches, supporting operational troubleshooting without granting direct access to the internal batch table.

## Included
- A guarded RPC, `get_campaign_import_history(target_org)`.
- Requires an authenticated user who is a member of the requested organization.
- Returns only filename, rows inserted, and timestamp; latest 100 batches.
- Does not expose uploader identifiers, payloads, hashes, or another organization's history.
- A Streamlit expander displays the history for the selected organization.

## Rollout
1. Confirm Phase 4's `campaign_import_batches` table and `import_campaign_metrics_idempotent` RPC are installed.
2. Run `supabase/migrations/20261211_campaign_import_history.sql` in Supabase SQL Editor.
3. Run `pytest -q`, then test with two accounts in separate organizations.
4. Verify a member sees only their selected organization's history and an unauthorized organization ID is rejected.

This migration has not been executed against the live database by the code change. Review and test before merge.
