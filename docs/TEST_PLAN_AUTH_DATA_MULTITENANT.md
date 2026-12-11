# Test plan: authentication, data integrity and multi-tenant isolation

Run these checks in a non-production Supabase project before using customer data.

## Automated Python tests
- Install dependencies with `pip install -r requirements.txt`.
- Run `pytest -q`.
- Confirm invalid dates, empty campaign names, non-numeric/non-finite/negative values, and fractional impression/click counts are rejected.

## Atomic import RPC
Apply migrations in order, including `20261211_zz_atomic_campaign_import.sql`, to a disposable Supabase project.
1. Import a valid file with 1 row and verify the returned count is 1.
2. Import a valid file with multiple rows and verify all rows appear.
3. Submit a payload containing one invalid row (for example a negative spend) and verify the RPC fails and none of that import's rows were inserted.
4. Submit more than 5,000 rows and verify the RPC rejects the request.
5. Call as a viewer and as a user who is not a member of the target organization; both must be denied.
6. Call as an analyst in organization A while passing organization B's UUID; it must be denied.

## Two-user / two-organization isolation
Create users A and B and organizations A and B, with no shared membership.
- A can list/read only organization A and its metrics.
- B can list/read only organization B and its metrics.
- A cannot insert into B; B cannot update/delete A's metrics.
- Viewer cannot import; analyst can import but cannot update/delete rows unless granted a stronger role.
- A non-member cannot use member-management RPCs to enumerate registered e-mails.
- A logged-out/expired session must return to the login screen without retaining the previous user or active organization.

## Data integrity caveat
Atomic import prevents partial commits if one row fails. It does not silently deduplicate repeated imports because the present schema has no import-batch identity and does not define a unique business key for a campaign/date row. Before adding deduplication, define the actual grain (for example platform + account + campaign ID + date + breakdown). Until then, users should avoid re-importing the same report unless intentionally adding another observation.
