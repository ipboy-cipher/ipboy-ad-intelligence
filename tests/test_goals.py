import pandas as pd
from src.goals import evaluate_goal

def test_spend_max_goal_passes_at_or_below_target():
    assert evaluate_goal("spend_max", 100, 100)["status"] == "Atingida"

def test_spend_max_goal_warns_when_over_target():
    result = evaluate_goal("spend_max", 120, 100)
    assert result["status"] == "Em risco" and result["progress_pct"] == 120

def test_minimum_goal_progress_is_capped_for_display():
    result = evaluate_goal("revenue_min", 150, 100)
    assert result["status"] == "Atingida" and result["progress_pct"] == 100

def test_zero_actual_does_not_divide_by_zero():
    result = evaluate_goal("conversions_min", 0, 10)
    assert result["status"] == "Em risco" and result["progress_pct"] == 0

def test_ctr_goal_uses_percentage_units():
    assert evaluate_goal("ctr_min", 2.5, 2.0)["status"] == "Atingida"
