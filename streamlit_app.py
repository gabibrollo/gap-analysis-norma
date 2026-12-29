"""App público: gap analysis de um documento contra os requisitos de uma norma."""
import os
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date

import anthropic
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

import gap

# Limites de uso: o app é público e cada execução gasta créditos da chave do autor.
MAX_REQUISITOS = 12
MAX_CARACTERES = 15_000
MAX_CAMPO = 600
MAX_POR_SESSAO = 5
MAX_POR_DIA = 100  # somando todos os visitantes; zera se o app reiniciar

COLUNAS = ["id", "pilar", "titulo", "texto"]


def ler_chave():
    """st.secrets primeiro; localmente, cai para o .env."""
    try:
        return st.secrets["ANTHROPIC_API_KEY"]
    except (KeyError, FileNotFoundError):
        load_dotenv(gap.PASTA / ".env")
        return os.environ.get("ANTHROPIC_API_KEY", "")


@st.cache_resource
def contador():
    return {"dia": None, "usos": 0, "trava": threading.Lock()}


def reservar_execucao():
    """Conta a execução nos limites. Devolve o motivo da recusa, ou None."""
    if st.session_state.get("usos", 0) >= MAX_POR_SESSAO:
        return f"Limite de {MAX_POR_SESSAO} análises por sessão atingido."
    c = contador()
    with c["trava"]:
        if c["dia"] != date.today():
            c["dia"], c["usos"] = date.today(), 0
        if c["usos"] >= MAX_POR_DIA:
            return "Limite diário do app atingido. Tente de novo amanhã."
        c["usos"] += 1
    st.session_state["usos"] = st.session_state.get("usos", 0) + 1
    return None


def ler_requisitos(tabela):
    """Tabela editada -> lista de requisitos. Ignora linhas sem texto."""
    requisitos = []
    for linha in tabela.fillna("").astype(str).to_dict("records"):
        r = {c: linha[c].strip() for c in COLUNAS}
        if r["texto"]:
            n = len(requisitos) + 1
            requisitos.append({"id": r["id"] or f"R{n}", "pilar": r["pilar"] or "Geral",
                               "titulo": r["titulo"] or f"Requisito {n}",
                               "texto": r["texto"]})
    return requisitos


def validar(documentos, requisitos):
    if len(documentos.strip()) < 50:
        return "Cole o texto do documento (pelo menos 50 caracteres) ou carregue o exemplo."
    if len(documentos) > MAX_CARACTERES:
        return f"Documento com {len(documentos)} caracteres; o limite é {MAX_CARACTERES}."
    if not requisitos:
        return "Informe pelo menos um requisito com texto."
    if len(requisitos) > MAX_REQUISITOS:
        return f"São {len(requisitos)} requisitos; o limite é {MAX_REQUISITOS}."
    if any(len(v) > MAX_CAMPO for r in requisitos for v in r.values()):
        return f"Cada campo de requisito aceita até {MAX_CAMPO} caracteres."
    return None


def analisar(chave, documentos, requisitos):
    """Roda gap.avaliar para cada requisito, em paralelo, mostrando o progresso."""
    cliente = anthropic.Anthropic(api_key=chave)
    barra = st.progress(0.0, "Avaliando requisitos...")
    with ThreadPoolExecutor(max_workers=5) as fila:
        tarefas = {fila.submit(gap.avaliar, cliente, r, documentos): i
                   for i, r in enumerate(requisitos)}
        try:
            for n, tarefa in enumerate(as_completed(tarefas), 1):
                tarefa.result()
                barra.progress(n / len(tarefas), f"{n} de {len(tarefas)} requisitos")
        except Exception:
            fila.shutdown(cancel_futures=True)
            raise
        finally:
            barra.empty()
    return [t.result() for t in sorted(tarefas, key=tarefas.get)]


def carregar_exemplo():
    st.session_state["norma"] = gap.NORMA_NOME
    st.session_state["documentos"] = gap.DOCUMENTOS.strip()
    st.session_state["versao"] = st.session_state.get("versao", 0) + 1  # refaz a tabela
    st.session_state.pop("resultado", None)


# ---------- Página ----------

st.set_page_config(page_title="Gap analysis: empresa x norma", page_icon="📋", layout="wide")
st.title("Gap analysis: empresa x norma")
st.write("Cole um documento, informe os requisitos e veja, para cada um, se o texto "
         "**comprova** a aderência, com o trecho citado, a lacuna e uma recomendação.")

