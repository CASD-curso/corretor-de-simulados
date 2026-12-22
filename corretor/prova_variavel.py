"""
Prova personalizada: número de questões e matérias escolhidos na hora (item
6/11/14 do plano).

Na célula 3 do notebook, o operador escolhe PERSONALIZAR em
simulado_selecionado. abrir_painel() mostra os dois campos extras e um botão;
ao registrar, os campos são conferidos e gravados em prova_variavel.json, que
o config.py lê. Os simulados padrão (CASDINHO, SEMI) não passam por aqui.

Este módulo não importa corretor.config: é o config que importa daqui.
"""
import json
import re

PERSONALIZAR = "PERSONALIZAR"
# A maior folha impressa (SEMI). A do CASDINHO tem a mesma grade, só que mais
# curta, por isso uma prova personalizada pode usar qualquer uma das duas.
MAXIMO_QUESTOES = 60

NOME_ARQUIVO = "prova_variavel.json"
EXEMPLO_MATERIAS = "Portugues: 1-15; Matematica: 16-25, 28, 30; Historia: 26, 27, 29"

# Colunas que a aba "Estatísticas por Aluno" já usa; uma matéria com um
# destes nomes sobrescreveria a coluna.
NOMES_RESERVADOS = {"inscricao", "acertos_totais", "nota final"}


def questoes_da_materia(definicao):
    """
    Lista de questões de uma matéria, nas duas formas aceitas no config:
      {"inicio": 1, "fim": 15}      -> faixa
      {"questoes": [1, 3, 5, 6]}    -> questões específicas
    """
    if "questoes" in definicao:
        return list(definicao["questoes"])
    return list(range(definicao["inicio"], definicao["fim"] + 1))


def _agrupar(questoes):
    """[1, 2, 3, 7] -> '1-3, 7', para as mensagens."""
    partes = []
    for q in sorted(questoes):
        if partes and q == partes[-1][1] + 1:
            partes[-1][1] = q
        else:
            partes.append([q, q])
    return ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in partes)


def _erro_formatacao(trecho, detalhe=None):
    detalhe = detalhe or "use faixas (1-15) ou questões separadas por vírgula (1, 3, 5)"
    return ValueError(f"Formatação incorreta das questões em '{trecho}': {detalhe}. "
                      f"Exemplo: {EXEMPLO_MATERIAS}")


def interpretar_materias(texto, num_questoes):
    """
    "Portugues: 1-15; Fisica: 16, 18" ->
        [("Portugues", [1..15]), ("Fisica", [16, 18])]

    Só entende o texto; se as questões cobrem a prova é com conferir_prova().
    A mesma matéria escrita duas vezes é somada numa só.
    """
    materias = {}  # nome em minúscula -> (nome como digitado, questões)
    for trecho in texto.split(";"):
        trecho = trecho.strip()
        if not trecho:
            continue
        nome, _, lista = trecho.partition(":")
        nome = nome.strip()
        if not nome or not lista.strip():
            raise _erro_formatacao(trecho)
        if nome.lower() in NOMES_RESERVADOS:
            raise _erro_formatacao(trecho, f"'{nome}' já é uma coluna da planilha, use outro nome")
        questoes = materias.setdefault(nome.lower(), (nome, []))[1]
        for parte in lista.split(","):
            m = re.fullmatch(r"\s*(\d+)\s*(?:-\s*(\d+)\s*)?", parte)
            if not m:
                raise _erro_formatacao(trecho)
            inicio, fim = int(m.group(1)), int(m.group(2) or m.group(1))
            if inicio > fim:
                raise _erro_formatacao(trecho, f"a faixa {inicio}-{fim} está invertida")
            if inicio < 1 or fim > num_questoes:
                raise _erro_formatacao(trecho, f"a prova vai da questão 1 à {num_questoes}")
            questoes.extend(range(inicio, fim + 1))
    return list(materias.values())


