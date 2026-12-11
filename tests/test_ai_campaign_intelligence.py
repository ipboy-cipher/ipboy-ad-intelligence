import pandas as pd

from src.ai_analyst import _build_payload, generate_ai_analysis


def sample_data():
    return pd.DataFrame({
        "date": pd.to_datetime(["2026-01-01", "2026-01-02", "2026-01-03"]),
        "campaign": ["Campanha A", "Campanha A", "Campanha B"],
        "spend": [100.0, 120.0, 80.0],
        "impressions": [1000, 1100, 900],
        "clicks": [50, 55, 45],
        "conversions": [5, 6, 4],
        "revenue": [250, 300, 160],
    })


def test_payload_contains_aggregates_period_and_no_raw_rows():
    payload = _build_payload(sample_data())
    assert payload["period"]["start"] == "2026-01-01"
    assert payload["period"]["end"] == "2026-01-03"
    assert len(payload["campaigns"]) == 2
    assert "rows" not in payload
    assert payload["campaigns"][0]["campaign"] == "Campanha A"
    assert payload["campaigns"][0]["spend"] == 220.0


def test_local_mode_does_not_call_external_provider():
    result = generate_ai_analysis(sample_data(), allow_external_ai=False)
    assert result["provider"] == "rules"
    assert "Resumo dos indicadores" in result["text"]
    assert "Anomalias identificadas" in result["text"]


def test_empty_input_returns_clear_message():
    result = generate_ai_analysis(pd.DataFrame(), allow_external_ai=True)
    assert result["provider"] == "rules"
    assert "Não existem dados suficientes" in result["text"]
