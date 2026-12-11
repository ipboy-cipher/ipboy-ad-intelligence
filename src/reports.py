"""Advanced campaign reporting: period comparisons, trends and HTML exports."""
from html import escape
import pandas as pd
from src.metrics import summarize_metrics

LABELS = {"spend":"Investimento","impressions":"Impressões","clicks":"Cliques","conversions":"Conversões","revenue":"Receita","CPC":"CPC","CTR":"CTR","CPA":"CPA","ROAS":"ROAS"}
COLUMNS = ["date","campaign","spend","impressions","clicks","conversions","revenue"]

def _normalize(data):
    missing=[c for c in COLUMNS if c not in data.columns]
    if missing: raise ValueError("Colunas em falta: "+", ".join(missing))
    frame=data[COLUMNS].copy()
    frame["date"]=pd.to_datetime(frame["date"],errors="coerce").dt.normalize()
    frame=frame.dropna(subset=["date","campaign"])
    for c in COLUMNS[2:]: frame[c]=pd.to_numeric(frame[c],errors="coerce").fillna(0)
    return frame

def _empty():
    return pd.DataFrame(columns=["spend","impressions","clicks","conversions","revenue"])

def _metrics(frame):
    return summarize_metrics(frame) if not frame.empty else summarize_metrics(_empty())

def compare_periods(data,start_date,end_date):
    start,end=pd.Timestamp(start_date).normalize(),pd.Timestamp(end_date).normalize()
    if end<start: raise ValueError("A data final deve ser igual ou posterior à data inicial.")
    frame=_normalize(data); days=(end-start).days+1
    prev_end,prev_start=start-pd.Timedelta(days=1),start-pd.Timedelta(days=days)
    current=frame[frame["date"].between(start,end)]
    previous=frame[frame["date"].between(prev_start,prev_end)]
    now,old=_metrics(current),_metrics(previous); rows=[]
    for key,label in LABELS.items():
        a,b=old[key],now[key]
        change=None if pd.isna(a) or pd.isna(b) or (a==0 and b!=0) else (0.0 if a==0 else (b-a)/abs(a)*100)
        rows.append({"Indicador":label,"Período anterior":a,"Período selecionado":b,"Variação (%)":change})
    return {"start":start,"end":end,"previous_start":prev_start,"previous_end":prev_end,"current_rows":len(current),"previous_rows":len(previous),"current_metrics":now,"previous_metrics":old,"table":pd.DataFrame(rows)}

def campaign_evolution(data,start_date,end_date):
    start,end=pd.Timestamp(start_date).normalize(),pd.Timestamp(end_date).normalize()
    if end<start: raise ValueError("A data final deve ser igual ou posterior à data inicial.")
    frame=_normalize(data); frame=frame[frame["date"].between(start,end)]
    cols=["date","campaign","spend","impressions","clicks","conversions","revenue","CPC","CTR","CPA","ROAS"]
    if frame.empty: return pd.DataFrame(columns=cols)
    out=frame.groupby(["date","campaign"],as_index=False).agg(spend=("spend","sum"),impressions=("impressions","sum"),clicks=("clicks","sum"),conversions=("conversions","sum"),revenue=("revenue","sum"))
    out["CPC"]=out["spend"].div(out["clicks"].where(out["clicks"]!=0))
    out["CTR"]=out["clicks"].div(out["impressions"].where(out["impressions"]!=0))*100
    out["CPA"]=out["spend"].div(out["conversions"].where(out["conversions"]!=0))
    out["ROAS"]=out["revenue"].div(out["spend"].where(out["spend"]!=0))
    return out.sort_values(["date","campaign"]).reset_index(drop=True)

def _fmt(key,value):
    if pd.isna(value): return "—"
    if key in ("spend","revenue","CPC","CPA"): return f"{value:,.2f} Kz"
    if key=="CTR": return f"{value:.2f}%"
    if key=="ROAS": return f"{value:.2f}x"
    return f"{value:,.0f}"

