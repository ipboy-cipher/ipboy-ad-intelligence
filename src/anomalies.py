"""Explainable, per-campaign anomaly detection for daily ad metrics."""
from __future__ import annotations

import math
import pandas as pd

METRICS = {
    "spend": ("Investimento", "higher"),
    "clicks": ("Cliques", "either"),
    "conversions": ("Conversões", "either"),
    "revenue": ("Receita", "either"),
    "CTR": ("CTR", "lower"),
    "CPC": ("CPC", "higher"),
    "CPA": ("CPA", "higher"),
    "ROAS": ("ROAS", "lower"),
}


def detect_anomalies(data: pd.DataFrame, min_history: int = 5,
                     deviation_threshold: float = 3.5,
                     relative_threshold: float = 0.30) -> pd.DataFrame:
    """Flag robust daily outliers against each campaign's prior observations.

    Uses median absolute deviation (MAD), excludes the current date from its
    baseline, and requires a material relative change. This is a heuristic,
    not a statistical guarantee; it deliberately avoids flagging zero baselines.
    """
    required = {"date", "campaign", "spend", "impressions", "clicks",
                "conversions", "revenue"}
    if not required.issubset(data.columns) or data.empty:
        return pd.DataFrame(columns=[
            "date", "campaign", "metric", "actual", "baseline",
            "change_pct", "severity", "message"
        ])
    frame = data.copy()
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce").dt.normalize()
    for col in ["spend", "impressions", "clicks", "conversions", "revenue"]:
        frame[col] = pd.to_numeric(frame[col], errors="coerce").fillna(0)
    frame = frame.dropna(subset=["date", "campaign"])
    daily = frame.groupby(["campaign", "date"], as_index=False).agg(
        spend=("spend", "sum"), impressions=("impressions", "sum"),
        clicks=("clicks", "sum"), conversions=("conversions", "sum"),
        revenue=("revenue", "sum")
    )
    daily["CTR"] = daily["clicks"].div(daily["impressions"].where(daily["impressions"] > 0)) * 100
    daily["CPC"] = daily["spend"].div(daily["clicks"].where(daily["clicks"] > 0))
    daily["CPA"] = daily["spend"].div(daily["conversions"].where(daily["conversions"] > 0))
    daily["ROAS"] = daily["revenue"].div(daily["spend"].where(daily["spend"] > 0))
    results = []
    for campaign, group in daily.groupby("campaign", sort=True):
        group = group.sort_values("date").reset_index(drop=True)
        for idx in range(min_history, len(group)):
            row = group.iloc[idx]
            history = group.iloc[max(0, idx - 14):idx]
            for metric, (label, expected) in METRICS.items():
                actual = row[metric]
                values = pd.to_numeric(history[metric], errors="coerce").dropna()
                if pd.isna(actual) or len(values) < min_history:
                    continue
                baseline = float(values.median())
                if not math.isfinite(baseline) or baseline <= 0:
                    continue
                change_pct = (float(actual) - baseline) / baseline * 100
                if abs(change_pct) < relative_threshold * 100:
                    continue
                mad = float((values - baseline).abs().median())
                robust_z = abs(float(actual) - baseline) / (1.4826 * mad) if mad > 0 else float("inf")
                if robust_z < deviation_threshold:
                    continue
                if expected == "higher":
                    direction = "aumentou" if actual > baseline else "diminuiu"
                elif expected == "lower":
                    direction = "caiu" if actual < baseline else "subiu"
                else:
                    direction = "aumentou" if actual > baseline else "diminuiu"
                severity = "alta" if abs(change_pct) >= 75 else "média"
                results.append({
                    "date": row["date"], "campaign": str(campaign), "metric": label,
                    "actual": round(float(actual), 4), "baseline": round(baseline, 4),
                    "change_pct": round(change_pct, 1), "severity": severity,
                    "message": f"{label} {direction} {abs(change_pct):.1f}% face à mediana recente."
                })
    if not results:
        return pd.DataFrame(columns=[
            "date", "campaign", "metric", "actual", "baseline",
            "change_pct", "severity", "message"
        ])
    return pd.DataFrame(results).sort_values(
        ["date", "severity", "campaign"], ascending=[False, True, True]
    ).reset_index(drop=True)


def build_smart_alerts(data: pd.DataFrame) -> list[str]:
    """Combine existing trend checks with a compact anomaly summary."""
    from src.analysis import performance_alerts

    alerts = performance_alerts(data)
    anomalies = detect_anomalies(data)
    if anomalies.empty:
        alerts.append("Deteção de anomalias: sem desvios robustos identificados com o histórico disponível.")
    else:
        recent = anomalies.head(5)
        for item in recent.itertuples(index=False):
            alerts.append(
                f"[Anomalia {item.severity}] {item.campaign} · {item.date.date()}: {item.message} "
                "Verifica volume, alterações de orçamento, tracking e qualidade dos dados."
            )
    return alerts
