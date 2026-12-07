# Dados populacionais IBGE e rankings do CLP — 2021 a 2025

## O que foi acrescentado

A página **Gastos públicos**, na aba **Por habitante e rankings**, combina três fontes distintas sem misturá-las:

1. **Siconfi/Tesouro Nacional:** despesas liquidadas acumuladas até o 6º bimestre, RREO Anexo 02, nas funções Educação, Saúde e Segurança Pública, exceto intraorçamentárias. Os 405 registros originais foram preservados.
2. **IBGE:** população de cada UF no exercício selecionado. A série possui 135 linhas (27 UFs × 5 exercícios).
3. **CLP — Centro de Liderança Pública:** **posições e pontuações publicadas** nos pilares Educação e Segurança Pública do Ranking de Competitividade dos Estados. São 270 linhas (27 UFs × 5 edições × 2 pilares).

O CLP é uma instituição **independente**, e não um órgão governamental. Seu ranking utiliza dados de fontes públicas e metodologia própria. **Não foi calculada uma nova classificação com base nos valores de despesa.**

## Despesa nominal e por habitante

- **Despesa nominal:** o valor liquidado declarado ao Siconfi no ano selecionado, para as funções escolhidas.
- **Despesa por habitante:** o **subtotal nominal das funções escolhidas dividido pela população do IBGE da mesma UF e exercício**.

`despesa_por_habitante = subtotal_despesas_liquidadas_R$ / populacao_IBGE`

As duas medidas permanecem em **R$ nominais**. Não há correção de inflação pelo IPCA nem cálculo de valores em reais de poder de compra constante. A soma de duas ou três funções não corresponde ao orçamento total do estado. O DF acumula competências estaduais e municipais; comparações com outros estados exigem essa ressalva. Valores faltantes não são substituídos por zero.

### Tipos de informação populacional por ano

| Ano | Referência populacional | Observação |
|---|---|---|
| 2021 | Estimativa populacional IBGE 2021 | Série anterior à divulgação do Censo de 2022. |
| 2022 | Censo Demográfico de 2022 | Resultado censitário; não é estimativa. |
| 2023 | Projeção populacional para 2023 (revisão IBGE divulgada na compilação estadual) | Não é a mesma base metodológica usada para 2021 e 2024. |
| 2024 | Estimativa populacional IBGE 2024 | Estimativa publicada para o exercício. |
| 2025 | Estimativa populacional IBGE 2025 | Referência de 1º de julho de 2025. |

**Fontes:** a compilação 2020–2024 publicada pela **FAPESPA**, agência de estatística do Governo do Pará, identifica o IBGE como fonte primária. Para 2025, foi utilizado o quadro de UFs do documento publicado diretamente pelo IBGE. A fonte exata de cada registro está no CSV.

- Série 2020–2024: https://www.fapespa.pa.gov.br/sistemas/pcn2024/tabelas/2-demografia/1-populacao-total-estimativas-populacionais-e-censo-demografico-2020-2024.htm
- Estimativas 2025 IBGE: https://ftp.ibge.gov.br/Estimativas_de_Populacao/Estimativas_2025/POP2025_20251031.pdf

A aplicação trabalha com **cópias locais identificadas** dessas bases, servidas pela FastAPI. Não depende de consultar a internet durante cada interação; por isso, a atualização dos números exige conferir e atualizar o CSV de origem.

## Posição e pontuação dos pilares CLP

O arquivo `data/clp/rankings_pilares_2021_2025.csv` guarda, por UF, edição e pilar:

- posição de 1º a 27º, **conforme publicada pelo CLP**;
- pontuação de 0 a 100, **conforme publicada pelo CLP**;
- ano da **edição** (2021–2025), área, instituição, URL e página do relatório.

Os dados foram transcritos das tabelas **“Desempenhos das UFs em cada pilar — I”** nos relatórios técnicos correspondentes, sem recomputar indicadores ou notas. A edição 2025 está em documento hospedado em URL de 2026; **o ano da edição, impresso no relatório, é 2025**.

**Documentos CLP (links no CSV):**

- 2021: https://clp.org.br/wp-content/uploads/2024/08/Relatorio_tecnico_2021_set_24-1.pdf
- 2022: https://plataformagtd.consad.org.br/wp-content/uploads/2022/12/Relatorio_tecnico_2022_set_22.pdf
- 2023: https://clp.org.br/wp-content/uploads/2024/05/Relatorio_tecnico-Estados_2023.pdf
- 2024: https://emtempo.com.br/wp-content/uploads/2024/08/Relatorio-Ranking-dos-Estados-2024.pdf
- 2025: https://clp.org.br/wp-content/uploads/2026/03/Relatorio_tecnico_2026_03_10.pdf

**Importante:** a edição do ranking não significa que todos os indicadores foram coletados naquele mesmo ano. Os critérios e pesos da classificação podem mudar entre edições. Assim, uma posição não traduz toda a qualidade dos serviços públicos de uma UF e não permite provar relação causal com seus gastos.

## E a área de Saúde?

A aplicação utiliza uma mensagem impessoal, sem criar classificação artificial:

> **Por que o ranking de Saúde não está disponível?**
>
> Não foi identificada uma classificação de Saúde que permita comparar de maneira consistente o desempenho das 27 unidades federativas brasileiras durante todo o período de 2021 a 2025.
>
> Embora existam indicadores relevantes sobre a saúde pública, eles analisam aspectos específicos e não representam, isoladamente, a qualidade dos serviços de saúde de cada estado.
>
> Dessa forma, a classificação não é apresentada para evitar comparações que possam levar a interpretações equivocadas.
>
> Os dados de despesas públicas com Saúde permanecem disponíveis para consulta e comparação no painel.

A opção Saúde **não oferece uma tabela de classificação**, mas a despesa nominal e por habitante de Saúde continua consultável.

## Fluxo técnico, arquivos e atualização

1. CSVs `data/ibge` e `data/clp` contêm os recortes históricos, com indicação das fontes.
2. `utils/indicadores_externos.py` valida 27 UFs por ano, unicidade de chaves, notas, posições e população positiva. Soma apenas combinações fiscais completas e calcula o per capita.
3. `api/routes/indicadores_externos.py` expõe `GET /indicadores-externos/populacao?ano=2025` e `GET /indicadores-externos/rankings?edicao=2025&area=Educação`, ambos com modelos Pydantic de resposta.
4. `utils/api_client.py` consulta os novos endpoints; `utils/indicadores_ui.py` cria tabelas, gráfico e botões de download; `utils/dashboard_ui.py` integra a aba nova.
5. `tests/test_indicadores_externos.py` confere cobertura, integridade, casos conhecidos, cálculos e contratos da API.

**Limitação atual da IA:** o campo “Perguntar aos dados” do Qwen continua processando as consultas fiscais nominais já existentes. A aba nova mostra números e classificações **determinísticos**, sem pedir ao modelo para inventar notas ou realizar os cálculos. Não se deve afirmar que a interpretação automática de perguntas sobre os novos rankings já está implantada.
