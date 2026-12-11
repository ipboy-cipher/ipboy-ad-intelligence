from __future__ import annotations

from pathlib import Path
from typing import Any
import math

import pandas as pd

REQUIRED = ["date", "campaign", "spend", "impressions", "clicks", "conversions", "revenue"]
COLUMN_ALIASES = {
    "data": "date", "day": "date", "campaign_name": "campaign", "campanha": "campaign",
    "gasto": "spend", "cost": "spend", "valor_gasto": "spend", "investimento": "spend",
    "impressoes": "impressions", "cliques": "clicks", "link_clicks": "clicks",
    "conversoes": "conversions", "results": "conversions",
    "receita": "revenue", "purchase_value": "revenue", "conversion_value": "revenue",
}

def normalize_columns(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame.copy()
    names: dict[Any, str] = {}
    for col in frame.columns:
        key = str(col).strip().lower().replace(" ", "_").replace("-", "_")
        for old, new in [("ç","c"),("õ","o"),("ã","a"),("á","a"),("é","e"),("í","i"),("ó","o"),("ú","u")]:
            key = key.replace(old, new)
        names[col] = COLUMN_ALIASES.get(key, key)
    return frame.rename(columns=names)


def load_uploaded(upload) -> pd.DataFrame:
    suffix = Path(upload.name).suffix.lower()
    if suffix == ".csv":
        return pd.read_csv(upload)
    if suffix in [".xlsx", ".xls"]:
        return pd.read_excel(upload)
    raise ValueError("Formato não suportado. Envia um ficheiro CSV ou Excel.")


def validate_data(frame: pd.DataFrame) -> tuple[pd.DataFrame | None, list[str]]:
    if frame is None or frame.empty:
        return None, ["O ficheiro não contém linhas."]
    frame = normalize_columns(frame)
    missing = [col for col in REQUIRED if col not in frame.columns]
    if missing:
        return None, [f"Faltam colunas obrigatórias: {', '.join(missing)}"]

    frame = frame[REQUIRED].copy()
    errors: list[str] = []
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
    if frame["date"].isna().any():
        errors.append(f"{int(frame['date'].isna().sum())} linha(s) têm datas inválidas.")

    raw_campaign = frame["campaign"]
    invalid_campaign = raw_campaign.isna() | raw_campaign.astype(str).str.strip().eq("")
    if invalid_campaign.any():
        errors.append(f"{int(invalid_campaign.sum())} linha(s) têm nome de campanha vazio.")
    frame["campaign"] = raw_campaign.astype("string").str.strip()

    for col in ["spend", "impressions", "clicks", "conversions", "revenue"]:
        frame[col] = pd.to_numeric(frame[col], errors="coerce")
        invalid = frame[col].isna() | ~frame[col].map(lambda value: math.isfinite(float(value)) if not pd.isna(value) else False)
        if invalid.any():
            errors.append(f"A coluna '{col}' contém valores vazios, não numéricos ou não finitos.")
        if (frame[col].dropna() < 0).any():
            errors.append(f"A coluna '{col}' contém valores negativos.")

    for col in ["impressions", "clicks"]:
        values = frame[col].dropna()
        if ((values % 1) != 0).any():
            errors.append(f"A coluna '{col}' deve conter números inteiros.")

    if errors:
        return None, errors
    frame["date"] = frame["date"].dt.normalize()
    frame["impressions"] = frame["impressions"].astype("int64")
    frame["clicks"] = frame["clicks"].astype("int64")
    return frame, []
