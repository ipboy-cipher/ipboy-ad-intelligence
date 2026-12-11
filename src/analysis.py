"""Simple, explainable checks for campaign performance."""
from __future__ import annotations

import pandas as pd

from src.metrics import summarize_metrics


def performance_alerts(data: pd.DataFrame) -> list[str]:
    """Compare the latest half of the available dates with the earlier half.

    Alerts are diagnostic prompts, not proof that a campaign is profitable or
    unprofitable. At least four distinct dates are required.
    """
    if data.empty:
        return ["Não existem dados suficientes para analisar."]

    dates = sorted(pd.to_datetime(data["date"], errors="coerce").dropna().dt.normalize().unique())
    if len(dates) < 4:
        return [
            "Importe pelo menos quatro dias de dados para comparar tendências temporais."
        ]

    split_at = len(dates) // 2
    previous_dates = set(dates[:split_at])
    recent_dates = set(dates[split_at:])

    normalized = data.copy()
    normalized["_date"] = pd.to_datetime(normalized["date"], errors="coerce").dt.normalize()
    previous = normalized[normalized["_date"].isin(previous_dates)]
    recent = normalized[normalized["_date"].isin(recent_dates)]

    old = summarize_metrics(previous)
    new = summarize_metrics(recent)
    alerts: list[str] = []

    if old["CPC"] == old["CPC"] and new["CPC"] == new["CPC"] and old["CPC"] > 0:
        change = (new["CPC"] - old["CPC"]) / old["CPC"] * 100
        if change >= 20:
            alerts.append(f"O CPC aumentou {change:.1f}% no período mais recente. Investigue público, criativo e distribuição.")
        elif change <= -20:
            alerts.append(f"O CPC diminuiu {abs(change):.1f}% no período mais recente.")

    if old["CTR"] == old["CTR"] and new["CTR"] == new["CTR"] and old["CTR"] > 0:
        change = (new["CTR"] - old["CTR"]) / old["CTR"] * 100
        if change <= -20:
            alerts.append(f"O CTR caiu {abs(change):.1f}% no período mais recente. Reveja a relevância do anúncio e do público.")

    if not alerts:
        alerts.append(
            "As regras iniciais não detetaram variações acima dos limites configurados. Isto não garante rentabilidade."
        )

    alerts.append(
        "Os alertas são sinais para investigação; não provam causalidade nem substituem os dados de vendas e custos."
    )
    return alerts
