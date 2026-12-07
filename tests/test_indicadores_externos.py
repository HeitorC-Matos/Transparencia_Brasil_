"""Cobertura, procedência e contratos IBGE/CLP e per capita sem inflação."""
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api.main import app
from utils.api_client import consultar_populacao_ibge, consultar_ranking_clp
from utils.indicadores_externos import (
    TEXTO_SAUDE, carregar_populacao, carregar_rankings,
    despesas_por_habitante, ranking_por_edicao,
)
from utils.estatisticas_oficiais import validar_oficiais

ROOT = Path(__file__).resolve().parents[1]


def test_cobertura_populacao_135_ufs_exercicios():
    df = carregar_populacao()
    assert len(df) == 135
    assert df.groupby('ano').size().to_dict() == {ano: 27 for ano in range(2021, 2026)}
    assert df.loc[(df.uf == 'SP') & (df.ano == 2025), 'populacao'].iat[0] == 46081801
    assert df.loc[(df.uf == 'DF') & (df.ano == 2022), 'populacao'].iat[0] == 2817381
    assert 'Censo' in df.loc[df.ano == 2022, 'tipo_serie'].iat[0]


def test_rankings_270_posicoes_reais_por_area_edicao():
    df = carregar_rankings()
    assert len(df) == 270
    for _, frame in df.groupby(['edicao','area']):
        assert set(frame['posicao']) == set(range(1, 28))
    edu = ranking_por_edicao(df, edicao=2025, area='Educação')
    seg = ranking_por_edicao(df, edicao=2025, area='Segurança Pública')
    assert edu.iloc[0].uf == 'SP' and edu.iloc[0].pontuacao == 100
    assert seg.iloc[0].uf == 'SC' and seg.iloc[0].pontuacao == 100
    assert edu.loc[edu.uf == 'GO', 'posicao'].iat[0] == 10
    assert seg.loc[seg.uf == 'GO', 'posicao'].iat[0] == 11


def test_validacao_rejeita_populacao_nula(tmp_path):
    df = carregar_populacao()
    df.loc[0, 'populacao'] = 0
    p = tmp_path/'pop.csv'; df.to_csv(p,index=False)
    with pytest.raises(ValueError,match='População'):
        carregar_populacao(p)


def test_validacao_rejeita_ranking_sem_uf(tmp_path):
    df = carregar_rankings().iloc[:-1]
    p=tmp_path/'rank.csv';df.to_csv(p,index=False)
    with pytest.raises(ValueError,match='Cobertura'):
        carregar_rankings(p)


def test_saude_nao_recebe_ranking_artificial():
    assert 'Não foi identificada uma classificação de Saúde' in TEXTO_SAUDE
    assert 'Os dados de despesas públicas com Saúde permanecem disponíveis' in TEXTO_SAUDE
    with pytest.raises(ValueError):
        ranking_por_edicao(carregar_rankings(), edicao=2025, area='Saúde')


def test_despesas_por_habitante_usam_siconfi_e_ibge_completo():
    df = pd.read_csv(ROOT/'data'/'siconfi'/'despesas_oficiais.csv')
    base = validar_oficiais(df)
    pop = carregar_populacao()
    res, faltantes = despesas_por_habitante(base, pop, ano=2025, ufs=['GO','SP'], funcoes=['Educação'])
    assert len(res) == 2 and not faltantes
    sp = res.loc[res.uf == 'SP'].iloc[0]
    assert sp.populacao == 46081801
    despesa = base.loc[(base.uf == 'SP') & (base.ano == 2025) & (base.funcao == 'Educação'), 'valor_reais'].iat[0]
    assert sp.valor_por_habitante == pytest.approx(despesa / 46081801)


def test_subtotal_tres_funcoes_nao_e_orcamento_total():
    base = validar_oficiais(pd.read_csv(ROOT/'data/siconfi/despesas_oficiais.csv'))
    pop = carregar_populacao()
    res, _ = despesas_por_habitante(base, pop, ano=2025, ufs=['GO'], funcoes=['Educação','Saúde'])
    esperado = base.loc[(base.uf=='GO') & (base.ano==2025) & (base.funcao.isin(['Educação','Saúde'])), 'valor_reais'].sum()
    assert res.iloc[0].valor_reais == pytest.approx(esperado)
    assert res.iloc[0].valor_por_habitante == pytest.approx(esperado / 7423629)


