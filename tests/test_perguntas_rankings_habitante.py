"""Regression tests: fiscal position, IBGE per capita and published CLP rankings.

Do not load Qwen or fetch network data; every assertion uses local validated CSVs.
"""
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from api.main import app
from services import perguntas_fiscais as servico
from services.consulta_oficial import ler_oficiais
from utils.indicadores_externos import carregar_populacao, carregar_rankings

CLIENT = TestClient(app)


def perguntar(texto: str) -> dict:
    response = CLIENT.post('/ia/perguntar_dados', json={'pergunta': texto, 'usar_qwen': False})
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.parametrize('pergunta,tipo,metrica,uf,funcao', [
    ('Em qual posição Goiás ficou no ranking de Educação em 2025?', 'ranking', 'nominal', 'GO', 'Educação'),
    ('Qual a posição de Goiás no ranking de Educação por habitante em 2025?', 'ranking', 'por_habitante', 'GO', 'Educação'),
    ('Quanto Goiás gastou por habitante com Saúde em 2025?', 'consulta', 'por_habitante', 'GO', 'Saúde'),
    ('Quais os cinco estados com maiores gastos por habitante em Segurança Pública em 2024?', 'ranking', 'por_habitante', None, 'Segurança Pública'),
    ('Quanto foi o subtotal das três funções por habitante em Goiás em 2025?', 'consulta', 'por_habitante', 'GO', None),
    ('Qual a posição da Bahia no ranking CLP de Educação em 2025?', 'ranking_clp', 'nominal', 'BA', 'Educação'),
])
def test_interpreta_novas_consultas(pergunta, tipo, metrica, uf, funcao):
    interpretada = servico.interpretar(pergunta)
    assert interpretada.tipo == tipo
    assert interpretada.metrica == metrica
    assert interpretada.funcao == funcao
    assert interpretada.ufs == ((uf,) if uf else ())


def test_posicao_fiscal_nominal_bate_com_csv_sem_filtrar_antes_da_ordenacao():
    resp = perguntar('Qual a posição de Goiás no ranking de despesas com Educação em 2025?')
    linha = resp['dados'][0]
    assert len(resp['dados']) == 1 and linha['uf'] == 'GO'
    serie = sorted((r for r in ler_oficiais() if r['ano'] == 2025 and r['funcao'] == 'Educação'),
                   key=lambda r: (-r['valor_reais'], r['uf']))
    assert linha['posicao'] == next(i for i, r in enumerate(serie, 1) if r['uf'] == 'GO')
    assert 'entre as 27' in resp['resposta_calculada']
    assert linha['populacao'] is None


def test_per_capita_ibge_com_mesma_uf_ano_e_fontes():
    resp = perguntar('Qual o gasto por habitante em Educação de Goiás em 2025?')
    registro = resp['dados'][0]
    base = next(r for r in ler_oficiais() if r['uf'] == 'GO' and r['ano'] == 2025 and r['funcao'] == 'Educação')
    pop = carregar_populacao().query('uf == "GO" and ano == 2025').iloc[0]
    assert registro['populacao'] == int(pop['populacao'])
    assert Decimal(registro['valor_por_habitante']) == base['valor_reais'] / Decimal(int(pop['populacao']))
    assert registro['fonte_url'] in resp['fontes']
    assert registro['fonte_populacao_url'] in resp['fontes']
    assert 'IBGE' in resp['criterio']
    assert 'por habitante' in resp['resposta_calculada']


def test_rank_per_capita_ordenado_por_quociente_e_posicao_da_uf():
    resp = perguntar('Em qual posição Goiás está no ranking por habitante de Educação em 2025?')
    resposta_uf = resp['dados'][0]
    toda = perguntar('Qual UF mais gastou por habitante com Educação em 2025?')['dados']
    assert len(toda) == 27
    assert [r['posicao'] for r in toda] == list(range(1, 28))
    assert [Decimal(r['valor_por_habitante']) for r in toda] == sorted(
        (Decimal(r['valor_por_habitante']) for r in toda), reverse=True
    )
    assert resposta_uf['posicao'] == next(r['posicao'] for r in toda if r['uf'] == 'GO')
    assert resposta_uf['valor_por_habitante'] == next(r['valor_por_habitante'] for r in toda if r['uf'] == 'GO')


