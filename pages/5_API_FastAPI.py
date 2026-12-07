"""Importação de CSV, exportações oficiais e demonstração da FastAPI em uma página.

A importação é temporária. Dados enviados não alteram Siconfi, IBGE ou CLP.
A FastAPI continua disponível via /docs, independentemente do menu Streamlit.
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from services.siconfi import FUNCOES_CODIGO, UF_IBGE
from utils.api_client import (
    APIIndisponivel, base_url, cadastrar_despesa, consultar_dados_oficiais,
    consultar_despesas, consultar_estatisticas, consultar_populacao_ibge,
    consultar_ranking_clp, verificar_api,
)
from utils.arquivos_exportacoes import (
    MAX_UPLOAD_BYTES, csv_para_download, exportar_clp, exportar_nominais,
    exportar_por_habitante, ler_csv_temporario, panorama_importacao,
)
from utils.dados import ESTADOS, FUNCOES
from utils.indicadores_externos import TEXTO_SAUDE

st.set_page_config(page_title="Arquivos e exportações", page_icon="📁", layout="wide")
st.title("📁 Arquivos e exportações")
st.write(
    "Importe um arquivo CSV para conferir seu conteúdo, baixe os dados utilizados "
    "no projeto e consulte os serviços da FastAPI."
)
st.caption(
    "Os arquivos enviados são apenas visualizados nesta sessão. "
    "Não são incorporados às bases oficiais."
)

aba_exportar, aba_importar, aba_api = st.tabs(
    ["Exportar dados", "Importar CSV", "API FastAPI"]
)

with aba_exportar:
    st.subheader("Baixar dados do projeto")
    st.write(
        "Escolha o conjunto de dados, o ano e as UFs. Os arquivos incluem as "
        "informações de origem disponíveis para conferência."
    )
    tipo = st.selectbox(
        "Dados para exportação",
        ["Despesas nominais — Siconfi", "Despesas por habitante — Siconfi e IBGE",
         "Posições e pontuações — CLP"],
        key="tipo_exportacao_arquivos",
    )
    ano = st.selectbox("Exercício ou edição", list(range(2025, 2020, -1)),
                       key="ano_exportacao_arquivos")
    ufs = st.multiselect(
        "Unidades da Federação", sorted(UF_IBGE), default=sorted(UF_IBGE),
        format_func=lambda uf: f"{uf} — {UF_IBGE[uf][1]}",
        key="ufs_exportacao_arquivos",
    )
    if not ufs:
        st.info("Selecione pelo menos uma UF para preparar o arquivo.")
    elif tipo == "Posições e pontuações — CLP":
        area = st.selectbox("Área do ranking", ["Educação", "Segurança Pública", "Saúde"],
                            key="area_exportacao_arquivos")
        if area == "Saúde":
            st.info(TEXTO_SAUDE)
        else:
            st.caption(
                "As posições e pontuações foram publicadas pelo Centro de Liderança "
                "Pública. A classificação é mantida como publicada, inclusive após filtrar UFs."
            )
            try:
                ranking = consultar_ranking_clp(edicao=int(ano), area=area)
                exportacao = exportar_clp(ranking, edicao=int(ano), ufs=ufs, area=area)
                st.metric("Estados selecionados", len(exportacao))
                st.dataframe(exportacao, use_container_width=True, hide_index=True)
                st.download_button(
                    "Baixar ranking do CLP (CSV)", data=csv_para_download(exportacao),
                    file_name=f"clp_{area.lower().replace(' ', '_')}_{ano}.csv",
                    mime="text/csv", key="download_arquivo_clp",
                )
            except (APIIndisponivel, ValueError, KeyError, TypeError, OSError) as erro:
                st.error(f"Não foi possível preparar o ranking: {erro}")
    else:
        funcoes = st.multiselect(
            "Funções de governo", list(FUNCOES_CODIGO), default=list(FUNCOES_CODIGO),
            key="funcoes_exportacao_arquivos",
        )
        if not funcoes:
            st.info("Selecione ao menos uma função para continuar.")
        else:
            st.caption(
                "Despesas liquidadas dos governos estaduais e do DF (RREO, Anexo 02, 6º bimestre). "
                "Os valores são nominais, sem correção pela inflação."
            )
            try:
                oficial = consultar_dados_oficiais(ano=int(ano))
                if tipo == "Despesas nominais — Siconfi":
                    exportacao = exportar_nominais(
                        oficial, ano=int(ano), ufs=ufs, funcoes=funcoes,
                    )
                    arquivo_nome = f"siconfi_nominal_{ano}.csv"
                    legenda = "Baixar despesas nominais (CSV)"
                else:
                    habitantes = consultar_populacao_ibge(ano=int(ano))
                    exportacao, pendencias = exportar_por_habitante(
                        oficial, habitantes, ano=int(ano), ufs=ufs, funcoes=funcoes,
                    )
                    if pendencias:
                        st.warning(
                            "Algumas UFs não têm todas as funções selecionadas e foram "
                            "excluídas do subtotal: " + ", ".join(p["uf"] for p in pendencias)
                        )
                    st.caption(
                        "Despesa por habitante = subtotal das funções selecionadas ÷ população "
                        "IBGE do mesmo exercício. Não representa todo o orçamento estadual."
                    )
                    arquivo_nome = f"siconfi_por_habitante_ibge_{ano}.csv"
                    legenda = "Baixar despesas por habitante (CSV)"
                if exportacao.empty:
                    st.info("Não há registros completos para a seleção. Ausência não significa zero.")
                else:
                    st.metric("Registros disponíveis", len(exportacao))
                    st.dataframe(exportacao, use_container_width=True, hide_index=True)
                    st.download_button(
                        legenda, data=csv_para_download(exportacao),
                        file_name=arquivo_nome, mime="text/csv",
                        key="download_arquivos_fiscais",
                    )
            except (APIIndisponivel, ValueError, KeyError, TypeError, OSError) as erro:
                st.error(f"Não foi possível preparar a exportação: {erro}")

with aba_importar:
    st.subheader("Conferir arquivo CSV")
    st.write(
        "Envie um CSV em UTF-8, com até 5 MB. O arquivo será aberto para consulta e "
        "poderá ser baixado novamente, mas não substituirá os dados do projeto."
    )
    arquivo = st.file_uploader(
        "Escolher arquivo CSV", type=["csv"], key="arquivo_csv_analise",
        help=f"Limite: {MAX_UPLOAD_BYTES // (1024 * 1024)} MB; até 50 mil linhas e 80 colunas.",
    )
    if arquivo is not None:
        try:
            importado = ler_csv_temporario(arquivo.getvalue(), arquivo.name)
            indicadores = panorama_importacao(importado)
            st.success("CSV recebido e lido com sucesso. Nenhum dado oficial foi modificado.")
            a, b, c = st.columns(3)
            a.metric("Registros", indicadores["registros"])
            b.metric("Colunas", indicadores["colunas"])
            c.metric("Células sem valor", indicadores["celulas_sem_valor"])
            if indicadores["linhas_duplicadas"]:
                st.warning(f"O arquivo tem {indicadores['linhas_duplicadas']} linhas repetidas.")
            st.dataframe(importado.head(200), use_container_width=True, hide_index=True)
            st.caption("Prévia de até 200 registros. A conferência estrutural não comprova a origem nem a veracidade dos dados.")
            st.download_button(
                "Baixar cópia do CSV conferido", csv_para_download(importado),
                file_name="arquivo_conferido.csv", mime="text/csv",
                key="download_csv_importado",
            )
        except (ValueError, TypeError, OSError) as erro:
            st.error(f"O CSV não pôde ser importado: {erro}")

with aba_api:
    st.subheader("Serviços da FastAPI")
    st.write(
        "A FastAPI conecta o Streamlit aos dados e ao Qwen local. "
        "A documentação interativa está disponível no endereço abaixo."
    )
    st.code(f"{base_url()}/docs", language="text")
    st.caption("Para iniciar a API no PowerShell: python -m uvicorn api.main:app --host 127.0.0.1 --port 8000 --workers 1")
    if not verificar_api():
        st.warning(
            "A FastAPI está desligada ou inacessível. Inicie-a no terminal para "
            "usar as consultas e cadastros. A importação de CSV continua disponível."
        )
    else:
        st.success("FastAPI online: GET /health retornou status ok.")
        st.write(
            "Os formulários abaixo demonstram as rotas de uma API personalizada. "
            "A amostra histórica e os cadastros manuais não são dados fiscais oficiais."
        )
        with st.expander("Consultar registros de demonstração — GET /despesas"):
            col1, col2, col3 = st.columns(3)
            uf = col1.selectbox("UF", ["Todas", *ESTADOS], key="api_demo_uf")
            origem_exibida = col2.selectbox(
                "Origem", ["Amostra ilustrativa", "Registros manuais"],
                key="api_demo_origem",
            )
            origem = "amostra_academica" if origem_exibida == "Amostra ilustrativa" else "manual"
            funcao = col3.selectbox("Função", ["Todas", *FUNCOES], key="api_demo_funcao")
            try:
                filtrados = consultar_despesas(
                    sigla=None if uf == "Todas" else uf, origem=origem,
                    funcao=None if funcao == "Todas" else funcao,
                )
                st.metric("Registros retornados pela FastAPI", len(filtrados))
                st.dataframe(filtrados, use_container_width=True, hide_index=True)
            except (APIIndisponivel, ValueError) as erro:
                st.error(f"Consulta GET falhou: {erro}")
            with st.expander("Estatísticas — GET /estatisticas"):
                try:
                    st.json(consultar_estatisticas(origem=origem))
                except APIIndisponivel as erro:
                    st.error(str(erro))

        with st.expander("Cadastrar um registro manual — POST /despesas"):
            st.warning(
                "A API não possui login. Use POST apenas em ambiente local de estudo. "
                "O registro será marcado como manual/não verificado e ficará fora do Siconfi."
            )
            with st.form("cadastro_despesa", clear_on_submit=True):
                a, b = st.columns(2)
                sigla = a.selectbox("UF do cadastro", list(ESTADOS))
                ano_manual = b.number_input("Ano", min_value=2000, max_value=2100,
                                            value=2025, step=1)
                funcao_nova = st.selectbox("Função do cadastro", FUNCOES)
                c, d = st.columns(2)
                valor = c.number_input("Valor da despesa (R$)", min_value=0.0,
                                       value=1000.0, step=100.0)
                populacao = d.number_input("População", min_value=1, max_value=300_000_000,
                                           value=1_000_000, step=1)
                enviar = st.form_submit_button("Enviar POST para a FastAPI")
            if enviar:
                try:
                    novo = cadastrar_despesa({
                        "sigla": sigla, "ano": int(ano_manual), "funcao": funcao_nova,
                        "valor_despesa": float(valor), "populacao": int(populacao),
                    })
                    st.success(f"Registro criado via POST: {novo['id_registro']} (origem: {novo['origem']}).")
                    st.json(novo)
                except APIIndisponivel as erro:
                    st.error(f"Cadastro POST falhou: {erro}")