def test_uf_incompleta_nao_e_computada_automaticamente():
    base = validar_oficiais(pd.read_csv(ROOT/'data/siconfi/despesas_oficiais.csv'))
    base = base.loc[~((base.uf=='GO') & (base.ano==2025) & (base.funcao=='Saúde'))]
    res, pend = despesas_por_habitante(base, carregar_populacao(), ano=2025, ufs=['GO','SP'], funcoes=['Educação','Saúde'])
    assert list(res.uf)==['SP']
    assert pend[0]['uf']=='GO'


def test_api_ibge_e_clp_com_response_models():
    c=TestClient(app)
    r=c.get('/indicadores-externos/populacao',params={'ano':2025})
    assert r.status_code == 200 and r.json()['total']==27
    assert len(consultar_populacao_ibge(ano=2025,sessao=c))==27
    r=c.get('/indicadores-externos/rankings',params={'edicao':2025,'area':'Educação'})
    assert r.status_code==200 and r.json()['dados'][0]['posicao']==1
    assert len(consultar_ranking_clp(edicao=2025,area='Educação',sessao=c))==27


def test_api_nao_exibe_saude_como_pilar_clp():
    c=TestClient(app)
    r=c.get('/indicadores-externos/rankings',params={'edicao':2025,'area':'Saúde'})
    assert r.status_code==422


def test_api_siconfi_continua_disponivel():
    r=TestClient(app).get('/dados-oficiais/status')
    assert r.status_code==200 and r.json()['registros_validados']==405


def test_interface_nao_contem_expressao_de_potencia_em_texto():
    import ast
    modulo = ast.parse((ROOT/'utils/indicadores_ui.py').read_text(encoding='utf-8'))
    assert not any(isinstance(no, ast.BinOp) and isinstance(no.op, ast.Pow) for no in ast.walk(modulo))


def _simular_streamlit_indicadores(monkeypatch, *, area: str):
    import importlib
    import sys
    from types import ModuleType

    falso = ModuleType('streamlit')
    escrito = []
    falso.cache_data = lambda **k: lambda f: f
    for nome in ('subheader', 'write', 'caption', 'divider', 'dataframe', 'plotly_chart', 'download_button', 'info', 'warning', 'error', 'markdown'):
        setattr(falso, nome, lambda *args, _nome=nome, **kwargs: escrito.append((_nome, args)))
    falso.selectbox = lambda *args, **kwargs: area
    falso.checkbox = lambda *args, **kwargs: False
    falso.expander = lambda *args, **kwargs: __import__('contextlib').nullcontext()
    monkeypatch.setitem(sys.modules, 'streamlit', falso)
    sys.modules.pop('utils.indicadores_ui', None)
    modulo = importlib.import_module('utils.indicadores_ui')
    monkeypatch.setattr(modulo, '_populacao_api', lambda ano: carregar_populacao().query('ano == @ano'))
    monkeypatch.setattr(modulo, '_ranking_api', lambda ano, a: ranking_por_edicao(carregar_rankings(), edicao=ano, area=a))
    return modulo, escrito


def test_interface_saude_exibe_texto_impessoal_sem_rankings(monkeypatch):
    modulo, escrito = _simular_streamlit_indicadores(monkeypatch, area='Saúde')
    base = validar_oficiais(pd.read_csv(ROOT/'data/siconfi/despesas_oficiais.csv'))
    modulo.exibir_indicadores_externos(base, ano=2025, ufs=['GO'], funcoes=['Saúde'])
    textos = '\n'.join(str(a) for _, args in escrito for a in args)
    assert 'Não foi identificada uma classificação de Saúde' in textos
    assert '2025' in textos
    assert 'posição' not in textos.lower().split('por que o ranking de saúde')[1]


def test_interface_educacao_exibe_tabela_posicao_nota_e_per_capita(monkeypatch):
    modulo, escrito = _simular_streamlit_indicadores(monkeypatch, area='Educação')
    base = validar_oficiais(pd.read_csv(ROOT/'data/siconfi/despesas_oficiais.csv'))
    modulo.exibir_indicadores_externos(base, ano=2025, ufs=['SP','GO'], funcoes=['Educação'])
    tabelas = [args[0] for nome,args in escrito if nome == 'dataframe']
    assert len(tabelas) == 2
    assert 'Despesa por habitante (R$ nominais)' in tabelas[0].columns
    assert 'Posição (entre 27)' in tabelas[1].columns
    assert 'Pontuação CLP (0–100)' in tabelas[1].columns
    assert len(tabelas[1]) == 27
