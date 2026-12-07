"""Contratos da FastAPI para bases IBGE e CLP validadas localmente."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from utils.indicadores_externos import carregar_populacao, carregar_rankings, ranking_por_edicao

router = APIRouter(prefix='/indicadores-externos', tags=['Indicadores externos — IBGE e CLP'])


class PopulacaoUF(BaseModel):
    uf: str
    estado: str
    ano: int
    populacao: int = Field(gt=0)
    tipo_serie: str
    fonte_primaria: Literal['IBGE']
    fonte_url: str


class PosicaoCLP(BaseModel):
    uf: str
    estado: str
    edicao: int
    area: str
    posicao: int = Field(ge=1, le=27)
    pontuacao: float = Field(ge=0, le=100)
    instituicao: str
    fonte_url: str
    pagina_tabela: int


class RespostaPopulacao(BaseModel):
    total: int
    dados: list[PopulacaoUF]
    aviso: str


class RespostaCLP(BaseModel):
    total: int
    dados: list[PosicaoCLP]
    aviso: str


@router.get('/populacao', response_model=RespostaPopulacao)
def populacao_por_ano(ano: int | None = Query(default=None, ge=2021, le=2025)):
    try:
        dados = carregar_populacao()
    except (ValueError, OSError) as erro:
        raise HTTPException(status_code=503, detail='A base IBGE não está validada.') from erro
    if ano is not None:
        dados = dados.loc[dados['ano'].eq(ano)]
    return {'total':len(dados),'dados':dados.to_dict('records'),
            'aviso':'População IBGE: 2022 corresponde ao Censo; demais anos usam estimativas ou projeções indicadas na base. Valores per capita permanecem nominais.'}


@router.get('/rankings', response_model=RespostaCLP)
def ranking_clp_por_ano(edicao: int = Query(ge=2021, le=2025),
                         area: Literal['Educação','Segurança Pública'] = Query()):
    try:
        dados = ranking_por_edicao(carregar_rankings(), edicao=edicao, area=area)
    except (ValueError, OSError) as erro:
        raise HTTPException(status_code=503, detail='A base CLP não está validada.') from erro
    return {'total':len(dados),'dados':dados.to_dict('records'),
            'aviso':'Posição e nota publicadas pelo CLP na edição escolhida. Não representam ranking calculado com despesas nem comprovam causalidade.'}
