import math

import pandas as pd
import pytest

from src.metrics import summarize_metrics
from src.analysis import performance_alerts
from src.ai_analyst import generate_ai_analysis
from src.validation import validate_data, normalize_columns


def sample_data():
    return pd.DataFrame({
        "date": pd.to_datetime(["2026-11-01", "2026-11-02", "2026-11-03", "2026-11-04"]),
        "campaign": ["Campanha A"] * 4,
        "spend": [100, 100, 150, 150],
        "impressions": [1000, 1000, 1000, 1000],
        "clicks": [100, 100, 50, 50],
        "conversions": [10, 10, 5, 5],
        "revenue": [500, 500, 250, 250],
    })


def test_aggregate_metrics_use_totals():
    metrics = summarize_metrics(sample_data())
    assert metrics["spend"] == 500
    assert metrics["clicks"] == 300
    assert math.isclose(metrics["CPC"], 500 / 300)
    assert math.isclose(metrics["CTR"], 7.5)
    assert math.isclose(metrics["CPA"], 500 / 30)
    assert math.isclose(metrics["ROAS"], 3)


def test_zero_denominators_are_unavailable():
    frame = sample_data().assign(clicks=0, impressions=0, conversions=0, spend=0)
    metrics = summarize_metrics(frame)
    assert math.isnan(metrics["CPC"])
    assert math.isnan(metrics["CTR"])
    assert math.isnan(metrics["CPA"])
    assert math.isnan(metrics["ROAS"])


def test_performance_alerts_are_explainable():
    alerts = performance_alerts(sample_data())
    assert any("CPC aumentou" in alert for alert in alerts)
    assert any("CTR caiu" in alert for alert in alerts)


def test_ai_analyst_has_local_fallback():
    result = generate_ai_analysis(sample_data(), allow_external_ai=False)
    assert result["provider"] == "rules"
    assert "Resumo dos indicadores" in result["text"]
    assert "Experiências sugeridas" in result["text"]


def test_validate_data_normalizes_angolan_column_names():
    frame = sample_data().rename(columns={"date": "Data", "campaign": "Campanha", "spend": "Investimento"})
    valid, errors = validate_data(frame)
    assert not errors
    assert valid is not None
    assert list(valid.columns) == ["date", "campaign", "spend", "impressions", "clicks", "conversions", "revenue"]


@pytest.mark.parametrize("bad_value", [-1, float("inf"), float("nan"), "abc"])
def test_validate_data_rejects_invalid_numeric_values(bad_value):
    frame = sample_data()
    frame.loc[0, "spend"] = bad_value
    valid, errors = validate_data(frame)
    assert valid is None
    assert errors


@pytest.mark.parametrize("column", ["impressions", "clicks"])
def test_validate_data_rejects_fractional_counts(column):
    frame = sample_data()
    frame.loc[0, column] = 1.5
    valid, errors = validate_data(frame)
    assert valid is None
    assert any("inteiros" in error for error in errors)


def test_validate_data_rejects_missing_campaign_names():
    frame = sample_data()
    frame.loc[0, "campaign"] = None
    valid, errors = validate_data(frame)
    assert valid is None
    assert any("nome de campanha vazio" in error for error in errors)


def test_validate_data_rejects_invalid_dates():
    frame = sample_data()
    frame.loc[0, "date"] = "not-a-date"
    valid, errors = validate_data(frame)
    assert valid is None
    assert any("datas inválidas" in error for error in errors)


def test_normalize_columns_does_not_mutate_input():
    frame = pd.DataFrame({"Data": ["2026-11-01"]})
    normalize_columns(frame)
    assert list(frame.columns) == ["Data"]
