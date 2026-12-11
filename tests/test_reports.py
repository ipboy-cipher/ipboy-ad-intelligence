import pandas as pd
import pytest
from src.reports import campaign_evolution, compare_periods, executive_report_html

def sample():
    return pd.DataFrame({"date":pd.to_datetime(["2026-11-01","2026-11-02","2026-11-03","2026-11-04"]),"campaign":["A"]*4,"spend":[100,100,150,150],"impressions":[1000]*4,"clicks":[100,100,50,50],"conversions":[10,10,5,5],"revenue":[500,500,250,250]})

def test_compare_periods_equal_length_adjacent_windows():
    result=compare_periods(sample(),"2026-11-03","2026-11-04")
    assert result["previous_start"]==pd.Timestamp("2026-11-01") and result["previous_end"]==pd.Timestamp("2026-11-02")
    assert result["current_metrics"]["spend"]==300 and result["previous_metrics"]["spend"]==200
    assert result["table"].set_index("Indicador").loc["Investimento","Variação (%)"]==50

def test_change_from_zero_is_undefined():
    result=compare_periods(sample().assign(spend=0),"2026-11-03","2026-11-04")
    assert pd.isna(result["table"].set_index("Indicador").loc["Investimento","Variação (%)"])

def test_campaign_evolution_aggregates_same_campaign_day():
    data=pd.concat([sample(),sample().iloc[[0]]],ignore_index=True)
    result=campaign_evolution(data,"2026-11-01","2026-11-02")
    row=result[(result["date"]==pd.Timestamp("2026-11-01"))&(result["campaign"]=="A")].iloc[0]
    assert row["spend"]==200 and row["clicks"]==200 and row["CTR"]==10

def test_reversed_dates_are_rejected():
    with pytest.raises(ValueError): compare_periods(sample(),"2026-11-04","2026-11-01")

def test_html_escapes_organization_name():
    html=executive_report_html(sample(),"<script>alert(1)</script>","2026-11-01","2026-11-04")
    assert "<script>alert(1)</script>" not in html and "&lt;script&gt;" in html
    assert "Relatório executivo" in html
