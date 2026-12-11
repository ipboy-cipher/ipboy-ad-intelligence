Phase 6 — Advanced reports

Included:
- Compares a selected date range with the immediately preceding range of equal calendar length.
- Campaign evolution aggregated by day and campaign, with CPC, CTR, CPA and ROAS calculated from totals.
- Self-contained HTML executive report, printable or savable as PDF from a browser.
- CSV downloads for period comparison and campaign evolution.

Limitations:
- Percentage change is unavailable when the previous value is zero and the current value is non-zero.
- Missing observations are not treated as zero-value days.
- Reports use only data loaded for the active organization; existing organization-scoped loading and RLS remain unchanged.
- ROAS is not profit and results depend on attribution/source-data quality.

Test: run pytest -q and manually verify the date windows, campaign trends and downloaded HTML/CSV before merging.