def executive_report_html(data,organization_name,start_date,end_date):
    start,end=pd.Timestamp(start_date).normalize(),pd.Timestamp(end_date).normalize()
    frame=_normalize(data); selected=frame[frame["date"].between(start,end)]
    metrics=_metrics(selected); comparison=compare_periods(frame,start,end)
    metric_rows="".join("<tr><th>{}</th><td>{}</td></tr>".format(escape(LABELS[k]),_fmt(k,metrics[k])) for k in LABELS)
    compare_rows=[]
    for _,row in comparison["table"].iterrows():
        label=str(row["Indicador"]); key=next((k for k,v in LABELS.items() if v==label),"")
        change="—" if pd.isna(row["Variação (%)"]) else "{:+.1f}%".format(row["Variação (%)"])
        compare_rows.append("<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>".format(escape(label),_fmt(key,row["Período anterior"]),_fmt(key,row["Período selecionado"]),change))
    campaigns=selected.groupby("campaign",as_index=False).agg(Investimento=("spend","sum"),Impressões=("impressions","sum"),Cliques=("clicks","sum"),Conversões=("conversions","sum"),Receita=("revenue","sum"))
    campaigns["ROAS"]=campaigns["Receita"].div(campaigns["Investimento"].where(campaigns["Investimento"]!=0))
    campaign_rows=[]
    for _,row in campaigns.iterrows():
        roas="—" if pd.isna(row["ROAS"]) else "{:.2f}x".format(row["ROAS"])
        campaign_rows.append("<tr><td>{}</td><td>{:,.2f}</td><td>{:,.0f}</td><td>{:,.0f}</td><td>{:,.2f}</td><td>{:,.2f}</td><td>{}</td></tr>".format(escape(str(row["campaign"])),row["Investimento"],row["Impressões"],row["Cliques"],row["Conversões"],row["Receita"],roas))
    template="""<!doctype html><html lang="pt"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Relatório executivo — IPBOY Ad Intelligence</title><style>
body{font-family:Arial,sans-serif;color:#142033;margin:36px;line-height:1.45}h1{color:#075985}h2{margin-top:28px;color:#0f2942}.meta{color:#526579}table{border-collapse:collapse;width:100%;margin-top:12px;font-size:13px}th,td{border:1px solid #d7e0e8;padding:8px;text-align:right}th:first-child,td:first-child{text-align:left}th{background:#edf5fb}.note{margin-top:22px;font-size:12px;color:#526579}@media print{body{margin:15mm}}</style></head><body>
<h1>IPBOY Ad Intelligence</h1><h2>Relatório executivo</h2><p class="meta"><b>Organização:</b> {org}<br><b>Período:</b> {start} a {end}<br><b>Gerado em:</b> {generated}</p>
<h2>Indicadores principais</h2><table><tbody>{metrics}</tbody></table><h2>Comparação com período anterior</h2><p class="meta">{prev_start} a {prev_end}</p>
<table><thead><tr><th>Indicador</th><th>Anterior</th><th>Selecionado</th><th>Variação</th></tr></thead><tbody>{comparison}</tbody></table>
<h2>Desempenho por campanha</h2><table><thead><tr><th>Campanha</th><th>Investimento (Kz)</th><th>Impressões</th><th>Cliques</th><th>Conversões</th><th>Receita (Kz)</th><th>ROAS</th></tr></thead><tbody>{campaigns}</tbody></table>
<p class="note">Relatório gerado a partir dos dados importados. Variações não provam causalidade; ROAS não equivale a lucro. Confirma a moeda e a atribuição dos dados. Para PDF, usa Imprimir e Guardar como PDF no navegador.</p></body></html>"""
    return (template.replace("{org}", escape(str(organization_name)))
        .replace("{start}", str(start.date())).replace("{end}", str(end.date()))
        .replace("{generated}", pd.Timestamp.now().strftime("%Y-%m-%d %H:%M"))
        .replace("{metrics}", metric_rows).replace("{prev_start}", str(comparison["previous_start"].date()))
        .replace("{prev_end}", str(comparison["previous_end"].date()))
        .replace("{comparison}", "".join(compare_rows)).replace("{campaigns}", "".join(campaign_rows)))
