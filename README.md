# IPBOY Ad Intelligence

**Transformamos dados publicitários em decisões mais claras.**

MVP em Python + Streamlit para analisar campanhas publicitárias. Inclui dashboard, importação CSV/Excel, métricas, alertas explicáveis, exportação e analista com modo local. O código inclui a integração inicial com Supabase para contas e espaços empresariais, mas esta só fica ativa depois de configurar e testar a infraestrutura.

## Funcionalidades

- CPC, CTR, CPA e ROAS calculados a partir dos totais.
- Filtros por campanha e período, gráficos e exportação CSV.
- Importação e validação de CSV/XLSX.
- Analista local baseado em regras; integração opcional com Gemini (preferencial) ou OpenAI API.
- Autenticação Supabase e dados com escopo por organização, após configuração.
- RLS no PostgreSQL para isolar organizações e limitar operações por função.

## Executar localmente

Python 3.10+:

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```

## Formato dos ficheiros

`date, campaign, spend, impressions, clicks, conversions, revenue`

- `date`: data; `campaign`: nome; `spend`: investimento em Kz se a origem estiver em Kz.
- `impressions`, `clicks`: contagens; `conversions`: conversões atribuídas; `revenue`: receita atribuída.

## Ativar autenticação e espaços empresariais

1. Cria um projeto no Supabase.
2. Abre o SQL Editor e executa o conteúdo de `supabase/schema.sql`.
3. Em **Authentication → URL Configuration**, define o **Site URL** como o endereço publicado da aplicação: `https://ipboy-ad-intelligence-ivxu8pubw5qbuf4yaaqtck.streamlit.app`. Em **Redirect URLs**, adiciona esse endereço e, para desenvolvimento local, `http://localhost:8501/**`. Os redirecionamentos têm de estar na lista permitida do Supabase.
4. Em **Authentication → Providers → Email**, confirma que o registo por e-mail está ativo e decide se vais exigir confirmação de e-mail.
5. Na aplicação Streamlit, abre Settings → Secrets e adiciona:

```toml
SUPABASE_URL = "https://TEU-PROJETO.supabase.co"
SUPABASE_ANON_KEY = "A-TUA-CHAVE-PUBLICA-ANON"
SUPABASE_EMAIL_REDIRECT_URL = "https://ipboy-ad-intelligence-ivxu8pubw5qbuf4yaaqtck.streamlit.app"
```

`SUPABASE_EMAIL_REDIRECT_URL` é opcional. Se definires, o endereço tem de constar da lista **Redirect URLs**. Depois, cria uma conta com um e-mail de teste, abre a confirmação e regressa à aplicação para iniciar sessão. Se o e-mail não chegar, verifica spam e os registos de autenticação do Supabase.

6. Reinicia a aplicação e testa com duas contas e duas organizações distintas. Confirma que uma conta não consegue ler os dados da outra.

Usa apenas a chave pública anon/publishable. **Nunca coloques a service_role key no Streamlit, no navegador ou no GitHub.**

## Ativar análise externa por IA (opcional)

Gemini é o fornecedor preferencial quando existe `GEMINI_API_KEY`; se não estiver configurada, a aplicação pode usar OpenAI com `OPENAI_API_KEY`. Em Streamlit Settings → Secrets, adiciona apenas o fornecedor que pretendes utilizar:

```toml
GEMINI_API_KEY = "A-TUA-CHAVE-GEMINI-NOVA"
GEMINI_MODEL = "gemini-2.5-flash"
```

Ou, como alternativa:

```toml
OPENAI_API_KEY = "A-TUA-CHAVE-OPENAI"
```

A análise externa só é usada quando o utilizador marca a caixa de consentimento e carrega em Gerar análise. São enviados totais agregados por campanha; não são enviados identificadores de utilizador nem linhas brutas. Não incluas dados pessoais ou informação confidencial desnecessária. Sem chave ou sem consentimento, a análise local funciona sem chamada externa. Se o fornecedor falhar, a aplicação regressa à análise local baseada em regras.

## Segurança e estado

- Sem Supabase configurado, a aplicação mantém-se em modo de demonstração e os uploads ficam apenas na sessão.
- O código de autenticação e as políticas RLS estão preparados, mas ainda têm de ser ativados e testados num projeto Supabase antes de introduzir dados reais.
- Não é um sistema de gestão de anúncios: não publica nem altera campanhas automaticamente.
- ROAS não equivale a lucro; as conclusões dependem da qualidade e da atribuição dos dados.
