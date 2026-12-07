# Arquivos e exportações — atendimento ao item 2.4

**Atualização posterior (06/12/2026):** a versão completa passou em 310 testes automatizados, 10 avisos e 0 falhas. A contagem de 291 neste documento pertence à entrega anterior de Arquivos e exportações.

A página **Arquivos e exportações**, no menu principal, após **Dados oficiais**, reúne três áreas: **Exportar dados**, **Importar CSV** e **API FastAPI**. A integração foi feita sem modificar o tratamento fiscal, as rotas HTTP, o cache ou o estado de sessão do Streamlit.

## 1. Exportar dados do projeto

A aba permite baixar três conjuntos, a partir das rotas já existentes da FastAPI:

- **Despesas nominais — Siconfi:** registros declarados do RREO, Anexo 02, 6º bimestre, com seleção de exercício (2021–2025), UFs e funções. Os campos de origem, como `fonte_url`, permanecem no arquivo.
- **Despesas por habitante — Siconfi e IBGE:** subtotal das funções escolhidas dividido pela população da UF no mesmo ano, sem correção inflacionária. O cálculo reutiliza `utils/indicadores_externos.py`. Registros fiscais incompletos ficam fora do subtotal com aviso, sem preenchimento artificial de zeros.
- **Posições e pontuações — CLP:** educação e segurança pública por edição, com a posição e a pontuação publicadas. A seleção de UFs não recalcula o ranking. Em Saúde, apresenta-se o texto metodológico aprovado, sem inventar classificação.

Os CSVs são preparados em UTF-8 com BOM (facilita a abertura em planilhas) e são disponibilizados com metadados da base de origem. Os downloads dependem de a FastAPI estar ativa.

## 2. Importar CSV

O usuário escolhe um arquivo de extensão `.csv`, codificado em UTF-8, com até **5 MB**, **50 mil registros** e **80 colunas**. O programa aceita CSV separado por vírgula, ponto e vírgula ou tabulação. O arquivo é lido em memória e submetido a verificações estruturais. A interface informa registros, colunas, campos vazios e linhas repetidas e exibe prévia das primeiras 200 linhas.

É possível baixar uma cópia do conteúdo lido. O projeto não utiliza os arquivos enviados para alterar suas fontes oficiais ou recalcular resultados fiscais. Não há um banco de dados de uploads nem uma função de publicação automática de arquivos. A checagem de estrutura **não valida a origem ou autenticidade do arquivo enviado**.

## 3. FastAPI na mesma página

A aba **API FastAPI** mantém a demonstração de consultas à amostra acadêmica e aos dados manuais, inclusive `GET /despesas`, `GET /estatisticas` e `POST /despesas`. Cadastros manuais são explicitamente identificados como **não verificados** e permanecem apartados da base Siconfi. Não publique a API com o endpoint de cadastro em rede pública sem autenticação e controles adicionais. A documentação técnica continua em `http://127.0.0.1:8000/docs`.

Quando a API estiver desligada, as abas de exportação mostram mensagens de indisponibilidade, mas a aba de importação de CSV continua utilizável.

## 4. Implementação e testes

- `app.py`: menu único com **Arquivos e exportações**.
- `pages/5_API_FastAPI.py`: três abas e a demonstração da FastAPI.
- `utils/arquivos_exportacoes.py`: leitura, verificação, preparo dos conjuntos e conversão CSV.
- `tests/test_arquivos_exportacoes.py`: verificações de estrutura, erros, valores reais das fontes, exportação e navegação.
- `pages/3_Arquivos.py`: histórico preservado fora do menu, sem alimentar as bases oficiais.

**Validação automatizada nesta entrega:** 291 testes aprovados, dez avisos de depreciação, nenhuma falha. Não foi realizada uma sessão visual com Streamlit no computador do usuário; sua conferência continua necessária antes da apresentação. A API não precisou de novas rotas, pois os endpoints oficiais existentes já suportam as exportações.
