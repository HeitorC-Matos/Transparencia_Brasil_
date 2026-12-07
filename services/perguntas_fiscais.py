"""Consultas controladas Siconfi/IBGE/CLP; cálculos verificáveis no Python.

Não executa SQL, não acessa a rede nem delega cálculos ao modelo de linguagem.
Ranking fiscal (nominal ou per capita) é distinto do ranking CLP publicado.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from decimal import Decimal

from services.consulta_oficial import ler_oficiais
from services.siconfi import FUNCOES_CODIGO, UF_IBGE
from utils.indicadores_externos import carregar_populacao, carregar_rankings, ranking_por_edicao

ANOS = tuple(range(2021, 2026))
FUNCOES = tuple(FUNCOES_CODIGO)
CRITERIO = (
    "Siconfi / RREO, Anexo 02, 6º bimestre: despesas liquidadas acumuladas, "
    "excluídas as intraorçamentárias, referentes aos governos estaduais e ao DF. "
    "Valores nominais declarados, sem auditoria independente."
)


class PerguntaNaoSuportada(ValueError):
    """Pergunta ambígua ou indicador não disponível nesta base."""


class DadosIncompletos(ValueError):
    """Faltam registros necessários para uma conclusão comparável."""


class DadosNaoDisponiveis(RuntimeError):
    """Arquivo oficial ausente ou sem registros."""


def normalizar(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(letra for letra in texto if not unicodedata.combining(letra))
    return re.sub(r"\s+", " ", texto.casefold()).strip()


def contem(texto: str, termo: str) -> bool:
    return bool(re.search(r"(?<!\w)" + re.escape(termo) + r"(?!\w)", texto))


_ALIASES = {
    "df": ("distrito federal", "brasilia"),
    "sp": ("sao paulo",),
    "rj": ("rio de janeiro",),
}


def encontrar_ufs(pergunta: str) -> list[str]:
    """Nomes completos aceitam caixa livre; siglas exigem maiúsculas ou contexto.

    Isso impede que conjunções e preposições como 'se', 'am', 'pa', 'ma'
    sejam indevidamente interpretadas como unidades da Federação.
    """
    sem_acentos = normalizar(pergunta)
    trechos: list[tuple[int, int, str]] = []
    nomes = []
    for uf, (_, nome) in UF_IBGE.items():
        for n in (normalizar(nome), *_ALIASES.get(uf.lower(), ())):
            nomes.append((n, uf))
    # Processa primeiro os nomes maiores: "Mato Grosso do Sul" não pode virar MT.
    for nome, uf in sorted(set(nomes), key=lambda x: -len(x[0])):
        for match in re.finditer(r"(?<!\w)" + re.escape(nome) + r"(?!\w)", sem_acentos):
            if any(not (match.end() <= a or match.start() >= b) for a, b, _ in trechos):
                continue
            trechos.append((match.start(), match.end(), uf))
    # Abreviações explícitas, por ex. "SP" ou "DF".
    for match in re.finditer(r"(?<![A-Za-zÀ-ÿ])[A-Z]{2}(?![A-Za-zÀ-ÿ])", pergunta):
        uf = match.group()
        if uf in UF_IBGE:
            trechos.append((match.start(), match.end(), uf))
    # Abreviações em minúsculas após contexto inequívoco ("em sp", "entre sp e go").
    for match in re.finditer(r"\b(?:em|no|na|de|do|da|entre|versus|vs)\s+([a-z]{2})\b", sem_acentos):
        uf = match.group(1).upper()
        if uf in UF_IBGE and uf not in {"SE", "AM", "PA", "MA", "TO", "RO", "AL"}:
            trechos.append((match.start(1), match.end(1), uf))
    return list(dict.fromkeys(uf for _, _, uf in sorted(trechos)))


def encontrar_funcoes(texto: str) -> list[str]:
    aliases = {
        "Educação": ("educacao", "educacional", "ensino"),
        "Saúde": ("saude",),
        "Segurança Pública": ("seguranca publica", "seguranca"),
    }
    resultado = []
    for funcao, termos in aliases.items():
        if any(contem(texto, termo) for termo in termos):
            resultado.append(funcao)
    return resultado


@dataclass(frozen=True)
class ConsultaInterpretada:
    tipo: str
    ano: int
    funcao: str | None
    ufs: tuple[str, ...]
    ano_fim: int | None = None
    direcao: str = "maiores"
    ano_padrao: bool = False
    termo_investiu: bool = False
    metrica: str = "nominal"
    limite_ranking: int | None = None
    escopo_tres_inferido: bool = False


def _limite_ranking(texto: str) -> int | None:
    """Limita apenas perguntas como 'cinco maiores', nunca a posição de uma UF."""
    padrao = r"\b(?:top\s*|primeir[oa]s?\s*|(?:os|as)\s+)?(\d{1,2}|cinco|dez|tres)\s+(?:ufs|estados|maiores|menores)\b"
    match = re.search(padrao, texto)
    if not match:
        return None
    texto_numero = match.group(1)
    quantidade = {"cinco": 5, "dez": 10, "tres": 3}.get(texto_numero)
    if quantidade is None:
        quantidade = int(texto_numero)
    if not 1 <= quantidade <= 27:
        raise PerguntaNaoSuportada("Solicite de 1 a 27 UFs para o ranking.")
    return quantidade


def interpretar(pergunta: str, ano_referencia: int = 2025) -> ConsultaInterpretada:
    if not pergunta or not pergunta.strip():
        raise PerguntaNaoSuportada("Escreva uma pergunta sobre despesas oficiais.")
    if ano_referencia not in ANOS:
        raise PerguntaNaoSuportada("Selecione um exercício entre 2021 e 2025.")
    texto = normalizar(pergunta)
    per_capita = any(contem(texto, termo) for termo in (
        "per capita", "por habitante", "por pessoa", "por morador", "por cidadao",
    ))
    if any(contem(texto, termo) for termo in (
        "corrigido pela inflacao", "valores reais", "descontada a inflacao",
        "investimento de capital", "despesa de capital", "pib", "orcamento inteiro",
        "orcamento total", "total do orcamento", "orcamento geral",
        "despesa total do governo", "total de despesas do governo",
    )):
        raise PerguntaNaoSuportada(
            "A base não permite avaliar o orçamento integral, PIB, investimentos de capital "
            "nem valores corrigidos pela inflação. Consulte despesas liquidadas das funções disponíveis."
        )
    anos = list(dict.fromkeys(int(x) for x in re.findall(r"(?<!\d)20\d{2}(?!\d)", texto)))
    if any(ano not in ANOS for ano in anos):
        raise PerguntaNaoSuportada("A série oficial disponível cobre somente 2021 a 2025.")
    if len(anos) > 2:
        raise PerguntaNaoSuportada("Informe no máximo dois exercícios para delimitar uma série histórica.")
    ufs = encontrar_ufs(pergunta)
    funcoes = encontrar_funcoes(texto)
    ranking_clp = contem(texto, "clp") or "competitividade" in texto
    if ranking_clp and per_capita:
        raise PerguntaNaoSuportada("A classificação CLP não é baseada em despesa por habitante. Escolha uma das duas medidas.")
    participacao = any(p in texto for p in ("participacao", "percentual", "porcentagem", "proporcao", "composicao"))
    comparacao = any(p in texto for p in ("compar", "diferenca", "versus", " vs ", "quem gastou mais entre", "quem gastou menos entre", "quanto a mais", "quanto a menos"))
    evolucao = any(p in texto for p in ("evolu", "serie historica", "historico", "ano a ano", "ao longo", "variacao", "trajetoria", "cresceu", "crescimento")) or (
        len(anos) == 2 and bool(re.search(r"\b(?:entre|de)\s+20\d{2}\s+(?:e|a|ate)\s+20\d{2}", texto))
    )
    ranking = ranking_clp or any(p in texto for p in (
        "ranking", "rank ", "rank de", "posicao", "colocacao", "colocado", "classificacao",
        "maior", "menor", "mais gast", "menos gast", "mais invest", "menos invest",
        "lider", "classific", "quais estados", "quais ufs", "qual estado", "qual uf",
    ))
    tres_funcoes = ("tres funcoes" in texto or "tres areas" in texto or
                    "subtotal das" in texto or "todas as tres" in texto or
                    set(funcoes) == set(FUNCOES))
    if "populacao" in texto and not per_capita:
        raise PerguntaNaoSuportada("Para usar a população IBGE, peça a despesa 'por habitante' de uma função e exercício.")
    if ranking_clp and any(contem(texto, x) for x in ("saude",)):
        raise PerguntaNaoSuportada(
            "O CLP disponível no projeto tem ranking de Educação e Segurança Pública; "
            "não há ranking CLP de Saúde nesta base. É possível consultar despesas com Saúde."
        )
    escopo_tres_inferido = (per_capita and not funcoes and not ranking_clp and
                            "total" not in texto and "orcamento" not in texto)
    if not participacao and len(funcoes) != 1:
        if not (not ranking_clp and (per_capita or ranking) and
                (tres_funcoes or escopo_tres_inferido) and
                (len(funcoes) == 3 or not funcoes)):
            raise PerguntaNaoSuportada(
                "Identifique Educação, Saúde ou Segurança Pública. Para consultar o subtotal "
                "das três funções, informe explicitamente 'as três funções'."
            )
    if participacao and len(funcoes) > 1 and len(funcoes) != 3:
        raise PerguntaNaoSuportada("Na participação percentual, selecione uma função ou as três funções.")
    if participacao and any(p in texto for p in ("orcamento", "total do estado", "gastos totais", "despesas totais")):
        raise PerguntaNaoSuportada(
            "Não há despesa total orçamentária nesta base; o percentual disponível "
            "usa somente a soma de Educação, Saúde e Segurança Pública."
        )
    if len(ufs) > 2 and not ranking:
        raise PerguntaNaoSuportada("Escolha uma ou duas UFs; rankings consultam todas as 27.")
    if ranking_clp:
        tipo = "ranking_clp"
    elif comparacao or (len(ufs) == 2 and not ranking and not participacao):
        tipo = "comparacao"
    elif participacao:
        tipo = "participacao"
    elif evolucao:
        tipo = "evolucao"
    elif ranking:
        tipo = "ranking"
    elif len(ufs) == 1:
        tipo = "consulta"
    else:
        raise PerguntaNaoSuportada(
            "Informe uma UF, uma função e o exercício, ou solicite um ranking. "
            "Exemplo: 'Qual a posição de Goiás no ranking de Educação por habitante em 2025?'"
        )
    if tipo == "comparacao" and len(ufs) != 2:
        raise PerguntaNaoSuportada("Para comparar despesas, informe exatamente duas UFs.")
    if tipo in ("consulta", "evolucao", "participacao") and len(ufs) != 1:
        raise PerguntaNaoSuportada("Informe uma única UF para essa consulta.")
    if tipo in ("ranking", "ranking_clp") and len(ufs) > 1:
        raise PerguntaNaoSuportada("Para saber uma posição, informe apenas uma UF; para o ranking geral, não informe uma UF.")
    if per_capita and tipo not in ("ranking", "consulta", "comparacao"):
        raise PerguntaNaoSuportada("Por habitante: consulte uma UF, compare duas UFs ou peça um ranking de um exercício.")
    if tipo == "ranking_clp" and len(funcoes) != 1:
        raise PerguntaNaoSuportada("Informe Educação ou Segurança Pública para o ranking publicado pelo CLP.")
    if tipo != "evolucao" and len(anos) == 2:
        raise PerguntaNaoSuportada("Dois anos distintos exigem uma consulta de evolução histórica.")
    if tipo == "evolucao":
        if len(anos) == 2:
            inicio, fim = sorted(anos)
        elif len(anos) == 1:
            inicio, fim = 2021, anos[0]
        else:
            inicio, fim = 2021, 2025
        if inicio >= fim:
            raise PerguntaNaoSuportada("A evolução precisa de pelo menos dois exercícios distintos.")
        return ConsultaInterpretada(
            tipo, inicio, funcoes[0], tuple(ufs), fim,
            ano_padrao=not anos, termo_investiu="invest" in texto,
        )
    return ConsultaInterpretada(
        tipo=tipo, ano=anos[0] if anos else ano_referencia,
        funcao=funcoes[0] if len(funcoes) == 1 else None,
        ufs=tuple(ufs),
        direcao="menores" if any(p in texto for p in ("menos gast", "menor", "menos invest", "ultim")) else "maiores",
        ano_padrao=not anos, termo_investiu="invest" in texto,
        metrica="por_habitante" if per_capita else "nominal",
        limite_ranking=_limite_ranking(texto) if ranking and not ufs else None,
        escopo_tres_inferido=escopo_tres_inferido,
    )


def moeda(valor: Decimal) -> str:
    return "R$ " + f"{valor:,.2f}".replace(",", "§").replace(".", ",").replace("§", ".")


def percentual(valor: Decimal) -> str:
    return f"{valor:.2f}".replace(".", ",") + "%"


def registro_saida(item: dict, *, extra: dict | None = None) -> dict:
    resultado = {
        "uf": item["uf"], "estado": UF_IBGE[item["uf"]][1],
        "ano": item["ano"], "funcao": item["funcao"],
        "valor_reais": item["valor_reais"], "fonte_url": item["fonte_url"],
    }
    if extra:
        resultado.update(extra)
    return resultado


def executar_consulta(consulta: ConsultaInterpretada, *, registros: list[dict] | None = None) -> dict:
    # Posições CLP são publicadas pelo CLP e não podem ser confundidas com
    # um ranking calculado sobre os valores de despesas do Siconfi.
    tipo, ano, funcao = consulta.tipo, consulta.ano, consulta.funcao
    if tipo == "ranking_clp":
        try:
            quadro = ranking_por_edicao(carregar_rankings(), edicao=ano, area=funcao)
        except (ValueError, OSError, KeyError) as erro:
            raise DadosNaoDisponiveis("A classificação CLP não está disponível ou não foi validada.") from erro
        rows = quadro.to_dict("records")
        if consulta.ufs:
            rows = [r for r in rows if r["uf"] == consulta.ufs[0]]
            if not rows:
                raise DadosIncompletos("A UF consultada não foi encontrada no ranking CLP.")
        elif consulta.limite_ranking:
            rows = rows[:consulta.limite_ranking]
        dados = [{"uf": r["uf"], "estado": r["estado"], "ano": ano,
                  "funcao": funcao, "valor_reais": None, "fonte_url": r["fonte_url"],
                  "posicao": int(r["posicao"]), "pontuacao_clp": Decimal(str(r["pontuacao"])),
                  "edicao_clp": ano} for r in rows]
        if consulta.ufs:
            r = rows[0]
            resumo = (f"No ranking de competitividade publicado pelo CLP, pilar {funcao}, "
                      f"edição {ano}, {r['estado']} ({r['uf']}) está na {r['posicao']}ª "
                      f"posição entre 27 UFs, com {str(r['pontuacao']).replace('.', ',')} pontos (0–100).")
        else:
            resumo = (f"Ranking publicado pelo CLP, pilar {funcao}, edição {ano}: " + "; ".join(
                f"{r['posicao']}º {r['estado']} ({r['uf']})" for r in rows) + ".")
        urls = list(dict.fromkeys(r["fonte_url"] for r in quadro.to_dict("records")))
        return {
            "tipo": "ranking_clp", "pergunta_interpretada": f"ranking_clp | {funcao} | {ano}",
            "resposta_calculada": resumo, "dados": dados, "fontes": urls,
            "criterio": ("Ranking de Competitividade dos Estados publicado pelo Centro de Liderança Pública "
                         f"(CLP), pilar {funcao}, edição {ano}. A posição e a pontuação foram "
                         "extraídas da tabela CLP; NÃO são calculadas com despesas do Siconfi."),
            "observacoes": ["A posição CLP não mede diretamente o volume de despesas nem a despesa por habitante."]
        }

    base = ler_oficiais() if registros is None else registros
    if not base:
        raise DadosNaoDisponiveis("A base de despesas oficiais não está disponível.")
    indice = {(r["uf"], r["ano"], r["funcao"]): r for r in base}

    def obter(uf: str, ano_ref: int, area: str) -> dict:
        item = indice.get((uf, ano_ref, area))
        if item is None:
            raise DadosIncompletos(
                f"Falta dado oficial para {uf}, {ano_ref}, {area}. "
                "Não é possível concluir esta consulta sem cobertura completa."
            )
        return item

    def obter_despesa(uf: str, ano_ref: int) -> tuple[dict, list[dict]]:
        linhas = [obter(uf, ano_ref, area) for area in (FUNCOES if funcao is None else (funcao,))]
        if len(linhas) == 1:
            return linhas[0], linhas
        subtotal = sum((r["valor_reais"] for r in linhas), Decimal("0"))
        return {"uf": uf, "ano": ano_ref, "funcao": "Subtotal das três funções",
                "valor_reais": subtotal, "fonte_url": linhas[0]["fonte_url"]}, linhas

    def fontes(linhas: list[dict]) -> list[str]:
        return list(dict.fromkeys(r["fonte_url"] for r in linhas if r.get("fonte_url")))

    populacao = {}
    if consulta.metrica == "por_habitante":
        try:
            quadro_pop = carregar_populacao()
            populacao = {(r["uf"], int(r["ano"])): r
                         for r in quadro_pop.to_dict("records")}
        except (ValueError, OSError, KeyError) as erro:
            raise DadosNaoDisponiveis("A base populacional IBGE não está disponível ou não foi validada.") from erro

    def enriquecer(r: dict) -> dict:
        registro = registro_saida(r)
        if consulta.metrica == "por_habitante":
            item_pop = populacao.get((r["uf"], r["ano"]))
            if not item_pop or int(item_pop["populacao"]) <= 0:
                raise DadosIncompletos(f"Falta população IBGE válida para {r['uf']} em {r['ano']}.")
            pessoas = int(item_pop["populacao"])
            registro.update({"populacao": pessoas,
                             "valor_por_habitante": r["valor_reais"] / Decimal(pessoas),
                             "fonte_populacao_url": item_pop["fonte_url"],
                             "tipo_serie_populacao": item_pop["tipo_serie"]})
        return registro

    def valor(r: dict) -> Decimal:
        return r["valor_por_habitante"] if consulta.metrica == "por_habitante" else r["valor_reais"]

    def quantia(r: dict) -> str:
        return moeda(valor(r)) + (" por habitante" if consulta.metrica == "por_habitante" else "")

    def todas_fontes(linhas: list[dict], dados: list[dict]) -> list[str]:
        urls = fontes(linhas)
        for r in dados:
            url = r.get("fonte_populacao_url")
            if url and url not in urls:
                urls.append(url)
        return urls

    criterio = CRITERIO
    if consulta.metrica == "por_habitante":
        criterio += (" Despesa por habitante = despesa liquidada / população IBGE "
                     "da mesma UF e exercício (Censo 2022; estimativas ou projeções nos demais).")
    linhas_usadas: list[dict] = []
    saida: list[dict]
    if tipo == "ranking":
        linhas = []
        for uf in sorted(UF_IBGE):
            r, origem = obter_despesa(uf, ano)
            linhas.append(enriquecer(r))
            linhas_usadas.extend(origem)
        invertido = consulta.direcao == "maiores"
        ordenados = sorted(linhas, key=lambda r: (-valor(r) if invertido else valor(r), r["uf"]))
        # Posição absoluta no conjunto de 27 UFs, não no recorte exibido.
        for i, r in enumerate(ordenados, 1):
            r["posicao"] = i
        if consulta.ufs:
            saida = [r for r in ordenados if r["uf"] == consulta.ufs[0]]
            if not saida:
                raise DadosIncompletos("UF não encontrada no ranking.")
            r = saida[0]
            resumo = (f"Em {ano}, {r['estado']} ({r['uf']}) ficou em {r['posicao']}º lugar "
                      f"entre as 27 UFs no ranking de {('maiores' if invertido else 'menores')} "
                      f"despesas liquidadas de {funcao or 'Educação, Saúde e Segurança Pública'} "
                      f"{'por habitante' if consulta.metrica == 'por_habitante' else 'em valores nominais'}, "
                      f"com {quantia(r)}.")
        else:
            saida = ordenados[:consulta.limite_ranking] if consulta.limite_ranking else ordenados
            primeiro = ordenados[0]
            empatados = [r for r in ordenados if valor(r) == valor(primeiro)]
            candidatos = ", ".join(f"{r['estado']} ({r['uf']})" for r in empatados)
            qualificacao = "maior" if invertido else "menor"
            resumo = (f"Em {ano}, a {qualificacao} despesa liquidada "
                      f"{'por habitante' if consulta.metrica == 'por_habitante' else 'nominal'} "
                      f"na função {funcao or 'conjunto de Educação, Saúde e Segurança Pública'} foi "
                      f"registrada por {candidatos}, no valor de {quantia(primeiro)}. "
                      "O ranking considera as 27 UFs e valores nominais, "
                      + ("calculados por habitante com a população IBGE." if consulta.metrica == "por_habitante"
                         else "não valores por habitante."))
            if consulta.limite_ranking:
                resumo += " Posições solicitadas: " + "; ".join(
                    f"{r['posicao']}º {r['estado']} ({r['uf']}): {quantia(r)}" for r in saida) + "."
    elif tipo == "consulta":
        uf = consulta.ufs[0]
        r, linhas_usadas = obter_despesa(uf, ano)
        registro = enriquecer(r)
        saida = [registro]
        resumo = (f"Em {ano}, {UF_IBGE[uf][1]} ({uf}) registrou "
                  f"{quantia(registro)} em despesas liquidadas "
                  f"na função {funcao or 'subtotal das três funções'}." )
    elif tipo == "comparacao":
        primeira, segunda = consulta.ufs
        a, origem_a = obter_despesa(primeira, ano)
        b, origem_b = obter_despesa(segunda, ano)
        linhas_usadas = origem_a + origem_b
        a, b = enriquecer(a), enriquecer(b)
        maior, menor = sorted((a, b), key=lambda r: (-valor(r), r["uf"]))
        diferenca = valor(maior) - valor(menor)
        variacao = (diferenca / valor(menor) * 100) if valor(menor) else None
        saida = [a, b]
        resumo = (
            f"Em {ano}, na função {funcao or 'subtotal das três funções'}, {a['estado']} ({a['uf']}) registrou "
            f"{quantia(a)}, e {b['estado']} ({b['uf']}), {quantia(b)}. "
            f"A diferença absoluta foi de {moeda(diferenca)}"
            + (" por habitante; " if consulta.metrica == "por_habitante" else "; ")
            + f"{maior['estado']} apresentou o maior valor. "
            + (f"A diferença equivale a {percentual(variacao)} do valor da UF de menor despesa."
               if variacao is not None else "A diferença percentual não é calculável porque a base é zero.")
        )
    elif tipo == "evolucao":
        assert funcao is not None and consulta.ano_fim is not None
        uf = consulta.ufs[0]
        linhas_usadas = [obter(uf, exercicio, funcao) for exercicio in range(ano, consulta.ano_fim + 1)]
        saida = []
        for pos, r in enumerate(linhas_usadas):
            ant = linhas_usadas[pos-1]["valor_reais"] if pos else None
            variacao = ((r["valor_reais"] / ant - 1) * 100) if ant is not None and ant != 0 else None
            saida.append(registro_saida(r, extra={"variacao_nominal_percentual": variacao}))
        inicio, fim = linhas_usadas[0], linhas_usadas[-1]
        diferenca = fim["valor_reais"] - inicio["valor_reais"]
        pct = ((fim["valor_reais"] / inicio["valor_reais"] - 1) * 100) if inicio["valor_reais"] else None
        resumo = (
            f"Em {UF_IBGE[uf][1]} ({uf}), a despesa liquidada na função {funcao} passou "
            f"de {moeda(inicio['valor_reais'])} em {inicio['ano']} para "
            f"{moeda(fim['valor_reais'])} em {fim['ano']}; "
            f"variação nominal de {moeda(diferenca)} "
            + (f"({percentual(pct)})." if pct is not None else
               "(percentual não calculável porque o valor inicial é zero).")
        )
    elif tipo == "participacao":
        uf = consulta.ufs[0]
        linhas_usadas = [obter(uf, ano, funcao_item) for funcao_item in FUNCOES]
        total = sum((r["valor_reais"] for r in linhas_usadas), Decimal("0"))
        if total == 0:
            raise DadosIncompletos("A soma das três funções é zero; não é possível calcular a composição percentual.")
        selecionadas = [r for r in linhas_usadas if consulta.funcao is None or r["funcao"] == consulta.funcao]
        saida = [registro_saida(r, extra={"participacao_percentual": r["valor_reais"] / total * 100})
                 for r in selecionadas]
        partes = "; ".join(f"{r['funcao']}: {percentual(r['valor_reais'] / total * 100)}" for r in selecionadas)
        resumo = (
            f"Em {ano}, em {UF_IBGE[uf][1]} ({uf}), a participação no subtotal das três funções "
            f"analisadas foi: {partes}. Subtotal: {moeda(total)}. "
            "Os percentuais NÃO representam participação na despesa total do orçamento."
        )
    else:
        raise PerguntaNaoSuportada("Tipo de consulta não implementado.")
    observacoes = []
    if consulta.ano_padrao and tipo != "evolucao":
        observacoes.append(f"O exercício {ano} foi utilizado por padrão porque a pergunta não indicou um ano.")
    if consulta.termo_investiu:
        observacoes.append(
            "A expressão 'investiu' foi interpretada como despesa liquidada na função; "
            "não equivale necessariamente a investimento (despesa de capital)."
        )
    if consulta.metrica == "por_habitante":
        observacoes.append("Per capita nominal, sem correção pela inflação; população IBGE do mesmo exercício. Não é despesa por aluno ou usuário do serviço.")
    else:
        observacoes.append("Os valores não estão corrigidos pela inflação nem divididos pela população.")
    if funcao is None:
        observacoes.append("O subtotal reúne somente Educação, Saúde e Segurança Pública, não o orçamento integral da UF.")
    if consulta.escopo_tres_inferido:
        observacoes.append("Como a pergunta não indicou uma função, foi utilizado o subtotal das três funções disponíveis.")
    return {
        "tipo": tipo,
        "pergunta_interpretada": f"{tipo} | {funcao or 'três funções'} | {ano}" + (
            f"–{consulta.ano_fim}" if consulta.ano_fim else ""
        ),
        "resposta_calculada": resumo,
        "dados": saida,
        "fontes": todas_fontes(linhas_usadas, saida),
        "criterio": criterio,
        "observacoes": observacoes,
    }
