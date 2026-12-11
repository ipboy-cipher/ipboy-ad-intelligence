import pandas as pd

from src.anomalies import detect_anomalies


def _series(last_spend=1000):
    rows = []
    dates = pd.date_range("2026-01-01", periods=7, freq="D")
    for i, date in enumerate(dates):
        rows.append({
            "date": date, "campaign": "Campanha A",
            "spend": last_spend if i == 6 else 100,
            "impressions": 1000, "clicks": 50,
            "conversions": 5, "revenue": 250,
        })
    return pd.DataFrame(rows)


def test_detects_large_spend_anomaly_against_prior_days():
    found = detect_anomalies(_series(), min_history=5)
    assert not found.empty
    assert ((found["metric"] == "Investimento") & (found["change_pct"] == 900.0)).any()


def test_does_not_flag_constant_series():
    found = detect_anomalies(_series(last_spend=100), min_history=5)
    assert found.empty


def test_requires_sufficient_history():
    found = detect_anomalies(_series().head(4), min_history=5)
    assert found.empty


def test_empty_or_invalid_input_returns_empty_frame():
    assert detect_anomalies(pd.DataFrame()).empty
