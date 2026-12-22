"""
Correção de cartão torto e de cartão escaneado de cabeça para baixo (item 8
do plano).

alinhar_gabarito() estica a folha pelos 4 marcadores de canto. Isso resolve
uma folha girada por inteiro, mas não uma que torceu ao entrar no scanner: um
lado da folha fica reto, o outro sobe ou desce, e uma faixa sai espremida.
Os cantos encaixam, e no meio a grade cai até meia bolha fora do lugar.

Aqui a grade é comparada com as bolhas impressas:
  1. a imagem ganha um mapa que é alto no centro de cada círculo impresso,
     esteja a bolha marcada ou vazia (só a borda do círculo conta);
  2. cada coluna de bolhas procura o deslocamento vertical e a inclinação que
     mais batem com esse mapa, com uma penalidade para colunas vizinhas que
     discordem -- sem ela, uma coluna poderia encaixar uma linha acima ou
     abaixo da certa;
  3. as regiões de respostas e de inscrição são redesenhadas com as bolhas no
     lugar em que a grade do config espera.

A nota de encaixe da etapa 2 também diz se a folha está de cabeça para baixo:
as bolhas só batem com a grade numa das duas posições.
"""
import cv2
import numpy as np

from corretor.config import GRADE_INSCRICAO, GRADE_RESPOSTAS

# Raio da bolha impressa na imagem alinhada (800x1130), em pixels. As da
# inscrição são maiores que as das respostas.
RAIO_RESPOSTA = 7.3
RAIO_INSCRICAO = 8.5

# Limites da procura, em pixels da imagem alinhada.
DESLOCAMENTO_Y = 20
DESLOCAMENTO_X = 9
INCLINACAO = 16  # diferença de deslocamento entre a primeira e a última linha
PASSO_INCLINACAO = 2
PENALIDADE_VIZINHA = 0.5  # por pixel de desacordo entre colunas vizinhas
PENALIDADE_X = 0.5  # por pixel de deslocamento horizontal

# Abaixo disso a folha é considerada reta e a imagem não é tocada: a leitura
# de um cartão normal fica idêntica à de antes desta correção.
DESVIO_MINIMO = 4.0


def _mapa_de_bolhas(imagem, raio):
    """Quanto cada pixel parece ser o centro de um círculo: borda escura com branco em volta."""
    n = int(raio + 6)
    yy, xx = np.mgrid[-n:n + 1, -n:n + 1]
    r = np.hypot(xx, yy)
    borda = (np.abs(r - raio) <= 1.0).astype(np.float32)
    fora = ((r >= raio + 2.5) & (r <= raio + 4.5)).astype(np.float32)
    nucleo = fora / fora.sum() - borda / borda.sum()
    mapa = cv2.filter2D(imagem.astype(np.float32), -1, nucleo, borderType=cv2.BORDER_REPLICATE)
    return np.maximum(cv2.GaussianBlur(mapa, (3, 3), 0), 0)


def _colunas_respostas():
    """[(x do centro, [y do centro de cada linha])], da esquerda para a direita."""
    g = GRADE_RESPOSTAS
    return [
        (b["x_ini"] + (k + 0.5) * b["passo_x"],
         g["y_questoes_ini"] + (np.arange(b["linhas"]) + 0.5) * g["passo_y"])
        for b in g["blocos"] for k in range(5)
    ]


def _colunas_inscricao():
    g = GRADE_INSCRICAO
    ys = g["y_ini"] + (np.arange(g["qtd_linhas"]) + 0.5) * g["passo_y"]
    return [(g["x_ini"] + (k + 0.5) * g["passo_x"], ys) for k in range(g["qtd_colunas"])]


def _encaixar(mapa, colunas):
    """
    Devolve (nota, [(dx, dy) por coluna]), com dx e dy como vetores, um valor
    por linha da grade. A nota é o contraste médio nas bolhas encontradas.
    """
    altura = max(ys[-1] - ys[0] for _, ys in colunas)
    topo = min(ys[0] for _, ys in colunas)
    dys = np.arange(-DESLOCAMENTO_Y, DESLOCAMENTO_Y + 1)
    incs = np.arange(-INCLINACAO, INCLINACAO + 1, PASSO_INCLINACAO)
    dxs = np.arange(-DESLOCAMENTO_X, DESLOCAMENTO_X + 1)
    # Estado de uma coluna: deslocamento no topo e no pé da grade.
    est_topo = np.repeat(dys, len(incs)).astype(np.float32)
    est_pe = est_topo + np.tile(incs, len(dys))

    borda = 40
    m = cv2.copyMakeBorder(mapa, borda, borda, borda, borda, cv2.BORDER_CONSTANT, value=0)

    notas, melhores_dx = [], []
    for x, ys in colunas:
        frac = (ys - topo) / altura
        y = ys[None] + est_topo[:, None] * (1 - frac) + est_pe[:, None] * frac
        yi = np.rint(y).astype(int) + borda
        xi = np.rint(x + dxs).astype(int) + borda
        soma = m[yi[:, :, None], xi[None, None, :]].mean(axis=1)  # estado x dx
        soma = soma - PENALIDADE_X * np.abs(dxs)
        melhores_dx.append(dxs[soma.argmax(axis=1)])
        notas.append(soma.max(axis=1))

    # Caminho de melhor nota total pelas colunas (programação dinâmica).
    desacordo = PENALIDADE_VIZINHA * (np.abs(est_topo[:, None] - est_topo[None])
                                      + np.abs(est_pe[:, None] - est_pe[None])) / 2
    acumulada, origem = notas[0], []
    for nota in notas[1:]:
        opcoes = acumulada[None, :] - desacordo
        origem.append(opcoes.argmax(axis=1))
        acumulada = opcoes.max(axis=1) + nota
    estado = int(acumulada.argmax())
    caminho = [estado]
    for o in reversed(origem):
        estado = int(o[estado])
        caminho.append(estado)
    caminho.reverse()

    ajustes = []
    for c, (x, ys) in enumerate(colunas):
        e = caminho[c]
        frac = (ys - topo) / altura
        dy = est_topo[e] * (1 - frac) + est_pe[e] * frac
        ajustes.append(_refinar(m, borda, x, ys, float(melhores_dx[c][e]), dy))
    nota_media = float(np.mean([n[e] for n, e in zip(notas, caminho)]))
    return nota_media, ajustes