def conferir_prova(num_questoes, materias_texto, gabarito):
    """
    Devolve {matéria: {"questoes": [...]}} ou levanta ValueError com tudo o
    que o operador precisa corrigir, uma mensagem por linha.

    Cada questão tem que pertencer a exatamente uma matéria: sem matéria
    ficaria fora da nota, e em duas contaria em dobro.
    """
    erros = []
    if len(gabarito) != num_questoes:
        erros.append(f"Gabarito com número de questões diferente do selecionado: "
                     f"{len(gabarito)} letras no gabarito, {num_questoes} questões selecionadas.")
    try:
        materias = interpretar_materias(materias_texto, num_questoes)
    except ValueError as e:
        raise ValueError("\n".join(erros + [str(e)])) from None

    donos = {}  # questão -> matérias em que ela aparece
    for nome, questoes in materias:
        for q in set(questoes):
            donos.setdefault(q, []).append(nome)

    em_duas = {}  # matérias repetidas -> questões
    for q, nomes in donos.items():
        if len(nomes) > 1:
            em_duas.setdefault(" e ".join(nomes), []).append(q)
    for nomes, questoes in em_duas.items():
        erros.append(f"Questão que pertence a mais de uma matéria: {_agrupar(questoes)} "
                     f"está em {nomes}.")

    sem_materia = set(range(1, num_questoes + 1)) - set(donos)
    if sem_materia:
        erros.append(f"Há questões sem matéria selecionada: {_agrupar(sem_materia)}.")

    if erros:
        raise ValueError("\n".join(erros))
    return {nome: {"questoes": sorted(set(questoes))} for nome, questoes in materias}


def resumo_materias(materias):
    """Texto para o operador conferir: 'Portugues 1-15 (15) | Matematica 16-30 (15)'."""
    partes = []
    for nome, definicao in materias.items():
        questoes = questoes_da_materia(definicao)
        partes.append(f"{nome} {_agrupar(questoes)} ({len(questoes)})")
    return " | ".join(partes)


def ler_prova_variavel(pasta):
    """A prova que o painel gravou: {"num_questoes": N, "materias": {...}}."""
    arquivo = pasta / NOME_ARQUIVO
    if not arquivo.exists():
        raise RuntimeError("A prova personalizada ainda não foi registrada. Volte à célula 3, "
                           "preencha os campos e clique em Registrar.")
    return json.loads(arquivo.read_text(encoding="utf-8"))


def abrir_painel(nome_simulado, gabarito, pasta, ao_registrar, anterior=None):
    """
    Mostra, abaixo da célula 3, os campos da prova personalizada.

    ao_registrar: função chamada depois de gravar (o notebook descarrega os
    módulos nela). anterior: o que esta função devolveu na última vez, para
    manter o preenchido quando o operador corrige o gabarito e roda a célula
    de novo.

    Até o operador registrar não existe prova gravada, e a célula 4 para com
    o aviso de ler_prova_variavel() em vez de usar a prova anterior.
    """
    import html

    import ipywidgets as w
    from IPython.display import display

    (pasta / NOME_ARQUIVO).unlink(missing_ok=True)

    largura = {"description_width": "150px"}
    numero = w.BoundedIntText(
        value=anterior["numero"].value if anterior else 1, min=1, max=MAXIMO_QUESTOES,
        description="Número de questões:", style=largura)
    materias = w.Text(
        value=anterior["materias"].value if anterior else "",
        placeholder=EXEMPLO_MATERIAS, description="Matérias:", style=largura,
        layout=w.Layout(width="95%"))
    botao = w.Button(description="Registrar", button_style="success")
    ajuda = w.HTML(f"Matérias por faixa ou por questão, separadas por ponto e vírgula. "
                   f"Exemplo: <code>{EXEMPLO_MATERIAS}</code>")
    saida = w.HTML()

    def registrar(_botao):
        # Uma prova registrada antes neste painel deixa de valer se a nova
        # tentativa tiver erro.
        (pasta / NOME_ARQUIVO).unlink(missing_ok=True)
        try:
            definicao = conferir_prova(numero.value, materias.value, gabarito)
        except ValueError as e:
            saida.value = "".join(f'<div style="color:#d32f2f">✖ {html.escape(linha)}</div>'
                                  for linha in str(e).split("\n"))
            return
        (pasta / NOME_ARQUIVO).write_text(
            json.dumps({"num_questoes": numero.value, "materias": definicao},
                       ensure_ascii=False, indent=2),
            encoding="utf-8")
        ao_registrar()
        texto = (f"Modelo  : personalizado ({numero.value} questoes)\n"
                 f"Materias: {resumo_materias(definicao)}\n"
                 f"Saida   : {nome_simulado}.xlsx\n"
                 f"Gabarito registrado.")
        saida.value = f'<pre style="white-space:pre-wrap">{html.escape(texto)}</pre>'

    botao.on_click(registrar)
    display(w.VBox([ajuda, numero, materias, botao, saida]))
    return {"numero": numero, "materias": materias, "botao": botao, "saida": saida}
