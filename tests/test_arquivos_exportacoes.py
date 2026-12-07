"""Evidências do item 2.4: CSV seguro, exportações e API no mesmo menu."""
from __future__ import annotations

import ast
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api.main import app
from utils.arquivos_exportacoes import (
    MAX_UPLOAD_BYTES, csv_para_download, exportar_clp, exportar_nominais,
    exportar_por_habitante, ler_csv_temporario, panorama_importacao,
)
from utils.indicadores_externos import TEXTO_SAUDE

ROOT = Path(__file__).resolve().parents[1]
CLIENTE = TestClient(app)


def test_menu_unifica_api_com_arquivos_na_ordem_aprovada():
    arvore = ast.parse((ROOT / "app.py").read_text(encoding="utf-8"))
    menu = next(no for no in ast.walk(arvore) if isinstance(no, ast.Call)
                and isinstance(no.func, ast.Attribute) and no.func.attr == "navigation")
    itens = [next(k.value.value for k in pg.keywords if k.arg == "title")
             for pg in menu.args[0].elts]
    assert itens == ["App", "ODS 16 e transparência", "Gastos públicos",
                     "Dados oficiais", "Arquivos e exportações", "Conteúdo da Web",
                     "Assistente IA"]
    assert "API FastAPI" not in itens
    assert len([v for v in itens if "Arquivos" in v]) == 1
    assert (ROOT / "pages/3_Arquivos.py").is_file()  # histórico preservado, fora do menu


def test_pagina_concentra_upload_download_e_api_sem_parar_quando_offline():
    texto = (ROOT / "pages/5_API_FastAPI.py").read_text(encoding="utf-8")
    for trecho in ("st.file_uploader(", "st.download_button(",
                   "st.tabs(", "consultar_dados_oficiais(", "consultar_populacao_ibge(",
                   "consultar_ranking_clp(", "consultar_despesas(",
                   "cadastrar_despesa(", 'TEXTO_SAUDE', 'st.dataframe('):
        assert trecho in texto
    assert "st.stop()" not in texto
    assert "obter_amostra(" not in texto  # base ilustrativa não atende exportação oficial
    ast.parse(texto)


def test_importacao_utf8_com_virgula_e_ponto_virgula():
    virgula = ler_csv_temporario(b"uf,valor\nSP,10\nGO,20\n", "despesas.csv")
    assert virgula.shape == (2, 2)
    assert virgula.iloc[1]["valor"] == "20"
    semicolon = ler_csv_temporario("estado;valor\nSão Paulo;12\n".encode("utf-8-sig"), "base.CSV")
    assert list(semicolon.columns) == ["estado", "valor"]
    assert semicolon.iloc[0]["estado"] == "São Paulo"


@pytest.mark.parametrize("payload,nome,erro", [
    (b"", "base.csv", "vazio"),
    (b"a,b\n1,2\n", "base.xlsx", "extensão"),
    (b"\xff", "base.csv", "UTF-8"),
    (b"a,b\x00\n1,2", "base.csv", "binário"),
    (b"a,b\n", "base.csv", "não possui registros"),
    (b"a,b\n1,2\n", "base.csv.exe", "extensão"),
])
def test_importacao_rejeita_arquivo_invalido(payload, nome, erro):
    with pytest.raises(ValueError, match=erro):
        ler_csv_temporario(payload, nome)


def test_importacao_rejeita_arquivo_maior_que_5_mb():
    with pytest.raises(ValueError, match="5 MB"):
        ler_csv_temporario(b"a" * (MAX_UPLOAD_BYTES + 1), "grande.csv")


def test_importacao_apenas_inspeciona_e_informa_qualidade():
    tabela = ler_csv_temporario(b"uf,valor\nSP,1\nSP,1\nGO,\n", "teste.csv")
    info = panorama_importacao(tabela)
    assert info == {"registros": 3, "colunas": 2, "celulas_sem_valor": 1,
                    "linhas_duplicadas": 1}


def test_csv_exportado_e_utf8_e_neutraliza_formulas():
    df = pd.DataFrame({"estado": ["São Paulo", "=2+2", "-5", "@SUM(1)"],
                       "valor_reais": [1.0, 2.0, 3.0, 4.0]})
    resultado = csv_para_download(df)
    assert resultado.startswith(b"\xef\xbb\xbf")
    texto = resultado.decode("utf-8-sig")
    assert "São Paulo" in texto and "'=2+2" in texto and "'-5" in texto and "'@SUM(1)" in texto
    assert df.iloc[1]["estado"] == "=2+2"  # sem mutar quadro do usuário


def _consultar(rota, parametros=None):
    r = CLIENTE.get(rota, params=parametros or {})
    assert r.status_code == 200, r.text
    return pd.DataFrame(r.json()["dados"])


def test_exportacao_nominal_consulta_base_real_sem_amostra():
    oficiais = _consultar("/dados-oficiais", {"ano": 2025, "limite": 1000})
    assert len(oficiais) == 81
    resultado = exportar_nominais(oficiais, ano=2025, ufs=["SP", "GO"],
                                  funcoes=["Educação", "Saúde"])
    assert len(resultado) == 4
    assert set(resultado["uf"]) == {"SP", "GO"}
    assert set(resultado["funcao"]) == {"Educação", "Saúde"}
    assert resultado["fonte_url"].str.startswith("https://").all()
    assert resultado["valor_reais"].gt(0).all()
    assert ("amostra_academica" not in set(resultado.columns))


def test_exportacao_percapita_reutiliza_ibge_e_calculo_completo():
    oficiais = _consultar("/dados-oficiais", {"ano": 2025, "limite": 1000})
    habitantes = _consultar("/indicadores-externos/populacao", {"ano": 2025})
    resultado, pendencias = exportar_por_habitante(
        oficiais, habitantes, ano=2025, ufs=["SP", "GO"], funcoes=["Educação"],
    )
    assert not pendencias
    assert len(resultado) == 2
    assert all(resultado["valor_por_habitante"] > 0)
    assert all(abs(l.valor_por_habitante - l.valor_reais / l.populacao) < 1e-7
               for l in resultado.itertuples())


def test_exportacao_clp_nao_reclassifica_ufs_filtradas():
    ranking = _consultar("/indicadores-externos/rankings",
                        {"edicao": 2025, "area": "Educação"})
    filtrado = exportar_clp(ranking, edicao=2025, ufs=["GO", "BA"], area="Educação")
    assert len(filtrado) == 2
    assert set(filtrado["uf"]) == {"GO", "BA"}
    assert "posicao" in filtrado.columns and "pontuacao" in filtrado.columns
    assert filtrado.set_index("uf")["posicao"].to_dict() == \
        ranking.set_index("uf").loc[["GO", "BA"], "posicao"].to_dict()
    assert filtrado["fonte_url"].str.startswith("https://").all()


def test_saude_apresenta_justificativa_e_nao_exporta_ranking():
    assert "não é apresentada" in TEXTO_SAUDE
    with pytest.raises(ValueError, match="Saúde"):
        exportar_clp(pd.DataFrame(), edicao=2025, ufs=["SP"], area="Saúde")


def test_erro_de_filtro_nao_e_tratado_como_zero():
    with pytest.raises(ValueError):
        exportar_nominais(pd.DataFrame(), ano=2025, ufs=[], funcoes=["Educação"])


def test_rotas_api_existentes_inalteradas():
    assert CLIENTE.get("/health").json() == {"status": "ok"}
    assert CLIENTE.get("/despesas", params={"origem": "amostra_academica"}).status_code == 200
    assert CLIENTE.get("/docs").status_code == 200
