# Phase 9 — AI Campaign Intelligence

## What changed
- The AI analyst now receives a compact context with campaign-level aggregates, date range, observation count, rule alerts, and up to eight anomaly summaries.
- The prompt requests an executive readout, anomaly interpretation with confidence, clearly labeled hypotheses, and up to three measurable experiments.
- The external provider is called only after explicit checkbox consent and when `OPENAI_API_KEY` is configured.
- No raw daily rows, email addresses, or user IDs are sent. Campaign names and aggregated metrics are included after consent.
- The OpenAI request has a finite timeout, one retry, and an output-token cap. Failures fall back to local rule-based analysis.
- The system never changes budgets or publishes ads automatically.

## Configuration
Set `OPENAI_API_KEY` in Streamlit Secrets only if external analysis is desired. Never commit the key to the repository. Leave consent unchecked to keep analysis local.

## Validation
Run `pytest -q`. Confirm the local mode returns rule-based analysis, the payload contains aggregates only, and an external-provider failure returns the local fallback. Validate output quality with a non-sensitive sample before production use.

## Limitations
The AI cannot prove causality or profitability. ROAS is not profit. Recommendations are hypotheses and must be checked against attribution quality, margin, seasonality, and business context.