def test_top_cinco_por_habitante_sem_perder_posicoes():
    resp = perguntar('Quais os cinco estados com maiores despesas por habitante em Saúde em 2025?')
    assert len(resp['dados']) == 5
    assert [r['posicao'] for r in resp['dados']] == [1, 2, 3, 4, 5]
    assert 'Posições solicitadas' in resp['resposta_calculada']


def test_subtotal_tres_funcoes_nao_se_confunde_com_orcamento_integral():
    resp = perguntar('Quanto Goiás gastou por habitante nas três funções em 2025?')
    linha = resp['dados'][0]
    esperado = sum((r['valor_reais'] for r in ler_oficiais() if r['uf'] == 'GO' and r['ano'] == 2025), Decimal(0))
    assert Decimal(linha['valor_reais']) == esperado
    assert Decimal(linha['valor_por_habitante']) == esperado / Decimal(linha['populacao'])
    assert 'subtotal' in ' '.join(resp['observacoes']).lower()
    assert linha['funcao'] == 'Subtotal das três funções'


def test_ranking_subtotal_usa_cobertura_completa_de_27_ufs():
    resp = perguntar('Qual a posição de Goiás no ranking das três funções por habitante em 2025?')
    assert resp['tipo'] == 'ranking'
    assert len(resp['dados']) == 1
    assert resp['dados'][0]['posicao'] in range(1, 28)
    assert 'subtotal' in ' '.join(resp['observacoes']).lower()


def test_ranking_clp_nao_fabrica_despesa_ou_posicao():
    resp = perguntar('Qual a posição de Goiás no ranking CLP de Educação em 2025?')
    linha = resp['dados'][0]
    clp = carregar_rankings().query('uf == "GO" and edicao == 2025 and area == "Educação"').iloc[0]
    assert resp['tipo'] == 'ranking_clp'
    assert linha['valor_reais'] is None
    assert linha['posicao'] == int(clp['posicao']) == 10
    assert Decimal(linha['pontuacao_clp']) == Decimal(str(clp['pontuacao']))
    assert 'CLP' in resp['criterio'] and 'NÃO são calculadas' in resp['criterio']
    assert len(resp['fontes']) >= 1


def test_ranking_clp_saude_inexistente_retorna_422_sem_estimativa():
    r = CLIENT.post('/ia/perguntar_dados', json={
        'pergunta': 'Qual a posição da Bahia no ranking CLP de Saúde em 2025?', 'usar_qwen': False,
    })
    assert r.status_code == 422 and 'não há ranking CLP de Saúde' in r.text


def test_questao_sem_funcao_nao_usa_orcamento_inteiro():
    r = CLIENT.post('/ia/perguntar_dados', json={
        'pergunta': 'Qual o gasto total por habitante de Goiás em 2025?', 'usar_qwen': False,
    })
    assert r.status_code == 422


def test_populacao_ausente_nao_inventa_zero(monkeypatch):
    monkeypatch.setattr(servico, 'carregar_populacao', lambda: (_ for _ in ()).throw(ValueError('sem arquivo')))
    r = CLIENT.post('/ia/perguntar_dados', json={
        'pergunta': 'Quanto Goiás gastou por habitante com Saúde em 2025?', 'usar_qwen': False,
    })
    assert r.status_code == 503 and 'IBGE' in r.text


def test_ranking_per_capita_rejeita_despesa_ausente(monkeypatch):
    base = [r for r in ler_oficiais() if not (r['uf'] == 'GO' and r['ano'] == 2025 and r['funcao'] == 'Saúde')]
    monkeypatch.setattr(servico, 'ler_oficiais', lambda: base)
    r = CLIENT.post('/ia/perguntar_dados', json={
        'pergunta': 'Qual UF mais gastou por habitante com Saúde em 2025?', 'usar_qwen': False,
    })
    assert r.status_code == 422 and 'GO' in r.text


def test_comparacao_per_capita_duas_ufs():
    r = perguntar('Compare a despesa por habitante de Saúde entre Goiás e Bahia em 2025')
    assert r['tipo'] == 'comparacao'
    assert {r['uf'] for r in r['dados']} == {'GO', 'BA'}
    assert all(r['valor_por_habitante'] for r in r['dados'])


def test_sem_funcao_per_capita_utiliza_apenas_as_tres_com_aviso():
    resp = perguntar('Qual a despesa por habitante de Goiás em 2025?')
    assert resp['dados'][0]['funcao'] == 'Subtotal das três funções'
    assert any('não indicou uma função' in nota for nota in resp['observacoes'])
    assert any('não o orçamento integral' in nota for nota in resp['observacoes'])
