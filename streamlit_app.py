from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from src.analysis import performance_alerts
from src.metrics import calculate_metrics, summarize_metrics

ROOT = Path(__file__).resolve().parent
DEMO_FILE = ROOT / "data" / "demo_campaigns.csv"

st.set_page_config(
    page_title="IPBOY Ad Intelligence",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
      .stApp { background: #07111f; color: #e8f1ff; }
      [data-testid="stSidebar"] { background: #0b1728; }
      .block-container { padding-top: 1.7rem; }
      .hero {
        padding: 1.4rem 1.6rem; border: 1px solid #173d63;
        border-radius: 18px; background: linear-gradient(120deg,#0d2037,#101a31);
        margin-bottom: 1rem;
      }
      .hero h1 { color: #eaf4ff; margin-bottom: .2rem; }
      .hero p { color: #9dc7f5; margin-bottom: 0; }
      div[data-testid="stMetric"] {
        background: #0d1b2d; border: 1px solid #173d63;
        padding: 14px; border-radius: 12px;
      }
      .notice { color: #a9c2dd; font-size: .9rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="hero">
      <h1>IPBOY AD INTELLIGENCE</h1>
      <p>Transformamos dados publicitários em decisões mais claras.</p>
    </div>
    """,
    unsafe_allow_html=True,
)
st.caption("MVP 0.1 · Demonstração analítica · Sem ligação automática a contas publicitárias")

REQUIRED = ["date", "campaign", "spend", "impressions", "clicks", "conversions", "revenue"]
COLUMN_ALIASES = {
    "data": "date", "day": "date", "campaign_name": "campaign", "campanha": "campaign",
    "gasto": "spend", "cost": "spend", "valor_gasto": "spend", "investimento": "spend",
    "impressoes": "impressions", "impressions": "impressions",
    "cliques": "clicks", "link_clicks": "clicks",
    "conversoes": "conversions", "results": "conversions",
    "receita": "revenue", "purchase_value": "revenue", "conversion_value": "revenue",
}


def normalize_columns(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame.copy()
    names = {}
    for col in frame.columns:
        key = str(col).strip().lower().replace(" ", "_").replace("-", "_")
        key = key.replace("ç", "c").replace("õ", "o").replace("ã", "a").replace("é", "e")
        names[col] = COLUMN_ALIASES.get(key, key)
    return frame.rename(columns=names)


def load_uploaded(upload) -> pd.DataFrame:
    suffix = Path(upload.name).suffix.lower()
    if suffix == ".csv":
        return pd.read_csv(upload)
    if suffix in [".xlsx", ".xls"]:
        return pd.read_excel(upload)
    raise ValueError("Formato não suportado. Envie um ficheiro CSV ou Excel.")


def validate_data(frame: pd.DataFrame) -> tuple[pd.DataFrame | None, list[str]]:
    frame = normalize_columns(frame)
    missing = [col for col in REQUIRED if col not in frame.columns]
    if missing:
        return None, [f"Faltam estas colunas obrigatórias: {', '.join(missing)}"]

    frame = frame[REQUIRED].copy()
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
    errors = []
    if frame["date"].isna().any():
        errors.append(f"{int(frame['date'].isna().sum())} linha(s) têm datas inválidas.")
    frame["campaign"] = frame["campaign"].astype(str).str.strip()
    if (frame["campaign"] == "").any():
        errors.append("Existem linhas sem nome de campanha.")

    for col in ["spend", "impressions", "clicks", "conversions", "revenue"]:
        original = frame[col]
        frame[col] = pd.to_numeric(original, errors="coerce")
        if frame[col].isna().any():
            errors.append(f"A coluna '{col}' contém valores vazios ou não numéricos.")
        if (frame[col].dropna() < 0).any():
            errors.append(f"A coluna '{col}' contém valores negativos.")
    if errors:
        return None, errors
    frame["date"] = frame["date"].dt.normalize()
    return frame, []


def kz(value: float) -> str:
    return "—" if pd.isna(value) else f"{value:,.2f} Kz".replace(",", " ")


with st.sidebar:
    st.header("Dados")
    source = st.radio("Fonte dos dados", ["Demonstração fictícia", "Importar ficheiro"])
    upload = None
    if source == "Importar ficheiro":
        upload = st.file_uploader("Escolhe CSV ou Excel", type=["csv", "xlsx", "xls"])
    st.divider()
    st.markdown("**Formato esperado**")
    st.code("date, campaign, spend, impressions, clicks, conversions, revenue", language="text")
    st.caption("As colunas de receita e conversões são necessárias para calcular ROAS e CPA.")

if source == "Demonstração fictícia":
    raw = pd.read_csv(DEMO_FILE)
    demo_mode = True
elif upload is not None:
    try:
        raw = load_uploaded(upload)
        demo_mode = False
    except Exception as exc:
        st.error(f"Não foi possível ler o ficheiro: {exc}")
        st.stop()
else:
    st.info("Carrega um ficheiro CSV ou Excel na barra lateral, ou seleciona a demonstração fictícia.")
    st.stop()

data, validation_errors = validate_data(raw)
if validation_errors or data is None:
    st.error("O ficheiro precisa de correção antes da análise.")
    for error in validation_errors:
        st.write(f"• {error}")
    st.stop()

if demo_mode:
    st.info("Estás a visualizar dados totalmente fictícios. Não representam resultados de clientes reais.")

with st.sidebar:
    st.subheader("Filtros")
    campaign_options = sorted(data["campaign"].unique().tolist())
    chosen_campaigns = st.multiselect("Campanhas", campaign_options, default=campaign_options)
    min_date = data["date"].min().date()
    max_date = data["date"].max().date()
    selected_dates = st.date_input("Período", value=(min_date, max_date), min_value=min_date, max_value=max_date)

if isinstance(selected_dates, tuple) and len(selected_dates) == 2:
    start_date, end_date = selected_dates
else:
    start_date = end_date = selected_dates

filtered = data[
    data["campaign"].isin(chosen_campaigns)
    & data["date"].dt.date.between(start_date, end_date)
].copy()

if filtered.empty:
    st.warning("Não existem dados para os filtros escolhidos.")
    st.stop()

metrics = summarize_metrics(filtered)
st.subheader("Visão geral")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Investimento", kz(metrics["spend"]))
c2.metric("Impressões", f'{metrics["impressions"]:,.0f}'.replace(",", " "))
c3.metric("Cliques", f'{metrics["clicks"]:,.0f}'.replace(",", " "))
c4.metric("Conversões", f'{metrics["conversions"]:,.0f}'.replace(",", " "))

c5, c6, c7, c8 = st.columns(4)
c5.metric("CPC médio", kz(metrics["CPC"]))
c6.metric("CTR", "—" if pd.isna(metrics["CTR"]) else f'{metrics["CTR"]:.2f}%')
c7.metric("CPA", kz(metrics["CPA"]))
c8.metric("ROAS", "—" if pd.isna(metrics["ROAS"]) else f'{metrics["ROAS"]:.2f}x')

st.caption("CPC = investimento ÷ cliques · CTR = cliques ÷ impressões · CPA = investimento ÷ conversões · ROAS = receita atribuída ÷ investimento.")

st.divider()
left, right = st.columns(2)
daily = filtered.groupby("date", as_index=False).agg(
    Investimento=("spend", "sum"), Receita=("revenue", "sum")
)
with left:
    st.subheader("Investimento ao longo do tempo")
    fig_spend = px.line(daily, x="date", y="Investimento", markers=True, title=None)
    fig_spend.update_layout(
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font_color="#dceaff", xaxis_title="Data", yaxis_title="Investimento (Kz)",
        margin=dict(l=10, r=10, t=20, b=10),
    )
    st.plotly_chart(fig_spend, use_container_width=True)
with right:
    st.subheader("Investimento vs. receita")
    fig_rev = px.bar(daily, x="date", y=["Investimento", "Receita"], barmode="group")
    fig_rev.update_layout(
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font_color="#dceaff", xaxis_title="Data", yaxis_title="Valor (Kz)",
        margin=dict(l=10, r=10, t=20, b=10), legend_title_text=""
    )
    st.plotly_chart(fig_rev, use_container_width=True)

st.divider()
st.subheader("Desempenho por campanha")
by_campaign = filtered.groupby("campaign", as_index=False).agg(
    Investimento=("spend", "sum"),
    Impressões=("impressions", "sum"),
    Cliques=("clicks", "sum"),
    Conversões=("conversions", "sum"),
    Receita=("revenue", "sum"),
)
by_campaign["CPC (Kz)"] = by_campaign["Investimento"].div(by_campaign["Cliques"].where(by_campaign["Cliques"] != 0))
by_campaign["CTR (%)"] = by_campaign["Cliques"].div(by_campaign["Impressões"].where(by_campaign["Impressões"] != 0)) * 100
by_campaign["CPA (Kz)"] = by_campaign["Investimento"].div(by_campaign["Conversões"].where(by_campaign["Conversões"] != 0))
by_campaign["ROAS"] = by_campaign["Receita"].div(by_campaign["Investimento"].where(by_campaign["Investimento"] != 0))
st.dataframe(by_campaign, use_container_width=True, hide_index=True)

st.divider()
st.subheader("Alertas e pontos para investigar")
for alert in performance_alerts(filtered):
    st.write(f"• {alert}")

st.divider()
st.subheader("Exportar relatório")
report = by_campaign.to_csv(index=False).encode("utf-8-sig")
st.download_button(
    "Descarregar resumo em CSV",
    data=report,
    file_name="ipboy_ad_intelligence_report.csv",
    mime="text/csv",
)

st.markdown(
    '<p class="notice">MVP demonstrativo. Os resultados dependem da qualidade e atribuição dos dados fornecidos. ROAS não equivale a lucro. Esta versão não altera campanhas nem se liga automaticamente a contas de anúncios.</p>',
    unsafe_allow_html=True,
)