def _refinar(m, borda, x, ys, dx, dy, raio=3):
    """
    Ajuste fino: acha o pico de cada bolha perto do encaixe da coluna e
    alisa ao longo da coluna, para uma bolha mal impressa não sair sozinha do
    lugar.
    """
    px, py = [], []
    for y, d in zip(ys, dy):
        cx, cy = int(round(x + dx)) + borda, int(round(y + d)) + borda
        janela = m[cy - raio:cy + raio + 1, cx - raio:cx + raio + 1]
        peso = janela ** 4
        total = peso.sum()
        if total <= 0:
            px.append(dx)
            py.append(d)
            continue
        r = np.arange(-raio, raio + 1)
        px.append(cx - borda + (peso.sum(axis=0) @ r) / total - x)
        py.append(cy - borda + (peso.sum(axis=1) @ r) / total - y)
    return _alisar(np.array(px)), _alisar(np.array(py))


def _alisar(v):
    """Mediana de 5 seguida de média de 3, ao longo das linhas da coluna."""
    if len(v) < 5:
        return np.full(len(v), np.median(v))
    e = np.pad(v, 2, mode="edge")
    v = np.median(np.stack([e[i:i + len(v)] for i in range(5)]), axis=0)
    e = np.pad(v, 1, mode="edge")
    return (e[:-2] + e[1:-1] + e[2:]) / 3


def _redesenhar(imagem, saida, colunas, ajustes, passo_y):
    """Copia para 'saida' a região das colunas, com cada bolha no lugar esperado."""
    xs = np.array([x for x, _ in colunas])
    y1 = int(min(ys[0] for _, ys in colunas) - passo_y / 2)
    y2 = int(np.ceil(max(ys[-1] for _, ys in colunas) + passo_y / 2)) + 1
    x1, x2 = int(xs[0] - 14), min(int(np.ceil(xs[-1] + 15)), imagem.shape[1])
    linhas = np.arange(y1, min(y2, imagem.shape[0]))
    dx = np.stack([np.interp(linhas, ys, a[0]) for (_, ys), a in zip(colunas, ajustes)])
    dy = np.stack([np.interp(linhas, ys, a[1]) for (_, ys), a in zip(colunas, ajustes)])
    # Entre uma coluna e a vizinha o deslocamento muda aos poucos.
    alvo = np.arange(x1, x2)
    i = np.clip(np.searchsorted(xs, alvo) - 1, 0, len(xs) - 2)
    t = np.clip((alvo - xs[i]) / (xs[i + 1] - xs[i]), 0, 1)[:, None]
    mapa_x = (alvo[:, None] + dx[i] * (1 - t) + dx[i + 1] * t).T.astype(np.float32)
    mapa_y = (linhas[None] + dy[i] * (1 - t) + dy[i + 1] * t).T.astype(np.float32)
    saida[linhas[0]:linhas[-1] + 1, x1:x2] = cv2.remap(
        imagem, mapa_x, mapa_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def medir_encaixe(imagem_alinhada):
    """Devolve (nota, ajustes das respostas, ajustes da inscrição)."""
    nota_r, respostas = _encaixar(_mapa_de_bolhas(imagem_alinhada, RAIO_RESPOSTA), _colunas_respostas())
    nota_i, inscricao = _encaixar(_mapa_de_bolhas(imagem_alinhada, RAIO_INSCRICAO), _colunas_inscricao())
    return (nota_r + nota_i) / 2, respostas, inscricao


def desvio_maximo(ajustes):
    """Maior distância, em pixels, entre a grade e a bolha impressa."""
    return max(float(np.hypot(dx, dy).max()) for dx, dy in ajustes)


def desentortar(imagem_alinhada, respostas, inscricao):
    """
    Devolve (imagem, desvio máximo encontrado). Região com desvio menor que
    DESVIO_MINIMO sai igual à de entrada.
    """
    saida = imagem_alinhada
    desvios = []
    for colunas, ajustes, passo_y in [
        (_colunas_respostas(), respostas, GRADE_RESPOSTAS["passo_y"]),
        (_colunas_inscricao(), inscricao, GRADE_INSCRICAO["passo_y"]),
    ]:
        desvio = desvio_maximo(ajustes)
        desvios.append(desvio)
        if desvio < DESVIO_MINIMO:
            continue
        if saida is imagem_alinhada:
            saida = imagem_alinhada.copy()
        _redesenhar(imagem_alinhada, saida, colunas, ajustes, passo_y)
    return saida, max(desvios)
