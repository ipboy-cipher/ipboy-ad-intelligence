# Phase 4 — Idempotent campaign imports

## Behaviour
- An import is fingerprinted by organization, normalized source filename, and the JSON payload received by PostgreSQL.
- Repeating the same filename and payload for the same organization returns `0` and does not insert duplicate metric rows.
- A corrected payload creates a new fingerprint and is imported normally, even if the filename is unchanged.
- The fingerprint is calculated in PostgreSQL; the client cannot choose a key to bypass deduplication.
- The unique constraint handles concurrent duplicate attempts safely. Batch registration and metric inserts occur in one transaction.

## Deployment
1. Review and run `supabase/migrations/20261211_idempotent_campaign_imports.sql` in the Supabase SQL Editor.
2. Deploy the app code in this branch after review.
3. Run `pytest -q`.
4. Test with a non-production organization: upload a file, upload the exact same file again (second result must be 0 new rows), then upload a corrected version with the same filename (it should import).
5. Verify another organization can import the same file independently.

## Important limits
- This is exact-payload idempotency, not semantic row deduplication. Reordered rows or differently represented payloads may produce a different fingerprint.
- It intentionally does not assume `date + campaign` is unique; legitimate breakdown rows remain possible.
- Do not expose service-role keys. The RPC checks the authenticated user's organization role. The batch table is not directly accessible to client roles.
- The migration has not been run against the live Supabase project by this change; deployment and integration tests remain required.
