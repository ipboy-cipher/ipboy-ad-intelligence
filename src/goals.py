"""Campaign goal evaluation helpers."""
from __future__ import annotations

METRIC_LABELS = {
    "spend_max": "Investimento máximo (Kz)",
    "conversions_min": "Conversões mínimas",
    "revenue_min": "Receita mínima (Kz)",
    "roas_min": "ROAS mínimo (x)",
    "ctr_min": "CTR mínimo (%)",
}

def evaluate_goal(metric: str, actual: float, target: float) -> dict:
    """Evaluate a campaign target; progress is capped at 100 for minimum goals."""
    if metric not in METRIC_LABELS:
        raise ValueError("Indicador de meta desconhecido.")
    actual, target = float(actual), float(target)
    if target <= 0:
        raise ValueError("A meta deve ser superior a zero.")
    if metric == "spend_max":
        progress = actual / target * 100
        passed = actual <= target
    else:
        progress = min(actual / target * 100, 100.0)
        passed = actual >= target
    return {
        "status": "Atingida" if passed else "Em risco",
        "progress_pct": round(progress, 1),
        "actual": actual,
        "target": target,
        "metric_label": METRIC_LABELS[metric],
    }
