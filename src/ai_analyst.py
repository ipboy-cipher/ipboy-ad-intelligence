"""AI-assisted campaign analysis with a deterministic no-key fallback."""
from __future__ import annotations

import json
import math
import os

import pandas as pd
import streamlit as st

from src.analysis import performance_alerts
from src.metrics import summarize_metrics


def _key_from_secrets() -> str | None:
    try:
        return st.secrets.get("OPENAI_API_KEY") or os.getenv("OPENAI_API_KEY")
    except Exception:
        return os.getenv("OPENAI_API_KEY")


def _metric(value: float, suffix: str = "") -> str:
    if pd.isna(value) or not math.isfinite(float(value)):
        return "indisponível"
    return f"{value:,.2f}{suffix}"


def _local_analysis(data: pd.DataFrame) -> str:
    metrics = summarize_metrics(data)
    alerts = performance_alerts(data)
    lines = [
        "### Resumo dos indicadores",
        f"- **Investimento:** {_metric(metrics['spend'], ' Kz')}",
        f"- **Cliques:** {metrics['clicks']:,.0f}",
        f"- **CTR:** {_metric(metrics['CTR'], '%')}",
        f"- **CPC:** {_metric(metrics['CPC'], ' Kz')}",
        f"- **CPA:** {_metric(metrics['CPA'], ' Kz')}",
        f"- **ROAS:** {_metric(metrics['ROAS'], 'x')}",
        "",
        "### Alertas baseados em regras",
    ]
    lines.extend([f"- {alert}" for alert in alerts])
    lines.extend([
        "",
        "### Experiências sugeridas",
        "- Testa uma variável de cada vez (criativo, texto ou público) para conseguir interpretar o resultado.",
        "- Define previamente a métrica principal e um período de avaliação comparável.",
        "- Não aumentes o orçamento só com base no CTR ou no ROAS; considera margem, qualidade das conversões e custos adicionais.",
        "",
        "_Análise local baseada em regras. Não foi usada uma API externa de IA._",
    ])
    return "\n".join(lines)


def generate_ai_analysis(data: pd.DataFrame, allow_external_ai: bool = False) -> dict[str, str]:
    if data.empty:
        return {"provider": "rules", "text": "Não existem dados suficientes para analisar."}
    key = _key_from_secrets()
    if not allow_external_ai or not key:
        return {"provider": "rules", "text": _local_analysis(data)}

    # Send aggregated campaign totals only, never raw rows, emails, or user identifiers.
    grouped = data.groupby("campaign", as_index=False).agg(
        spend=("spend", "sum"), impressions=("impressions", "sum"), clicks=("clicks", "sum"),
        conversions=("conversions", "sum"), revenue=("revenue", "sum"),
    )
    grouped["CPC"] = grouped["spend"] / grouped["clicks"].where(grouped["clicks"] != 0)
    grouped["CPA"] = grouped["spend"] / grouped["conversions"].where(grouped["conversions"] != 0)
    grouped["ROAS"] = grouped["revenue"] / grouped["spend"].where(grouped["spend"] != 0)
    grouped["CTR"] = grouped["clicks"] / grouped["impressions"].where(grouped["impressions"] != 0) * 100

    payload = []
    for record in grouped.to_dict(orient="records"):
        clean = {}
        for name, value in record.items():
            if pd.isna(value) or (isinstance(value, (float, int)) and not math.isfinite(float(value))):
                clean[name] = None
            elif hasattr(value, "item"):
                clean[name] = value.item()
            else:
                clean[name] = value
        payload.append(clean)

    try:
        from openai import OpenAI
        response = OpenAI(api_key=key).responses.create(
            model="gpt-4.1-mini",
            input=[
                {
                    "role": "system",
                    "content": (
                        "És analista de marketing de desempenho. Escreve em português claro. "
                        "Interpreta apenas os dados fornecidos; não inventes causas nem números. "
                        "Se faltarem dados, diz isso. Sugere no máximo três experiências mensuráveis, "
                        "com hipótese, métrica e cautela. ROAS não é lucro. Não recomendes alterações "
                        "automáticas nem garantas resultados."
                    ),
                },
                {
                    "role": "user",
                    "content": "Analisa estes totais agregados por campanha e propõe experiências prudentes:\n"
                    + json.dumps(payload, ensure_ascii=False, allow_nan=False),
                },
            ],
        )
        return {"provider": "openai", "text": response.output_text}
    except Exception as exc:
        return {
            "provider": "rules",
            "text": _local_analysis(data)
            + f"\n\n_A análise externa falhou; foi usado o modo local. Detalhe técnico: {type(exc).__name__}._",
        }
