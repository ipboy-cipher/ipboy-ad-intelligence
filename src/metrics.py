"""Calculations for advertising campaign performance metrics."""
from __future__ import annotations

import pandas as pd


REQUIRED_COLUMNS = [
    "date", "campaign", "spend", "impressions", "clicks",
    "conversions", "revenue",
]


def calculate_metrics(data: pd.DataFrame) -> pd.DataFrame:
    """Return a copy with CPC, CTR, CPA and ROAS calculated safely."""
    result = data.copy()

    for column in ["spend", "impressions", "clicks", "conversions", "revenue"]:
        result[column] = pd.to_numeric(result[column], errors="coerce").fillna(0)

    result["CPC"] = result["spend"].div(result["clicks"].where(result["clicks"] != 0))
    result["CTR"] = (
        result["clicks"].div(result["impressions"].where(result["impressions"] != 0)) * 100
    )
    result["CPA"] = result["spend"].div(
        result["conversions"].where(result["conversions"] != 0)
    )
    result["ROAS"] = result["revenue"].div(result["spend"].where(result["spend"] != 0))

    return result


def summarize_metrics(data: pd.DataFrame) -> dict[str, float]:
    """Calculate aggregate metrics from totals, not averages of row metrics."""
    spend = float(data["spend"].sum())
    impressions = float(data["impressions"].sum())
    clicks = float(data["clicks"].sum())
    conversions = float(data["conversions"].sum())
    revenue = float(data["revenue"].sum())

    return {
        "spend": spend,
        "impressions": impressions,
        "clicks": clicks,
        "conversions": conversions,
        "revenue": revenue,
        "CPC": spend / clicks if clicks else float("nan"),
        "CTR": clicks / impressions * 100 if impressions else float("nan"),
        "CPA": spend / conversions if conversions else float("nan"),
        "ROAS": revenue / spend if spend else float("nan"),
    }
