from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
import plotly.express as px
import streamlit as st

from src.analysis import performance_alerts
from src.anomalies import build_smart_alerts, detect_anomalies
from src.ai_analyst import generate_ai_analysis
from src.auth import (
    configured_supabase,
    create_organization,
    get_client,
    get_organizations,
    sign_in,
    sign_out,
    sign_up,
    save_campaign_rows,
    load_campaign_rows,
)
from src.metrics import summarize_metrics
from src.goals import METRIC_LABELS, evaluate_goal
from src.reports import campaign_evolution, compare_periods, executive_report_html
from src.validation import normalize_columns, load_uploaded, validate_data

ROOT = Path(__file__).resolve().parent
DEMO_FILE = ROOT / "data" / "demo_campaigns.csv"
st.set_page_config(
    page_title="IPBOY Ad Intelligence",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
      @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700&display=swap');
      .stApp { background: #07101d; color: #e8f1ff; font-family: 'DM Sans', sans-serif; }
      /* Explicit control colors keep the dark visual system readable under light browser themes. */
      .stApp, .stApp [data-testid="stAppViewContainer"] { color: #e8f1ff; }
      .stApp label, .stApp [data-testid="stWidgetLabel"], .stApp [data-testid="stMarkdownContainer"] p,
      .stApp [data-testid="stCaptionContainer"], .stApp .stRadio label, .stApp .stCheckbox label {
        color: #d7e6f8;
      }
      .stApp input, .stApp textarea, .stApp [data-baseweb="select"] > div,
      .stApp [data-baseweb="input"] > div {
        background-color: #102238 !important;
        color: #f3f8ff !important;
        border-color: #42617f !important;
      }
      .stApp input::placeholder, .stApp textarea::placeholder { color: #a9bfd7 !important; opacity: 1; }
      .stApp input:focus, .stApp textarea:focus, .stApp [data-baseweb="select"] > div:focus-within {
        border-color: #58c7ff !important;
        box-shadow: 0 0 0 1px #58c7ff !important;
      }
      .stApp [data-testid="stForm"] { border-color: #294661; }
      .stApp button { min-height: 2.6rem; }
      @media (max-width: 640px) {
        .block-container { padding-left: 1rem; padding-right: 1rem; padding-top: 1rem; }
        .brand { gap: 9px; flex-wrap: wrap; }
        .brand-title { font-size: 1rem; }
        .brand-mark { width: 38px; height: 38px; }
        .hero { padding: 1.1rem; border-radius: 14px; }
        .hero p { font-size: .95rem; }
        div[data-testid="stMetric"] { padding: 10px; }
      }
      [data-testid="stSidebar"] { background: #0a1728; border-right: 1px solid #18314c; }
      .block-container { padding-top: 1.3rem; padding-bottom: 2.5rem; max-width: 1500px; }
      .brand { display:flex; gap:12px; align-items:center; margin-bottom:1.1rem; }
      .brand-mark { width:42px; height:42px; display:flex; align-items:center; justify-content:center;
        border-radius:13px; background:linear-gradient(145deg,#23b9ff,#3156ff); color:white;
        font-family:'Space Grotesk',sans-serif; font-weight:700; box-shadow:0 0 24px #178aff35; }
      .brand-title { font-family:'Space Grotesk',sans-serif; font-weight:700; font-size:1.25rem; letter-spacing:.02em; color:#f3f8ff; }
      .brand-sub { font-size:.78rem; color:#8ca9c8; margin-top:-3px; }
      .hero { padding:1.45rem 1.55rem; border:1px solid #1d4267; border-radius:20px;
        background:radial-gradient(ellipse at top right,#153b61 0%,transparent 50%),linear-gradient(120deg,#0c1e32,#0d1729);
        margin-bottom:1.1rem; }
      .eyebrow { color:#58c7ff; text-transform:uppercase; letter-spacing:.16em; font-size:.72rem; font-weight:700; }
      .hero h1 { font-family:'Space Grotesk',sans-serif; color:#f1f7ff; margin:.35rem 0 .45rem 0; font-size:clamp(1.65rem,4vw,2.35rem); }
      .hero p { color:#a7c3e2; margin:0; max-width:780px; }
      div[data-testid="stMetric"] { background:linear-gradient(145deg,#0e2034,#0a1727); border:1px solid #1b3855; padding:15px; border-radius:15px; }
      div[data-testid="stMetricLabel"] { color:#9cb6d3; }
      div[data-testid="stMetricValue"] { color:#f0f7ff; font-family:'Space Grotesk',sans-serif; }
      div[data-testid="stTabs"] button { color:#b4cbe4; }
      .pill { display:inline-block; padding:4px 9px; border:1px solid #245178; border-radius:99px; color:#8ddcff; font-size:.75rem; }
      .notice { color:#8fa9c5; font-size:.84rem; }
      .section-title { font-family:'Space Grotesk',sans-serif; color:#edf5ff; font-size:1.2rem; font-weight:600; }
      div.stButton > button[kind="primary"] { background:linear-gradient(100deg,#128ee8,#3158ed); border:0; }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="brand">
      <div class="brand-mark">IP</div>
      <div><div class="brand-title">IPBOY <span style="color:#59c7ff">AD INTELLIGENCE</span></div>
      <div class="brand-sub">MARKETING PERFORMANCE PLATFORM</div></div>
    </div>
    <div class="hero">
      <div class="eyebrow">Data-driven advertising</div>
      <h1>Os teus dados. Decisões mais inteligentes.</h1>
      <p>Analisa campanhas, acompanha indicadores e descobre o que merece atenção — num único espaço.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

def kz(value: float) -> str:
    return "—" if pd.isna(value) else f"{value:,.2f} Kz".replace(",", " ")


def render_dashboard(data: pd.DataFrame, demo_mode: bool, organization_id: str | None = None,
                     client=None, user_email: str | None = None) -> None:
    if demo_mode:
        st.info("Modo demonstração: estes dados são fictícios. Não carregues dados confidenciais nesta demonstração.")
    with st.sidebar:
        st.subheader("Filtros")
        campaign_options = sorted(data["campaign"].unique().tolist())
        chosen = st.multiselect("Campanhas", campaign_options, default=campaign_options)
        min_date, max_date = data["date"].min().date(), data["date"].max().date()
        dates = st.date_input("Período", value=(min_date, max_date), min_value=min_date, max_value=max_date)
        if isinstance(dates, tuple) and len(dates) == 2:
            start, end = dates
        else:
            start = end = dates
        st.divider()
        st.caption("Formato esperado para importação")
        st.code("date, campaign, spend, impressions, clicks, conversions, revenue", language="text")
        st.caption("Investimento, receita e métricas financeiras são apresentados em Kz quando os dados de origem usam Kz.")

    filtered = data[data["campaign"].isin(chosen) & data["date"].dt.date.between(start, end)].copy()
    if filtered.empty:
        st.warning("Não existem dados para os filtros escolhidos.")
        return
    metrics = summarize_metrics(filtered)
    st.markdown('<div class="section-title">Resumo executivo</div>', unsafe_allow_html=True)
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

    tab_overview, tab_campaigns, tab_analyst, tab_export, tab_advanced, tab_goals, tab_alerts = st.tabs(
        ["Visão geral", "Campanhas", "Analista IA", "Relatórios", "Relatórios avançados", "Metas", "Alertas inteligentes"]
    )
    with tab_overview:
        left, right = st.columns(2)
        daily = filtered.groupby("date", as_index=False).agg(Investimento=("spend", "sum"), Receita=("revenue", "sum"))
        with left:
            st.subheader("Investimento ao longo do tempo")
            fig = px.line(daily, x="date", y="Investimento", markers=True)
            fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font_color="#dceaff",
                              xaxis_title="Data", yaxis_title="Investimento (Kz)", margin=dict(l=5,r=5,t=20,b=5))
            st.plotly_chart(fig, use_container_width=True)
        with right:
            st.subheader("Investimento vs. receita")
            fig = px.bar(daily, x="date", y=["Investimento", "Receita"], barmode="group")
            fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font_color="#dceaff",
                              xaxis_title="Data", yaxis_title="Valor (Kz)", margin=dict(l=5,r=5,t=20,b=5), legend_title_text="")
            st.plotly_chart(fig, use_container_width=True)
        st.subheader("Alertas para investigar")
        for alert in performance_alerts(filtered):
            st.write(f"• {alert}")
    with tab_campaigns:
        st.subheader("Desempenho por campanha")
        grouped = filtered.groupby("campaign", as_index=False).agg(
            Investimento=("spend","sum"), Impressões=("impressions","sum"), Cliques=("clicks","sum"),
            Conversões=("conversions","sum"), Receita=("revenue","sum"))
        grouped["CPC (Kz)"] = grouped["Investimento"].div(grouped["Cliques"].where(grouped["Cliques"] != 0))
        grouped["CTR (%)"] = grouped["Cliques"].div(grouped["Impressões"].where(grouped["Impressões"] != 0))*100
        grouped["CPA (Kz)"] = grouped["Investimento"].div(grouped["Conversões"].where(grouped["Conversões"] != 0))
        grouped["ROAS"] = grouped["Receita"].div(grouped["Investimento"].where(grouped["Investimento"] != 0))
        st.dataframe(grouped, use_container_width=True, hide_index=True)
    with tab_analyst:
        st.subheader("Analista de campanhas")
        st.write("O AI Campaign Intelligence interpreta indicadores agregados, resume anomalias e propõe experiências mensuráveis. As sugestões são hipóteses a validar, não garantias de resultado.")
        use_ai = st.checkbox("Permito enviar os indicadores agregados e nomes de campanhas ao fornecedor de IA configurado", value=False,
                             help="Só é usado quando uma chave de API foi configurada nos Secrets do Streamlit. Evita incluir dados pessoais ou confidenciais.")
        if st.button("Gerar análise", type="primary"):
            with st.spinner("A analisar os indicadores…"):
                try:
                    result = generate_ai_analysis(filtered, allow_external_ai=use_ai)
                    st.markdown(result["text"])
                    if result["provider"] == "rules":
                        st.caption("Análise baseada em regras locais; nenhuma informação foi enviada a um fornecedor de IA.")
                    else:
                        st.caption("A análise de IA usa dados agregados selecionados. Confirma as conclusões antes de tomar decisões.")
                except Exception as exc:
                    st.error(f"Não foi possível gerar a análise: {exc}")
        st.info("A versão atual apenas recomenda análises e testes. Não altera orçamentos nem publica anúncios.")
    with tab_export:
        st.subheader("Exportar relatório")
        grouped = filtered.groupby("campaign", as_index=False).agg(
            Investimento=("spend","sum"), Impressões=("impressions","sum"), Cliques=("clicks","sum"),
            Conversões=("conversions","sum"), Receita=("revenue","sum"))
        grouped["CPC (Kz)"] = grouped["Investimento"].div(grouped["Cliques"].where(grouped["Cliques"] != 0))
        grouped["CTR (%)"] = grouped["Cliques"].div(grouped["Impressões"].where(grouped["Impressões"] != 0))*100
        grouped["CPA (Kz)"] = grouped["Investimento"].div(grouped["Conversões"].where(grouped["Conversões"] != 0))
        grouped["ROAS"] = grouped["Receita"].div(grouped["Investimento"].where(grouped["Investimento"] != 0))
        st.download_button("Descarregar relatório CSV", grouped.to_csv(index=False).encode("utf-8-sig"),
                           file_name="ipboy_ad_intelligence_report.csv", mime="text/csv")
        st.caption("ROAS não equivale a lucro. Os resultados dependem da qualidade e atribuição dos dados de origem.")

    with tab_advanced:
        st.subheader("Comparação entre períodos")
        data_start, data_end = filtered["date"].min().date(), filtered["date"].max().date()
        compare_start = st.date_input("Início do período a analisar", value=data_start, min_value=data_start, max_value=data_end, key="advanced_compare_start")
        compare_end = st.date_input("Fim do período a analisar", value=data_end, min_value=data_start, max_value=data_end, key="advanced_compare_end")
        if compare_end < compare_start:
            st.error("A data final deve ser igual ou posterior à data inicial.")
        else:
            comparison = compare_periods(filtered, compare_start, compare_end)
            st.caption(f"Período anterior equivalente: {comparison['previous_start'].date()} a {comparison['previous_end'].date()}")
            display_comparison = comparison["table"].copy()
            display_comparison["Variação (%)"] = display_comparison["Variação (%)"].map(lambda value: "—" if pd.isna(value) else f"{value:+.1f}%")
            st.dataframe(display_comparison, use_container_width=True, hide_index=True)
            st.download_button("Descarregar comparação CSV", comparison["table"].to_csv(index=False).encode("utf-8-sig"), file_name="ipboy_comparacao_periodos.csv", mime="text/csv")
            evolution = campaign_evolution(filtered, compare_start, compare_end)
            st.subheader("Evolução diária das campanhas")
            if evolution.empty:
                st.info("Não existem dados no período escolhido.")
            else:
                campaign_names = sorted(evolution["campaign"].unique().tolist())
                campaign_pick = st.multiselect("Campanhas para visualizar", campaign_names, default=campaign_names, key="advanced_campaigns")
                evolution_view = evolution[evolution["campaign"].isin(campaign_pick)]
                if not evolution_view.empty:
                    chart_metric = st.selectbox("Indicador de evolução", ["spend","revenue","clicks","conversions","CTR","CPC","CPA","ROAS"], format_func=lambda value: {"spend":"Investimento (Kz)","revenue":"Receita (Kz)","clicks":"Cliques","conversions":"Conversões","CTR":"CTR (%)","CPC":"CPC (Kz)","CPA":"CPA (Kz)","ROAS":"ROAS"}[value], key="advanced_evolution_metric")
                    chart = px.line(evolution_view, x="date", y=chart_metric, color="campaign", markers=True)
                    chart.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font_color="#dceaff", xaxis_title="Data", yaxis_title=chart_metric, margin=dict(l=5,r=5,t=20,b=5))
                    st.plotly_chart(chart, use_container_width=True)
                    st.dataframe(evolution_view, use_container_width=True, hide_index=True)
                st.download_button("Descarregar evolução CSV", evolution.to_csv(index=False).encode("utf-8-sig"), file_name="ipboy_evolucao_campanhas.csv", mime="text/csv")
            report_html = executive_report_html(filtered, "Demonstração" if not organization_id else str(organization_id), compare_start, compare_end)
            st.subheader("Relatório executivo")
            st.caption("Descarrega o HTML e abre-o no navegador. Para obter PDF, usa Imprimir e Guardar como PDF.")
            st.download_button("Descarregar relatório executivo HTML", report_html.encode("utf-8"), file_name="ipboy_relatorio_executivo.html", mime="text/html")

    with tab_goals:
        st.subheader("Metas por campanha")
        st.caption("Define objetivos mensuráveis e acompanha o resultado no intervalo selecionado. As metas empresariais são guardadas no Supabase.")
        if demo_mode or not organization_id or client is None:
            st.info("A gestão persistente de metas está disponível no espaço empresarial autenticado. A demonstração não guarda metas.")
        else:
            goal_campaign = st.selectbox("Campanha", sorted(filtered["campaign"].unique().tolist()), key="goal_campaign")
            goal_metric = st.selectbox("Indicador da meta", list(METRIC_LABELS), format_func=lambda value: METRIC_LABELS[value], key="goal_metric")
            goal_target = st.number_input("Valor-alvo", min_value=0.0001, value=1.0, step=1.0, key="goal_target")
            goal_start = st.date_input("Início da meta", value=start, key="goal_start")
            goal_end = st.date_input("Fim da meta", value=end, key="goal_end")
            if goal_end < goal_start:
                st.error("A data final deve ser igual ou posterior à data inicial.")
            elif st.button("Guardar meta", type="primary", key="save_campaign_goal"):
                try:
                    client.table("campaign_goals").upsert({
                        "organization_id": str(organization_id),
                        "created_by": str(client.auth.get_user().user.id),
                        "campaign": goal_campaign,
                        "metric": goal_metric,
                        "target_value": float(goal_target),
                        "start_date": goal_start.isoformat(),
                        "end_date": goal_end.isoformat(),
                        "updated_at": pd.Timestamp.now(tz="UTC").isoformat(),
                    }, on_conflict="organization_id,campaign,metric,start_date,end_date").execute()
                    st.success("Meta guardada.")
                    st.rerun()
                except Exception:
                    st.error("Não foi possível guardar a meta. Confirma se a migração da Fase 7 foi aplicada e se tens permissões de owner, admin ou analyst.")
            try:
                response = client.table("campaign_goals").select("id,campaign,metric,target_value,start_date,end_date,created_at").eq("organization_id", str(organization_id)).order("start_date", desc=True).execute()
                goal_rows = response.data or []
                active_goals = [g for g in goal_rows if g["campaign"] in set(filtered["campaign"]) and g["start_date"] <= end.isoformat() and g["end_date"] >= start.isoformat()]
                if not active_goals:
                    st.info("Ainda não existem metas que coincidam com as campanhas e o período selecionados.")
                else:
                    progress_rows = []
                    for goal in active_goals:
                        goal_data = data[(data["campaign"] == goal["campaign"]) & data["date"].dt.date.between(pd.Timestamp(goal["start_date"]).date(), pd.Timestamp(goal["end_date"]).date())]
                        m = summarize_metrics(goal_data) if not goal_data.empty else {"spend":0,"conversions":0,"revenue":0,"ROAS":float("nan"),"CTR":float("nan")}
                        metric_actual = {"spend_max":m["spend"],"conversions_min":m["conversions"],"revenue_min":m["revenue"],"roas_min":m["ROAS"],"ctr_min":m["CTR"]}[goal["metric"]]
                        evaluation = evaluate_goal(goal["metric"], 0 if pd.isna(metric_actual) else metric_actual, float(goal["target_value"]))
                        progress_rows.append({"Campanha":goal["campaign"],"Indicador":evaluation["metric_label"],"Atual":evaluation["actual"],"Meta":evaluation["target"],"Progresso (%)":evaluation["progress_pct"],"Estado":evaluation["status"],"Início":goal["start_date"],"Fim":goal["end_date"]})
                    st.dataframe(pd.DataFrame(progress_rows), use_container_width=True, hide_index=True)
            except Exception:
                st.error("Não foi possível carregar as metas. Confirma se a migração da Fase 7 já foi aplicada no Supabase.")


    with tab_alerts:
        st.subheader("Alertas inteligentes e deteção de anomalias")
        st.caption("Compara cada campanha com o seu próprio histórico diário. Os alertas são heurísticos e ajudam a priorizar investigação; não tomam ações automáticas.")
        for alert in build_smart_alerts(filtered):
            st.write(f"• {alert}")
        anomalies = detect_anomalies(filtered)
        if anomalies.empty:
            st.info("Ainda não há anomalias robustas a apresentar. São necessárias pelo menos cinco observações diárias anteriores por campanha.")
        else:
            view = anomalies.copy()
            view["date"] = pd.to_datetime(view["date"]).dt.date
            view = view.rename(columns={
                "date": "Data", "campaign": "Campanha", "metric": "Indicador",
                "actual": "Valor atual", "baseline": "Mediana histórica",
                "change_pct": "Variação (%)", "severity": "Severidade", "message": "Explicação"
            })
            st.dataframe(view, use_container_width=True, hide_index=True)
            st.download_button(
                "Descarregar anomalias CSV",
                view.to_csv(index=False).encode("utf-8-sig"),
                file_name="ipboy_anomalias_campanhas.csv",
                mime="text/csv",
            )
        st.caption("Antes de agir, confirma tracking, atrasos de atribuição, alterações de orçamento, sazonalidade e importações incompletas.")

supabase_ready = configured_supabase()
if not supabase_ready:
    with st.sidebar:
        st.markdown('<span class="pill">DEMO MODE</span>', unsafe_allow_html=True)
        st.caption("Autenticação multiempresa ainda não está ligada. Só usa dados fictícios aqui.")
    st.warning("A área multiempresa está preparada no código, mas ainda não está ativada. Não uses dados reais de clientes até configurar e testar o Supabase e as políticas RLS.")
    demo_data = pd.read_csv(DEMO_FILE)
    demo_data, errors = validate_data(demo_data)
    if errors or demo_data is None:
        st.error("Os dados internos da demonstração não passaram a validação.")
        st.stop()
    with st.sidebar:
        st.header("Dados de demonstração")
        source = st.radio("Fonte", ["Demonstração fictícia", "Importar ficheiro"], key="demo_source")
        uploaded = st.file_uploader("Importar CSV ou Excel (sessão temporária)", type=["csv","xlsx","xls"], key="demo_upload") if source == "Importar ficheiro" else None
    if source == "Importar ficheiro":
        if uploaded is None:
            st.info("Carrega um ficheiro para analisar nesta sessão. Os dados não são guardados como conta empresarial.")
            st.stop()
        try:
            raw = load_uploaded(uploaded)
        except Exception as exc:
            st.error(f"Falha ao ler ficheiro: {exc}")
            st.stop()
        demo_data, errors = validate_data(raw)
        if errors or demo_data is None:
            for error in errors:
                st.error(error)
            st.stop()
    render_dashboard(demo_data, demo_mode=(source == "Demonstração fictícia"))
    st.stop()

# Supabase is configured: require authentication before showing organization data.
client = get_client()
if "supabase_access_token" in st.session_state and "supabase_refresh_token" in st.session_state:
    try:
        client.auth.set_session(st.session_state["supabase_access_token"], st.session_state["supabase_refresh_token"])
    except Exception:
        # Never leave stale identity or organization state after an invalid session.
        for key in ["supabase_user", "supabase_access_token", "supabase_refresh_token", "active_org_id"]:
            st.session_state.pop(key, None)
        st.rerun()

if not st.session_state.get("supabase_user"):
    st.subheader("Acede ao teu espaço")
    st.caption("Cada utilizador só verá organizações e campanhas permitidas pelas políticas de segurança da base de dados.")
    login_tab, signup_tab = st.tabs(["Entrar", "Criar conta"])
    with login_tab:
        with st.form("login_form"):
            email = st.text_input("E-mail", key="login_email")
            password = st.text_input("Palavra-passe", type="password", key="login_password")
            submitted = st.form_submit_button("Entrar", type="primary")
        if submitted:
            try:
                user, session = sign_in(client, email, password)
                st.session_state["supabase_user"] = {"id": user.id, "email": user.email}
                st.session_state["supabase_access_token"] = session.access_token
                st.session_state["supabase_refresh_token"] = session.refresh_token
                st.rerun()
            except Exception as exc:
                st.error(f"Não foi possível iniciar sessão: {exc}")
    with signup_tab:
        with st.form("signup_form"):
            first_name = st.text_input("Primeiro nome", key="signup_first_name")
            last_name = st.text_input("Último nome", key="signup_last_name")
            new_email = st.text_input("E-mail", key="signup_email")
            new_password = st.text_input("Palavra-passe (mínimo recomendado: 12 caracteres)", type="password", key="signup_password")
            submitted_signup = st.form_submit_button("Criar conta")
        if submitted_signup:
            try:
                result = sign_up(client, new_email, new_password, first_name, last_name)
                if getattr(result, "session", None):
                    st.success("Conta criada. Já podes entrar.")
                else:
                    st.success("Conta criada. Se a confirmação de e-mail estiver ativa, abre o link enviado para a tua caixa de entrada (verifica também o spam) e depois regressa aqui para iniciar sessão.")
            except Exception as exc:
                st.error(f"Não foi possível criar a conta: {exc}")
    st.stop()

user = st.session_state["supabase_user"]
try:
    profile_rows = client.rpc("get_my_profile", {}).execute().data or []
    current_profile = profile_rows[0] if profile_rows else {}
except Exception:
    current_profile = {}
current_display_name = " ".join(
    part for part in [
        str(current_profile.get("first_name", "")).strip(),
        str(current_profile.get("last_name", "")).strip(),
    ] if part
) or "Utilizador"

with st.sidebar:
    st.markdown(f"**Sessão:** {current_display_name}")
    with st.expander("Editar o meu perfil"):
        with st.form("edit_my_profile_form"):
            profile_first = st.text_input("Primeiro nome", value=str(current_profile.get("first_name", "")), key="profile_first_name")
            profile_last = st.text_input("Último nome", value=str(current_profile.get("last_name", "")), key="profile_last_name")
            save_profile = st.form_submit_button("Guardar nome")
        if save_profile:
            try:
                client.rpc(
                    "update_my_profile",
                    {"new_first_name": profile_first, "new_last_name": profile_last},
                ).execute()
                st.success("Nome atualizado.")
                st.rerun()
            except Exception as exc:
                st.error("Não foi possível atualizar o nome.")
                st.caption(str(exc))
    if st.button("Terminar sessão"):
        try:
            sign_out(client)
        except Exception:
            st.warning("A sessão remota não pôde ser terminada normalmente. Os dados locais desta sessão serão limpos.")
        finally:
            for key in ["supabase_user","supabase_access_token","supabase_refresh_token","active_org_id"]:
                st.session_state.pop(key, None)
            st.rerun()

try:
    organizations = get_organizations(client)
except Exception as exc:
    st.error("Não foi possível carregar as organizações. Confirma se executaste o SQL de configuração e as políticas de segurança.")
    st.exception(exc)
    st.stop()

# Only show recovery UI when a creator-owned organization is actually missing
# the current user's membership. Previously this listed every organization created
# by the user, even after recovery had succeeded.
try:
    membership_result = (
        client.table("organization_members")
        .select("organization_id,role")
        .eq("user_id", str(user.get("id", "")))
        .execute()
    )
    memberships = membership_result.data or []
    membership_org_ids = {str(row.get("organization_id")) for row in memberships}
except Exception as exc:
    st.warning("Não foi possível verificar as associações de acesso. Atualiza a página e, se persistir, verifica as políticas RLS.")
    st.exception(exc)
    st.stop()

orphan_candidates = [
    item for item in organizations
    if str(item.get("created_by", "")) == str(user.get("id", ""))
    and str(item.get("id", "")) not in membership_org_ids
]
if orphan_candidates:
    with st.expander("Problemas de acesso ao espaço empresarial"):
        st.write("Foi encontrado um espaço criado pela tua conta sem associação de membro. Podes reparar o acesso do proprietário.")
        recovery_org = st.selectbox(
            "Espaço criado pela tua conta",
            orphan_candidates,
            format_func=lambda item: item["name"],
            key="owner_recovery_org",
        )
        if st.button("Recuperar acesso de proprietário", type="primary"):
            try:
                recovered_id = client.rpc(
                    "create_organization_and_owner",
                    {"organization_name": recovery_org["name"]},
                ).execute().data
                if str(recovered_id) == str(recovery_org["id"]):
                    st.success("A associação do proprietário foi confirmada.")
                else:
                    st.error("A função não devolveu o ID do espaço esperado. Não foi feita nenhuma alteração adicional pela aplicação.")
                st.rerun()
            except Exception as exc:
                st.error(f"Não foi possível recuperar o acesso: {exc}")
                st.caption("Confirma que executaste a versão atualizada da migração SQL no Supabase.")

if not organizations:
    st.subheader("Criar o primeiro espaço empresarial")
    st.write("Este espaço ficará associado à tua conta. Depois poderás convidar membros através da gestão de acessos que construiremos na próxima etapa.")
    with st.form("create_org_form"):
        org_name = st.text_input("Nome da empresa ou espaço")
        create = st.form_submit_button("Criar espaço", type="primary")
    if create:
        try:
            create_organization(client, user["id"], org_name.strip())
            st.success("Espaço criado.")
            st.rerun()
        except Exception as exc:
            st.error(f"Não foi possível criar o espaço: {exc}")
    st.stop()

org_names = {item["id"]: item["name"] for item in organizations}
default_index = 0
if st.session_state.get("active_org_id") in org_names:
    default_index = list(org_names).index(st.session_state["active_org_id"])
selected_org = st.selectbox("Espaço empresarial", list(org_names), index=default_index, format_func=lambda oid: org_names[oid])
st.session_state["active_org_id"] = selected_org

# Organization member directory. Database RPC checks membership and returns names/roles only.
current_membership = next(
    (row for row in memberships if str(row.get("organization_id")) == str(selected_org)),
    None,
)
current_role = str(current_membership.get("role", "")) if current_membership else ""

ROLE_LABELS = {
    "owner": "Proprietário",
    "admin": "Administrador",
    "analyst": "Analista",
    "viewer": "Visualizador",
}
with st.expander("👥 Membros e funções", expanded=False):
    st.caption(f"Organização: {org_names[selected_org]}")
    st.caption(f"A tua função: **{ROLE_LABELS.get(current_role, 'Membro')}**")
    try:
        member_response = client.rpc(
            "get_org_members", {"target_org": str(selected_org)}
        ).execute()
        org_members = member_response.data or []
    except Exception as exc:
        org_members = []
        st.error("Não foi possível carregar a lista de membros desta organização.")
        st.caption(str(exc))

    if org_members:
        members_view = pd.DataFrame([
            {
                "Nome": row.get("display_name") or "Membro sem nome",
                "Função": ROLE_LABELS.get(str(row.get("role")), "Membro"),
            }
            for row in org_members
        ])
        st.dataframe(members_view, use_container_width=True, hide_index=True)
    else:
        st.info("Ainda não foi possível apresentar os membros desta organização.")

    if current_role in {"owner", "admin"}:
        st.markdown("#### Adicionar membro")
        st.caption(
            "Introduz o e-mail com que a pessoa se registou. O e-mail é usado apenas "
            "para localizar a conta e não é apresentado na lista de membros."
        )
        allowed_add_roles = ["analyst", "viewer"] if current_role == "admin" else [
            "admin", "analyst", "viewer"
        ]
        with st.form(f"add_member_form_{selected_org}"):
            target_email_add = st.text_input(
                "E-mail da conta já registada",
                placeholder="pessoa@exemplo.com",
                key=f"add_member_email_{selected_org}",
            ).strip()
            target_role_add = st.selectbox(
                "Função inicial",
                allowed_add_roles,
                format_func=lambda value: ROLE_LABELS.get(value, value),
                key=f"add_member_role_{selected_org}",
            )
            add_member_submit = st.form_submit_button("Adicionar membro", type="primary")
        if add_member_submit:
            try:
                if not target_email_add or "@" not in target_email_add:
                    st.error("Introduz um endereço de e-mail válido.")
                else:
                    client.rpc(
                        "manage_org_member_add_by_email",
                        {
                            "target_org": str(selected_org),
                            "target_email": target_email_add,
                            "target_role": target_role_add,
                        },
                    ).execute()
                    st.success("Membro adicionado com sucesso.")
                    st.rerun()
            except Exception as exc:
                error_text = str(exc).lower()
                error_code = str(getattr(exc, "code", "") or "")
                if (
                    error_code == "23505"
                    or "23505" in error_text
                    or "already a member of this organization" in error_text
                ):
                    st.info("Esta pessoa já faz parte desta organização.")
                else:
                    st.error(
                        "Não foi possível adicionar o membro. Verifica se a conta está "
                        "registada e se tens permissão para atribuir essa função."
                    )
                    st.caption(str(exc))

        st.markdown("#### Alterar função ou remover membro")
        manageable_members = [
            row for row in org_members
            if (
                current_role == "owner"
                or (
                    current_role == "admin"
                    and row.get("role") in {"analyst", "viewer"}
                )
            )
        ]
        if not manageable_members:
            st.info("Não existem membros que a tua função permita gerir.")
        else:
            member_labels = {
                f"{row.get('display_name') or 'Membro sem nome'} · {ROLE_LABELS.get(str(row.get('role')), 'Membro')}": row
                for row in manageable_members
            }
            selected_member_label = st.selectbox(
                "Membro",
                list(member_labels.keys()),
                key=f"manage_member_select_{selected_org}",
            )
            selected_member_row = member_labels[selected_member_label]
            update_roles = (
                ["admin", "analyst", "viewer"]
                if current_role == "admin"
                else ["owner", "admin", "analyst", "viewer"]
            )
            with st.form(f"update_member_form_{selected_org}"):
                new_member_role = st.selectbox(
                    "Nova função",
                    update_roles,
                    index=update_roles.index(selected_member_row["role"])
                    if selected_member_row["role"] in update_roles else 0,
                    format_func=lambda value: ROLE_LABELS.get(value, value),
                    key=f"update_member_role_{selected_org}_{selected_member_row['user_id']}",
                )
                update_member_submit = st.form_submit_button("Guardar função")
            if update_member_submit:
                try:
                    client.rpc(
                        "manage_org_member_update",
                        {
                            "target_org": str(selected_org),
                            "target_user": str(selected_member_row["user_id"]),
                            "new_role": new_member_role,
                        },
                    ).execute()
                    st.success("Função atualizada.")
                    st.rerun()
                except Exception as exc:
                    st.error("Não foi possível atualizar a função.")
                    st.caption(str(exc))

            confirm_remove = st.checkbox(
                "Confirmo que pretendo remover o membro selecionado.",
                key=f"confirm_remove_member_{selected_org}_{selected_member_row['user_id']}",
            )
            if st.button(
                "Remover membro",
                key=f"remove_member_{selected_org}_{selected_member_row['user_id']}",
                disabled=not confirm_remove,
            ):
                try:
                    client.rpc(
                        "manage_org_member_remove",
                        {
                            "target_org": str(selected_org),
                            "target_user": str(selected_member_row["user_id"]),
                        },
                    ).execute()
                    st.success("Membro removido.")
                    st.rerun()
                except Exception as exc:
                    st.error("Não foi possível remover o membro.")
                    st.caption(str(exc))

with st.sidebar:
    st.header("Dados da empresa")
    uploaded = st.file_uploader("Importar CSV ou Excel", type=["csv","xlsx","xls"], key="org_upload")
    if uploaded is not None and st.button("Validar e guardar na empresa", type="primary"):
        try:
            parsed, errors = validate_data(load_uploaded(uploaded))
            if errors or parsed is None:
                for error in errors:
                    st.error(error)
            else:
                inserted_count = save_campaign_rows(client, selected_org, user["id"], parsed, uploaded.name)
                if inserted_count == 0:
                    st.info("Este ficheiro já foi importado com os mesmos dados. Não foram adicionadas linhas duplicadas.")
                else:
                    st.success(f"{inserted_count} linhas guardadas de forma atómica.")
                st.rerun()
        except Exception as exc:
            st.error(f"Não foi possível guardar os dados: {exc}")

    with st.expander("Histórico de importações", expanded=False):
        st.caption("Últimas 100 importações deste espaço empresarial.")
        try:
            history_response = client.rpc(
                "get_campaign_import_history",
                {"target_org": str(selected_org)},
            ).execute()
            history_rows = history_response.data or []
            if history_rows:
                history_frame = pd.DataFrame([
                    {
                        "Ficheiro": row.get("source_filename", ""),
                        "Linhas importadas": row.get("rows_inserted", 0),
                        "Data": pd.to_datetime(row.get("imported_at"), errors="coerce"),
                    }
                    for row in history_rows
                ])
                st.dataframe(history_frame, use_container_width=True, hide_index=True)
            else:
                st.info("Ainda não existem importações registadas.")
        except Exception:
            st.error("Não foi possível carregar o histórico. Confirma se a migração de histórico já foi aplicada no Supabase.")

try:
    company_data = load_campaign_rows(client, selected_org)
except Exception as exc:
    st.error("Não foi possível carregar os dados desta empresa. Verifica as tabelas e as políticas RLS.")
    st.exception(exc)
    st.stop()

if company_data.empty:
    st.info("Este espaço ainda não tem dados. Importa um relatório CSV/Excel na barra lateral. Até lá, podes explorar a demonstração fictícia.")
    with st.expander("Abrir demonstração sem misturar dados da empresa"):
        demo = pd.read_csv(DEMO_FILE)
        demo, errors = validate_data(demo)
        if not errors and demo is not None:
            render_dashboard(demo, demo_mode=True)
else:
    st.caption(f"Espaço empresarial: {org_names[selected_org]} · {len(company_data)} registos carregados")
    render_dashboard(company_data, demo_mode=False, organization_id=selected_org, client=client, user_email=user.get("email"))
