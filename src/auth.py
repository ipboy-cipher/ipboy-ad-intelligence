"""Supabase authentication and organization-scoped campaign data access.

This module expects Streamlit secrets:
SUPABASE_URL = "https://<project-ref>.supabase.co"
SUPABASE_ANON_KEY = "<public anon key>"
Never put service-role keys in the app or repository.
"""
from __future__ import annotations

import pandas as pd
import streamlit as st
from supabase import Client, create_client


def configured_supabase() -> bool:
    try:
        return bool(st.secrets.get("SUPABASE_URL") and st.secrets.get("SUPABASE_ANON_KEY"))
    except Exception:
        return False


def get_client() -> Client:
    url = st.secrets.get("SUPABASE_URL")
    key = st.secrets.get("SUPABASE_ANON_KEY")
    if not url or not key:
        raise RuntimeError("Configura SUPABASE_URL e SUPABASE_ANON_KEY nos Streamlit Secrets.")
    return create_client(url, key)


def sign_in(client: Client, email: str, password: str):
    if not email.strip() or not password:
        raise ValueError("Preenche o e-mail e a palavra-passe.")
    result = client.auth.sign_in_with_password({"email": email.strip(), "password": password})
    if not result.user or not result.session:
        raise RuntimeError("O fornecedor de autenticação não devolveu uma sessão válida.")
    return result.user, result.session


def sign_up(client: Client, email: str, password: str):
    if not email.strip() or len(password) < 12:
        raise ValueError("Indica um e-mail válido e uma palavra-passe com pelo menos 12 caracteres.")
    return client.auth.sign_up({"email": email.strip(), "password": password})


def sign_out(client: Client) -> None:
    try:
        client.auth.sign_out()
    except Exception:
        pass


def get_organizations(client: Client) -> list[dict]:
    result = client.table("organizations").select("id,name,created_at").order("created_at").execute()
    return result.data or []


def create_organization(client: Client, user_id: str, name: str) -> None:
    """Create an organization and register its authenticated creator as owner."""
    normalized_name = name.strip()

    if not 2 <= len(normalized_name) <= 120:
        raise ValueError("O nome da empresa deve ter entre 2 e 120 caracteres.")

    # Use the authenticated Supabase session, never a user ID supplied by the UI alone.
    try:
        session = client.auth.get_session()
    except Exception as exc:
        raise RuntimeError(
            "Não foi possível validar a sessão do Supabase. Inicia sessão novamente."
        ) from exc

    if not session or not session.user:
        raise RuntimeError(
            "A sessão expirou ou não está autenticada. Inicia sessão novamente."
        )

    authenticated_user_id = str(session.user.id)
    if authenticated_user_id != str(user_id):
        raise RuntimeError(
            "O utilizador da sessão não corresponde à conta autenticada. "
            "Termina a sessão e entra novamente."
        )

    # Create the organization under the authenticated user's identity.
    created = (
        client.table("organizations")
        .insert({
            "name": normalized_name,
            "created_by": authenticated_user_id,
        })
        .execute()
    )
    if not created.data:
        raise RuntimeError(
            "A base de dados não confirmou a criação da organização."
        )

    org_id = created.data[0]["id"]

    # Register the creator as owner. Preserve the database error for diagnosis;
    # do not disable RLS or retry with elevated credentials.
    try:
        client.table("organization_members").insert({
            "organization_id": org_id,
            "user_id": authenticated_user_id,
            "role": "owner",
        }).execute()
    except Exception as exc:
        raise RuntimeError(
            "A organização foi criada, mas não foi possível registar "
            f"o proprietário (ID: {org_id}). Verifica a política RLS "
            "de organization_members. "
            f"Detalhe: {exc}"
        ) from exc


def save_campaign_rows(client: Client, organization_id: str, user_id: str,
                       data: pd.DataFrame, source_filename: str) -> None:
    records = []
    for row in data.to_dict(orient="records"):
        records.append({
            "organization_id": organization_id,
            "uploaded_by": user_id,
            "source_filename": source_filename[:240],
            "date": pd.Timestamp(row["date"]).date().isoformat(),
            "campaign": str(row["campaign"])[:240],
            "spend": float(row["spend"]),
            "impressions": int(row["impressions"]),
            "clicks": int(row["clicks"]),
            "conversions": float(row["conversions"]),
            "revenue": float(row["revenue"]),
        })
    # Insert in modest batches to avoid large requests from a mobile connection.
    for start in range(0, len(records), 250):
        client.table("campaign_daily_metrics").insert(records[start:start + 250]).execute()


def load_campaign_rows(client: Client, organization_id: str) -> pd.DataFrame:
    all_rows: list[dict] = []
    offset = 0
    page_size = 1000
    while True:
        response = (
            client.table("campaign_daily_metrics")
            .select("date,campaign,spend,impressions,clicks,conversions,revenue")
            .eq("organization_id", organization_id)
            .order("date")
            .range(offset, offset + page_size - 1)
            .execute()
        )
        rows = response.data or []
        all_rows.extend(rows)
        if len(rows) < page_size:
            break
        offset += page_size
    if not all_rows:
        return pd.DataFrame(columns=["date","campaign","spend","impressions","clicks","conversions","revenue"])
    frame = pd.DataFrame(all_rows)
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
    return frame
