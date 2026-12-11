# Fase 3 — isolamento multiempresa

## Automatizado
Executa `pytest -q`. Os testes em `tests/test_tenant_isolation.py` verificam que a camada Python:
- aplica sempre o filtro `organization_id` ao ler métricas;
- não devolve métricas de outra organização no teste de contrato;
- encaminha importações para a RPC atómica com a organização explicitamente selecionada;
- rejeita divergência entre o ID do utilizador fornecido e a sessão autenticada antes de chamar a RPC.

Estes são testes de contrato da aplicação, não substituem a validação de segurança do PostgreSQL.

## Auditoria de configuração Supabase
Executa o conteúdo de `supabase/tests/security_posture_audit.sql` no SQL Editor do projeto de teste. Cada verificação devolve PASS/FAIL. Investiga todos os FAIL antes de promover alterações.

## Teste funcional obrigatório com duas contas
1. Cria utilizadores A e B e organizações A e B, sem associação cruzada.
2. Importa um registo distinto em cada organização.
3. Com A, confirma que só aparecem as organizações e métricas às quais A pertence.
4. Com B, repete a verificação e tenta chamar a RPC de importação para a organização A. A operação deve ser recusada.
5. Repete com uma conta viewer: a importação deve ser recusada.
6. Confirma que um utilizador anónimo não consegue ler ou alterar tabelas empresariais.
7. Testa o utilizador com acesso a duas organizações e confirma que a troca do seletor não mistura os dados.
8. Guarda capturas dos resultados e remove os dados de teste.

## Critério de aceitação
- Todos os testes Python passam.
- Todas as verificações SQL são PASS.
- Os testes de duas contas demonstram isolamento real no Supabase.
- Não se usam chaves service-role no Streamlit nem se desativa RLS para fazer os testes passar.
