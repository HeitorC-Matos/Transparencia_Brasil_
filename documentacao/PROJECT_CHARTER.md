# Project Charter — Transparência Brasil (atualizado em dezembro de 2026)

## 1. Por que o projeto existe

Os portais públicos divulgam informações sobre despesas, mas nem sempre é simples para o cidadão encontrar e entender esses dados. O Transparência Brasil foi criado para apresentar parte dessas informações em gráficos e tabelas mais acessíveis, além de permitir perguntas e explicações em linguagem natural. O projeto não pretende classificar estados como mais eficientes apenas porque gastaram menos.

## 2. Objetivo, público e relação com o ODS

O objetivo geral é facilitar a consulta e a comparação de informações sobre despesas públicas estaduais, usando Python, dados abertos e inteligência artificial local. O principal público é o cidadão comum; estudantes, jornalistas e pesquisadores também podem utilizar o sistema. O trabalho está relacionado ao pilar **Governança** do ESG e ao **ODS 16**, especialmente às metas **16.6** (instituições responsáveis e transparentes) e **16.10** (acesso à informação).

### Metas e indicadores de sucesso

Para verificar se a aplicação está cumprindo os objetivos definidos, foram estabelecidas metas ligadas à cobertura dos dados, à confiabilidade e ao acesso à informação. As três primeiras já podem ser conferidas nos arquivos do projeto. As duas últimas dependem de testes práticos com usuários e, por isso, ainda não são consideradas alcançadas.

| Objetivo relacionado | Indicador e meta | Como verificar | Situação |
|---|---|---|---|
| Permitir comparações nacionais | Cobrir **27 UFs, cinco exercícios (2021–2025) e três funções**, totalizando **405 combinações** | Conferir UFs, anos e funções no CSV do Siconfi | **Alcançada:** 405/405 registros, sem combinações repetidas |
| Facilitar a conferência de fontes (ODS 16.10) | **100% dos registros fiscais** com URL, data de coleta e hash | Conferir os três campos nos registros do CSV oficial | **Alcançada:** 405/405 registros com esses campos preenchidos |
| Oferecer consultas confiáveis | **100% dos testes automatizados aprovados** na versão avaliada | Executar `python -m pytest -q` e registrar o resultado | **Alcançada na versão atual (06/12/2026):** 310/310 testes aprovados |
| Tornar a informação mais acessível (ODS 16.10) | Pelo menos **4 de 5 participantes (80%)** devem localizar uma despesa e sua fonte, sem ajuda | Aplicar a mesma tarefa a cinco pessoas, registrando se concluíram em até cinco minutos | **A avaliar:** teste com usuários ainda não realizado |
| Apoiar o controle social (ODS 16.6) | Pelo menos **4 de 5 participantes (80%)** devem comparar dados e formular uma pergunta objetiva para o órgão público | Pedir aos participantes que comparem duas UFs e redijam uma pergunta baseada na fonte consultada | **A avaliar:** teste com usuários ainda não realizado |

Os dois últimos indicadores medem se o painel **ajuda a utilizar** informações públicas. Não são indicadores oficiais do ODS 16 e não comprovam, por si só, melhoria institucional ou impacto social.

## 3. Escopo que foi implementado

- A proposta original previa três estados (São Paulo, Goiás e Bahia), despesas totais, proporções no orçamento e despesas por habitante, com uso principal dos dados anuais do DCA e população do IBGE.
- A versão atual trabalha com **26 estados e o Distrito Federal**, exercícios **2021 a 2025**, e três funções: **Educação, Saúde e Segurança Pública**.
- O indicador fiscal utilizado é **despesa liquidada acumulada até o sexto bimestre**, extraído do **RREO, Anexo 02, do Siconfi**, sem os registros intraorçamentários.
- A base consolidada incluída no projeto tem **405 registros** (27 UFs × 5 exercícios × 3 funções), sem pendências no manifesto da coleta.
- A página Gastos públicos exibe o **total das despesas das funções selecionadas** para cada UF e exercício. A participação percentual se refere a esse recorte e não ao orçamento inteiro do estado. A série populacional do IBGE foi acrescentada à aplicação. Na aba **Por habitante e rankings**, o Python divide a despesa nominal das funções selecionadas pela população da mesma UF/ano, sem correção inflacionária; também apresenta posições e notas CLP em Educação e Segurança. Não há ranking de Saúde.

## 4. Recursos entregues

| Recurso | Situação |
|---|---|
| Coleta fiscal pela API do Siconfi | Implementada e documentada. |
| Coleta de páginas institucionais por Beautiful Soup e Selenium | Implementada; quatro documentos armazenados. |
| Dashboard Streamlit | Implementado na página **Gastos públicos**, com filtros e estatísticas nacionais. |
| API FastAPI | Implementada, com rotas, validações e tratamento de erros. |
| IA local | Qwen3-4B-Instruct-2507 para sumarização documental, explicações e perguntas fiscais. |
| Engenharia de prompts | Três versões testadas; experimento real em JSON disponível. |
| Testes | 310 testes automatizados aprovados na versão atual; 10 avisos e 0 falhas. |

A página **App** apresenta o projeto e a página **ODS 16 e transparência** explica sua relação com o controle social. **Gastos públicos** reúne gráficos e indicadores; **Dados oficiais** permite conferir registros; **Arquivos e exportações** reúne download, importação de CSV e demonstração da FastAPI; **Conteúdo da Web** apresenta textos institucionais; e **Assistente IA** recebe perguntas e pedidos de resumo.

## 5. Fontes e tecnologias

- Fontes fiscais: API do Siconfi/Tesouro Nacional, RREO, Anexo 02.
- Fontes textuais: ONU Brasil (ODS 16), Tesouro Nacional, CGU e página governamental de transparência ativa.
- Tecnologias: Python, Streamlit, FastAPI, Requests, Beautiful Soup, Selenium, Pandas, Pydantic e Qwen executado localmente.
- Organização: cinco fases do **Team Data Science Process (TDSP)**.

## 6. Riscos, cuidados e metas de aceitação

Os valores fiscais são declarações ao Siconfi; o sistema não realiza auditoria independente dos demonstrativos. A amostra inicial de nove registros é **ilustrativa** e permanece separada da base oficial. Nos cálculos, dados ausentes não devem ser transformados em zero. As respostas do Qwen podem ter erros; os valores e fontes devem ser conferidos na aplicação.

A aceitação técnica foi verificada com **310 testes automatizados** e o autor informou ter executado a aplicação completa em seu computador sem encontrar problemas. Isso não substitui a conferência amostral dos valores diretamente nos demonstrativos. Como evoluções possíveis, ficam a ampliação do escopo de funções, validações adicionais da série IBGE e novas avaliações dos prompts.

## 7. Entregas e evidências

O trabalho mantém o código e os dados consolidados no repositório, com os relatórios de coleta e os resultados do experimento de IA em `documentacao/`. O documento completo revisado é [`TDSP_ARTEFATOS_REVISADOS.pdf`](TDSP_ARTEFATOS_REVISADOS.pdf), acompanhado da versão editável `.docx`. O PDF original foi guardado em `documentacao/historico/`, para comparação.
