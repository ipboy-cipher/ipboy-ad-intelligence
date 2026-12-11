# IPBOY Ad Intelligence

**Transformamos dados publicitários em decisões mais claras.**

IPBOY Ad Intelligence é um MVP de análise de campanhas publicitárias, desenvolvido em Python e Streamlit. Esta primeira versão utiliza dados fictícios ou ficheiros CSV/Excel fornecidos pelo utilizador.

## Funcionalidades do MVP 0.1

- Dashboard de investimento, impressões, cliques e conversões.
- Cálculo agregado de CPC, CTR, CPA e ROAS.
- Filtros por campanha e período.
- Gráficos de investimento e receita ao longo do tempo.
- Alertas explicáveis para investigar variações de desempenho.
- Exportação do resumo por campanha para CSV.
- Validação das colunas e dos valores importados.

## Executar

Requer Python 3.10 ou superior.

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```

## Formato dos dados

CSV ou Excel com as colunas:

`date, campaign, spend, impressions, clicks, conversions, revenue`

- `date`: data da observação.
- `campaign`: nome da campanha.
- `spend`: investimento em Kz.
- `impressions`: impressões.
- `clicks`: cliques.
- `conversions`: conversões atribuídas.
- `revenue`: receita atribuída, em Kz.

Os nomes de algumas colunas comuns em português e inglês são normalizados automaticamente. Os dados de exemplo em `data/demo_campaigns.csv` são totalmente fictícios.

## Definições

- **CPC** = investimento ÷ cliques.
- **CTR** = cliques ÷ impressões × 100.
- **CPA** = investimento ÷ conversões.
- **ROAS** = receita atribuída ÷ investimento.

ROAS não é lucro. Os resultados dependem da qualidade e da atribuição dos dados fornecidos. Quando o denominador é zero, a métrica fica indisponível.

## Estado e limitações

Esta versão é apenas um protótipo analítico. Não se liga automaticamente às contas de anúncios, não contém autenticação multiempresa e não altera campanhas. Não introduza dados confidenciais de clientes nesta demonstração.

As próximas etapas planeadas são testes automatizados, revisão das regras de análise, autenticação e separação segura dos dados por empresa, seguida de integrações oficiais com APIs publicitárias.
