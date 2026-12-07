"""ODS 16: explicação acessível de como o projeto apoia a transparência.

Página informativa independente de FastAPI, GPU ou modelo de linguagem.
A categoria ODS 16 do Assistente IA permanece disponível para perguntas.
"""

import streamlit as st


FONTE_ONU = "https://brasil.un.org/pt-br/sdgs/16"


def exibir_ods16():
    st.title("🌍 ODS 16 e transparência pública")
    st.write(
        "Informação pública só faz diferença quando as pessoas conseguem encontrá-la "
        "e entender o que ela mostra. É essa a ligação entre o ODS 16 e o Transparência Brasil."
    )

    st.subheader("O que é o ODS 16?")
    st.write(
        "O ODS 16 faz parte dos Objetivos de Desenvolvimento Sustentável da ONU. "
        "Ele trata de paz, justiça e instituições que funcionem com responsabilidade "
        "e sejam abertas à sociedade. Nosso projeto se aproxima especialmente de duas metas:"
    )

    esquerda, direita = st.columns(2, gap="large")
    with esquerda:
        st.markdown("#### Meta 16.6 — Instituições transparentes")
        st.write(
            "Defende instituições eficazes, responsáveis e transparentes. "
            "Para acompanhar a atuação do poder público, as pessoas precisam conseguir "
            "consultar e conferir as informações divulgadas."
        )
    with direita:
        st.markdown("#### Meta 16.10 — Acesso à informação")
        st.write(
            "Trata do acesso público à informação. Não basta que um dado esteja disponível: "
            "ele precisa ser encontrado e apresentado de uma forma que ajude na compreensão."
        )

    st.subheader("O que o Transparência Brasil faz nessa história?")
    st.write(
        "O painel reúne despesas liquidadas declaradas ao Siconfi pelas 27 unidades da Federação, "
        "de 2021 a 2025, nas áreas de Educação, Saúde e Segurança Pública. "
        "É possível comparar estados, observar mudanças ao longo do tempo e conferir "
        "a fonte de cada registro. Isso facilita o acompanhamento do dinheiro público."
    )

    st.subheader("Como essa informação pode virar uma ação?")
    st.write(
        "O painel não diz se um governo gastou bem ou mal. Ele ajuda você a encontrar "
        "um dado que merece atenção e decidir o que vale a pena investigar."
    )
    perfil = st.radio(
        "Veja um exemplo de uso:",
        ["Sou cidadão", "Sou jornalista"],
        horizontal=True,
        key="perfil_ods16",
    )
    if perfil == "Sou cidadão":
        st.write(
            "Você percebe uma mudança nas despesas de Saúde do seu estado. "
            "Depois de consultar o registro original, pode perguntar ao órgão público "
            "o que explica essa variação e solicitar informações mais detalhadas."
        )
    else:
        st.write(
            "Você encontra uma diferença nas despesas de Educação entre estados. "
            "Pode conferir os demonstrativos originais e usar os dados para preparar "
            "uma pauta, ouvindo os órgãos envolvidos antes de tirar conclusões."
        )

    st.markdown(
        "**Na prática:** escolha o ano e a área em **Gastos públicos**, compare os resultados, "
        "abra a fonte no **Siconfi** e formule uma pergunta específica. "
        "É esse caminho — do dado à pergunta — que fortalece o controle social."
    )
    st.page_link("pages/4_Estatisticas.py", label="Explorar os gastos públicos", icon="📊")

    with st.expander("Como acompanhamos os objetivos do projeto?"):
        st.write(
            "Definimos algumas metas para verificar o alcance dos dados e se o painel "
            "realmente ajuda a encontrar informações. Os resultados técnicos já podem "
            "ser conferidos; os testes com usuários ainda serão realizados."
        )
        st.table([
            {"Indicador": "Cobertura dos dados", "Meta": "27 UFs, 2021–2025, três funções", "Situação": "405 registros conferidos"},
            {"Indicador": "Rastreabilidade", "Meta": "100% com URL, data e hash", "Situação": "405 de 405 registros"},
            {"Indicador": "Testes automatizados", "Meta": "Todos aprovados", "Situação": "291 de 291 na versão de referência"},
            {"Indicador": "Acesso à informação", "Meta": "4 de 5 pessoas localizarem dado e fonte", "Situação": "Ainda não avaliado"},
            {"Indicador": "Apoio ao controle social", "Meta": "4 de 5 pessoas formularem uma pergunta", "Situação": "Ainda não avaliado"},
        ])
        st.caption(
            "As duas últimas metas serão verificadas por tarefas práticas com usuários. "
            "Essas medidas não avaliam o cumprimento oficial do ODS 16."
        )

    st.subheader("E onde entra a inteligência artificial?")
    st.write(
        "O Python consulta a base e calcula os valores. O Qwen, nosso assistente local, "
        "ajuda a explicar esses resultados e também pode responder a perguntas sobre "
        "o ODS 16. Ele não inventa os números do painel nem substitui a consulta às fontes."
    )
    st.page_link("pages/7_Assistente_IA.py", label="Fazer uma pergunta ao Assistente IA", icon="🧠")

    with st.expander("O que não podemos concluir apenas com esses dados?"):
        st.write(
            "Despesas maiores não significam, por si só, serviços melhores, mais eficiência "
            "ou irregularidades. Os valores são nominais, abrangem somente três funções "
            "e não representam todo o orçamento de cada estado. O painel também não mede "
            "se as metas do ODS 16 foram cumpridas."
        )

    st.caption(
        "Fonte: ONU Brasil — ODS 16, metas 16.6 e 16.10. "
        "Os dados fiscais apresentados no projeto têm origem no Siconfi."
    )
    st.markdown(f"[Conheça o ODS 16 no site da ONU Brasil]({FONTE_ONU})")


exibir_ods16()