with st.expander("Como funciona"):
    st.markdown(f"""
**Método.** Cada requisito é comparado com o documento pelo Claude Haiku (`{gap.MODELO}`), sem
busca na web. O código confere se cada trecho citado existe literalmente no texto e recusa
"Atende" sem trecho real. Se a IA falhar duas vezes, a linha vira "Não endereçado" com o aviso
de revisão manual.

**Status.**
- **Atende:** os trechos cobrem tudo o que o requisito pede.
- **Atende parcialmente:** cobrem só uma parte.
- **Não atende:** o documento contradiz o requisito ou declara não cumpri-lo.
- **Não endereçado:** o documento não menciona o tema.

**Limites.** O código garante que o trecho existe, mas quem julga se ele basta é a IA, que pode
errar: valide com um especialista. São até {MAX_REQUISITOS} requisitos e {MAX_CARACTERES:,}
caracteres por análise, e {MAX_POR_SESSAO} análises por sessão.

**Dados.** O exemplo é fictício: os requisitos se inspiram nos temas da IFRS S1/S2, sem
reproduzir a norma, e a empresa não existe. O app não grava o que você envia, mas o texto é
processado pela API da Anthropic.
""".replace(f"{MAX_CARACTERES:,}", f"{MAX_CARACTERES:,}".replace(",", ".")))

st.info("Não cole dados pessoais nem informações confidenciais.", icon="🔒")
st.button("Carregar exemplo", on_click=carregar_exemplo,
          help="Preenche um relatório e requisitos fictícios.")

st.session_state.setdefault("norma", gap.NORMA_NOME)
norma = st.text_input("Nome da norma", key="norma", max_chars=120)
documentos = st.text_area("Documento da empresa", key="documentos", height=280,
                          max_chars=MAX_CARACTERES,
                          placeholder="Cole aqui o texto do relatório, política ou manual...")

st.markdown("**Requisitos da norma** (edite, apague ou acrescente linhas; já vêm 10 fictícios)")
tabela = st.data_editor(
    pd.DataFrame(gap.REQUISITOS, columns=COLUNAS), num_rows="dynamic", hide_index=True,
    width="stretch", key=f"requisitos_{st.session_state.get('versao', 0)}",
    column_config={
        "id": st.column_config.TextColumn("ID", width="small"),
        "pilar": st.column_config.TextColumn("Pilar"),
        "titulo": st.column_config.TextColumn("Título"),
        "texto": st.column_config.TextColumn("O que o requisito pede", width="large")})

if st.button("Analisar", type="primary"):
    st.session_state.pop("resultado", None)
    requisitos = ler_requisitos(tabela)
    chave = ler_chave()
    erro = validar(documentos, requisitos)
    if not erro and not chave:
        erro = "App sem chave configurada: defina ANTHROPIC_API_KEY nos secrets."
    erro = erro or reservar_execucao()
    if erro:
        st.error(erro)
    else:
        try:
            st.session_state["resultado"] = {
                "avaliacoes": analisar(chave, documentos, requisitos),
                "documentos": documentos, "norma": norma.strip() or "não informada"}
        except anthropic.AuthenticationError:
            st.error("A chave do app foi recusada pela API.")
        except anthropic.RateLimitError:
            st.error("Muitas análises ao mesmo tempo. Tente de novo em um minuto.")
        except anthropic.APIError:
            st.error("A API não respondeu como esperado. Tente de novo em instantes.")

if resultado := st.session_state.get("resultado"):
    avaliacoes = resultado["avaliacoes"]
    dados = (avaliacoes, resultado["documentos"], resultado["norma"])
    aba_visual, aba_tabela = st.tabs(["Matriz de gap", "Tabela"])
    with aba_visual:
        st.html(gap.gerar_corpo(*dados))
    with aba_tabela:
        st.dataframe(pd.DataFrame([{
            "ID": a["id"], "Pilar": a["pilar"], "Requisito": a["titulo"],
            "Status": a["status"], "Evidência": " | ".join(a["evidencias"]) or "nenhuma",
            "Lacuna": a["lacuna"], "Recomendação": a["recomendacao"], "Aviso": a["alerta"],
        } for a in avaliacoes]), hide_index=True, width="stretch")
    st.download_button("Baixar relatório (HTML)", gap.gerar_html(*dados),
                       "gap-analysis.html", "text/html")
