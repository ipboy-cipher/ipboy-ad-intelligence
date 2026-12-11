# Phase 8 — Smart alerts and anomaly detection

## Included
- Explainable daily anomaly detection, independently per campaign.
- Median/MAD robust baseline over prior observations only (no current-day leakage).
- Minimum history and material-change gates to reduce noisy alerts.
- Severity labels and Portuguese explanations; existing rule-based alerts remain available.
- No external AI call and no new database table. Data remains in the current organization-scoped dashboard context.

## Interpretation and limits
Alerts are investigation prompts, not proof of causality or fraud. Campaign launches, budget edits, missing tracking, attribution delays, weekends and incomplete imports can create unusual patterns. A baseline needs at least five prior daily observations. Metrics with a zero/undefined baseline are skipped. Validate alerts against the source advertising platform before acting.

## Validation
Run `pytest -q`. Check a campaign with a known spike, a stable campaign, and a short history. Verify the current day's value is compared only to earlier observations.
