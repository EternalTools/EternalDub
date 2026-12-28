# SPDX-License-Identifier: MIT
# EternalDub - Copyright (C) 2026 Moguel0818 e colaboradores / and contributors
# -*- coding: utf-8 -*-
"""
EternalDub_imagem.py - 1.8.4: sincronia POR TRECHOS PELA IMAGEM (nada de interface grafica).

Pedido (issue #1 no GitHub): um DVD com cenas extras e uma dublagem de VHS sem elas. Com a dublagem em OUTRO idioma,
o unico som em comum e a trilha (musica e efeitos); numa cena longa e com pouca trilha, o mapa pelo som se perde: a
dublagem seguia tocando por cima da cena extra e so se reencontrava muito depois (ou nunca). Quando o arquivo da
dublagem tem VIDEO (a captura do VHS) ou ha um video de referencia, os dois videos sao comparados quadro a quadro,
como na sincronia pela imagem do EternalFanEdit (EternalFanEdit_visual), adaptado a filmes inteiros:

  1. Os dois videos sao lidos a TAXA quadros por segundo, em cinza 64x48 (ficam no cache: na segunda vez e
     instantaneo). Cada quadro vira uma miniatura 16x12 sem as tarjas, normalizada (EternalDub_video.miniaturas):
     brilho, contraste, cor, resolucao (SD x HD) e compressao nao importam. Proporcoes diferentes (16:9 x 4:3): as
     hipoteses de recorte centrado de EternalDub_video (pan&scan e open matte); fica a que casa mais.
  2. Velocidade e atrasos: quadros do filme a cada AMOSTRA_S s sao procurados na dublagem inteira. Cada par
     (tempo do filme, tempo da dublagem) bem casado da um atraso; a velocidade e a que junta os atrasos em grupos
     (os trechos); ela e afinada pela inclinacao dentro dos grupos. Os grupos dizem quais atrasos existem.
  3. Caminho: para cada quadro do filme (na grade de TAXA por segundo), o atraso da dublagem ou "nenhum" (a dublagem
     nao tem aquela imagem: a cena extra). Programacao dinamica (o Viterbi do mapa pelo som, mas na imagem): ficar no
     mesmo atraso nao custa nada, andar um passo custa PERTO, pular para qualquer atraso (ou para "nenhum") custa
     CORTE. Cada quadro vale (semelhanca - tau), com tau medido nos pares (entre o que casa e o que nao casa);
     quadros lisos (tela preta, fade) valem 0 e nao quebram nada.
  4. Trechos: atrasos seguidos iguais (ou a um passo) viram um trecho; trechos sem prova (menos de MIN_TRECHO_S s de
     quadros bons) saem. O atraso de cada trecho e medido de novo no video inteiro (todos os quadros, nao so a grade)
     em ate 3 janelas: precisao de um quadro.
  5. Emendas: o ponto de cada troca de atraso pelo modelo de BURACO do mapa pelo som (a dublagem nao tem o pedaco do
     filme do tamanho da diferenca dos atrasos, logo depois da emenda) ou de troca simples (a dublagem tem algo a
     mais: sai). Depois, no EternalDub_core.mapear: a conferencia pelo video no quadro exato
     (EternalDub_video.refinar_pedacos) e a forma de onda (alinhamento.afinar_mapa_pela_onda).

pontuar() mede um mapa qualquer (o do som, por exemplo) pela imagem, com a mesma conta: o nucleo usa isso para
escolher entre o mapa pelo som e o mapa pela imagem quando os dois existem.

Convencoes (as do EternalDub_video): tempos na linha do tempo da analise; pedacos [[ini_filme, fim_filme, ini_dub]]
com ini_dub no tempo ORIGINAL da dublagem; tempo esticado da dublagem = original / atempo; atraso de um pedaco =
ini_filme - ini_dub / atempo.
"""
import hashlib
import math
import os
import re
import subprocess
import tempfile

import numpy as np

import EternalDub_video as vid
from EternalDub_i18n import tr

VERSAO_IMAGEM = "1.8.5"

TAXA = 4.0                 # quadros por segundo da grade
LISO = 4.0                 # desvio padrao (0-255) abaixo disso: quadro liso (preto, branco, uma cor so)
AMOSTRA_S = 2.0            # passo das amostras do filme procuradas na dublagem inteira
AMOSTRA_MIN = 0.55         # semelhanca minima de uma amostra bem casada ...
AMOSTRA_MARGEM = 0.03      # ... e a vantagem dela sobre o melhor quadro a mais de AMOSTRA_LONGE_S dali
AMOSTRA_LONGE_S = 3.0
GRUPO_S = 0.6              # atrasos assim proximos sao do mesmo grupo (trecho)
GRUPO_MIN = 3              # amostras para um grupo valer
VEL_MIN, VEL_MAX, VEL_PASSO = 0.94, 1.07, 1e-4   # busca da velocidade (dublagem / filme)
BANDA_S = 12.0             # s em volta de cada atraso visto (os estados do caminho)
BANDA_PRINCIPAL_S = 30.0   # ... e em volta do atraso principal
MAX_ESTADOS = 12000
CORTE = 3.0                # custo de um pulo (corte) no caminho
PERTO = 1.0                # custo de andar um passo da grade (deriva que sobrou da velocidade)
EMISSAO_MIN = -0.6         # um quadro que nao casa custa no maximo isto
MIN_TRECHO_S = 2.0         # trecho com menos que isto de quadros bons nao vale
TAU_MIN, TAU_MAX = 0.35, 0.80
FINO_JANELA_S = 3.0        # janelas do atraso fino (todos os quadros)
FINO_RAIO_S = 0.30
FINO_PASSO_S = 0.004
FINO_ESPACO_S = 45.0       # uma janela a cada 45 s de trecho (a velocidade fina sai das janelas vizinhas) ...
FINO_MAX_JANELAS = 48      # ... ate tantas no filme inteiro
VEL_FINA_GANHO = 0.6       # a velocidade fina so vale se o erro dela for ate isto do erro de um degrau por trecho
VANTAGEM_MIN = 8.0         # o mapa pela imagem so ganha do pelo som com esta vantagem (~5 s de quadros a mais casados)
COBERTURA_MIN = 0.25       # fracao dos quadros do filme (nao lisos) com a imagem da dublagem para o mapa valer
CRIAR_SEM_JANELA = vid.CRIAR_SEM_JANELA
# 1.8.5: cenas trocadas (o filme tem uma cena e a dublagem, outra no lugar) e cenas em outra ordem
VOLTA_FOLGA_S = 1.0        # a dublagem do trecho seguinte comeca mais que isto antes do fim do anterior: ela VOLTA
MOVIDA_MIN_S = 8.0         # uma cena fora de ordem so vale com esta quantidade de quadros bons ...
MOVIDA_DENSIDADE = 0.7     # ... nesta fracao dos quadros (nao lisos) dela ...
MOVIDA_REPETE = 0.2        # ... e se a dublagem dela nao toca tambem em outro trecho (mais que esta fracao)
TROCA_ABRE = 4.0           # custo de dizer que um pedaco do filme, junto de uma emenda, nao e de nenhum dos lados ...
TROCA_QUADRO = 0.1         # ... e de cada quadro dele (quadros lisos nao provam nada: ficam com a dublagem)
RECORTES = 7               # posicoes do recorte num pan&scan (0 = esquerda, 1 = direita): o operador segue a cena
FORA_DO_CENTRO = 0.06      # desconto na semelhanca do recorte na ponta (0 no meio): com a camera andando para o lado, um
#                            recorte deslocado imita outro atraso; sem prova melhor, vale o do meio
RECORTE_ANDA_GANHO = 1.15  # o recorte que segue a cena so vale se casar esta vez mais amostras do que o parado
FINO_RAIO_ANDA_S = 0.75    # raio do atraso fino com o recorte que segue a cena
FRACOES = tuple(float(x) for x in np.linspace(0.0, 1.0, RECORTES))


def semelhancas(F, D):
    """
    (n, m): a semelhanca de cada quadro de F com cada um de D. 1.8.5: F pode ter varias posicoes de recorte por quadro
    (n, R, 192): vale a melhor.
    """
    if F.ndim == 2:
        return F @ D.T
    d = _descontos(F.shape[1])
    S = F[:, 0] @ D.T - d[0]
    for r in range(1, F.shape[1]):
        np.maximum(S, F[:, r] @ D.T - d[r], out=S)
    return S


def _descontos(R):
    return (FORA_DO_CENTRO * np.abs(np.linspace(-1.0, 1.0, R))).astype(np.float32)


def semelhanca_par(F, D):
    """(n,): a semelhanca do quadro i de F com o quadro i de D (a melhor posicao de recorte, se houver varias)."""
    if F.ndim == 2:
        return np.einsum("ij,ij->i", F, D)
    return (np.einsum("irj,ij->ir", F, D) - _descontos(F.shape[1])).max(axis=1)


class Cancelado(vid.Cancelado):
    pass


class SemImagem(RuntimeError):
    """O mapa pela imagem nao deu (sem video, imagens diferentes demais...): fica o mapa pelo som."""


def _cancelou(cancelar):
    if cancelar is not None and cancelar.is_set():
        raise Cancelado()


# ----------------------------------------------------------------- leitura dos dois videos (com cache)
def _chave(caminho, pos, taxa):
    st = os.stat(caminho)
    base = "%s|%d|%d|%d|%.3f|img%s" % (os.path.abspath(caminho), st.st_size, int(st.st_mtime), int(pos), taxa,
                                        VERSAO_IMAGEM)
    return hashlib.sha1(base.encode("utf-8")).hexdigest()


_PTS = re.compile(r"\bn:\s*\d+\s+pts:\s*-?\d+\s+pts_time:\s*(-?[0-9.]+)")


def ler_video(ffmpeg, caminho, pos_video, duracao=None, taxa=TAXA, cache_dir=None, cancelar=None, prog=None):
    """
    (tempos, quadros): o video inteiro a `taxa` quadros por segundo, em cinza 64x48 (N, 48, 64) uint8, com o
    horario de cada quadro na linha do tempo da analise (a mesma de EternalDub_video.ler_quadros). Guardado em
    cache_dir (npz): na segunda vez e instantaneo.
    """
    prog = prog or (lambda f: None)
    arq = None
    if cache_dir is not None:
        try:
            arq = os.path.join(str(cache_dir), _chave(caminho, pos_video, taxa) + ".img.npz")
            if os.path.isfile(arq):
                z = np.load(arq)
                prog(1.0)
                return z["t"], z["q"]
        except Exception:
            arq = arq if arq else None
    H, W = vid.LADO * 3 // 4, vid.LADO
    cmd = [ffmpeg, "-hide_banner", "-nostdin", "-v", "info", "-ss", "0", "-i", caminho,
           "-map", "0:v:%d" % int(pos_video), "-an", "-sn", "-dn",
           "-vf", "fps=%g,scale=%d:%d:flags=area,format=gray,showinfo" % (taxa, W, H),
           "-f", "rawvideo", "pipe:1"]
    err = tempfile.TemporaryFile()
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=err, stdin=subprocess.DEVNULL,
                         creationflags=CRIAR_SEM_JANELA)
    partes, lidos = [], 0
    total = max(1.0, float(duracao or 0) * taxa * H * W)
    try:
        while True:
            _cancelou(cancelar)
            d = p.stdout.read(1 << 20)
            if not d:
                break
            partes.append(d)
            lidos += len(d)
            prog(min(0.99, lidos / total))
        p.wait()
        err.seek(0)
        texto = err.read().decode("utf-8", "replace")
    finally:
        if p.poll() is None:
            try:
                p.kill()
            except OSError:
                pass
            p.wait()
        p.stdout.close()
        err.close()
    bruto = b"".join(partes)
    partes.clear()
    tempos = [float(x) for x in _PTS.findall(texto)]
    n = min(len(bruto) // (H * W), len(tempos))
    if n < 10:
        raise SemImagem(tr("Não deu para ler a imagem de %s.") % os.path.basename(caminho))
    q = np.frombuffer(bruto[:n * H * W], np.uint8).reshape(n, H, W).copy()
    del bruto
    t = np.array(tempos[:n], np.float64)
    if arq:
        try:
            os.makedirs(os.path.dirname(arq), exist_ok=True)
            tmp = arq + ".tmp.npz"
            np.savez(tmp, t=t, q=q)
            os.replace(tmp, arq)
        except OSError:
            pass
    prog(1.0)
    return t, q


# ----------------------------------------------------------------- assinaturas
def regiao_util(q):
    """(y0, y1, x0, x1) sem as tarjas pretas, medida numa amostra dos quadros (como EternalDub_video._sem_tarjas)."""
    passo = max(1, len(q) // 2000)
    return vid._sem_tarjas(np.asarray(q[::passo], np.float32))


def aspecto(q, dar):
    """A proporcao mostrada da imagem sem as tarjas (EternalDub_video.aspecto_util, numa amostra)."""
    passo = max(1, len(q) // 2000)
    return vid.aspecto_util(q[::passo], dar)


def assinaturas(q, dar=None, alvo=None, bloco=4096, fracoes=None):
    """
    (M, desvio): as miniaturas (N, 192) normalizadas (as de EternalDub_video.miniaturas: a mesma regiao sem tarjas
    e o mesmo recorte centrado para todos os quadros) e o desvio padrao de cada quadro na regiao (0-255), por blocos
    (um filme inteiro nao cabe de uma vez em float). 1.8.5: fracoes: as posicoes do recorte (0 = esquerda, 1 =
    direita) quando a imagem e mais larga que o alvo; M vira (N, len(fracoes), 192).
    """
    y0, y1, x0, x1 = regiao_util(q)
    H, W = q.shape[1:]
    if alvo:
        asp = ((x1 - x0) / float(W)) / ((y1 - y0) / float(H)) * float(dar or W / float(H))
        if asp > alvo * 1.01:
            nova = max(2, int(round((x1 - x0) * alvo / asp)))
            if fracoes:
                sobra = (x1 - x0) - nova
                partes = [_assinaturas_da_regiao(q, y0, y1, x0 + int(round(f * sobra)), x0 + int(round(f * sobra)) + nova,
                                                 bloco) for f in fracoes]
                return np.stack([m for m, _ in partes], axis=1), np.max([d for _, d in partes], axis=0)
            x0 += ((x1 - x0) - nova) // 2
            x1 = x0 + nova
        elif asp < alvo / 1.01:
            nova = max(2, int(round((y1 - y0) * asp / alvo)))
            y0 += ((y1 - y0) - nova) // 2
            y1 = y0 + nova
    return _assinaturas_da_regiao(q, y0, y1, x0, x1, bloco)


def _assinaturas_da_regiao(q, y0, y1, x0, x1, bloco):
    n = len(q)
    M = np.empty((n, vid.MINIATURA[0] * vid.MINIATURA[1]), np.float32)
    desvio = np.empty(n, np.float32)
    yi = np.linspace(0, y1 - y0, vid.MINIATURA[0] + 1).astype(int)
    xi = np.linspace(0, x1 - x0, vid.MINIATURA[1] + 1).astype(int)
    for i in range(0, n, bloco):
        x = q[i:i + bloco, y0:y1, x0:x1].astype(np.float32)
        desvio[i:i + bloco] = x.reshape(len(x), -1).std(axis=1)
        out = np.empty((len(x), vid.MINIATURA[0], vid.MINIATURA[1]), np.float32)
        for a in range(vid.MINIATURA[0]):
            for b in range(vid.MINIATURA[1]):
                out[:, a, b] = x[:, yi[a]:max(yi[a] + 1, yi[a + 1]), xi[b]:max(xi[b] + 1, xi[b + 1])].mean(axis=(1, 2))
        out = out.reshape(len(x), -1)
        out -= out.mean(axis=1, keepdims=True)
        M[i:i + bloco] = out / (np.linalg.norm(out, axis=1, keepdims=True) + 1e-3)
    return M, desvio


# ----------------------------------------------------------------- amostras: velocidade e atrasos
def amostras(F, lf, tf, D, ld, td, passo_s=AMOSTRA_S, cancelar=None, prog=None):
    """
    Quadros do filme a cada passo_s s (nao lisos) procurados na dublagem inteira. Devolve (t_filme, t_dub, sim,
    sim_longe): so os bem casados (sim >= AMOSTRA_MIN e AMOSTRA_MARGEM acima do melhor a mais de AMOSTRA_LONGE_S).
    """
    prog = prog or (lambda f: None)
    if not len(tf) or not len(td):
        return np.zeros(0), np.zeros(0), np.zeros(0), np.zeros(0)
    marcas = np.arange(float(tf[0]), float(tf[-1]), passo_s)
    idx = np.unique(np.clip(np.searchsorted(tf, marcas), 0, len(tf) - 1))
    idx = idx[~lf[idx]]
    ok_d = ~ld
    T1, T2, S1, S2 = [], [], [], []
    for k in range(0, len(idx), 256):
        _cancelou(cancelar)
        prog(k / max(1, len(idx)))
        ii = idx[k:k + 256]
        S = semelhancas(F[ii], D)
        S[:, ~ok_d] = -1.0
        j = S.argmax(axis=1)
        s1 = S[np.arange(len(ii)), j]
        tj = td[j]
        longe = np.abs(td[None, :] - td[j][:, None]) > AMOSTRA_LONGE_S
        s2 = np.where(longe, S, -1.0).max(axis=1)
        T1.append(tf[ii])
        T2.append(tj)
        S1.append(s1)
        S2.append(s2)
    prog(1.0)
    t1, t2, s1, s2 = (np.concatenate(x) for x in (T1, T2, S1, S2))
    bom = (s1 >= AMOSTRA_MIN) & (s1 - s2 >= AMOSTRA_MARGEM)
    return t1[bom], t2[bom], s1[bom], s2[bom]


def _apoiados(d, raio):
    """Quantos outros atrasos (ordenados) ha a ate `raio` de cada um."""
    return np.searchsorted(d, d + raio, side="right") - np.searchsorted(d, d - raio, side="left") - 1


def grupos(t1, t2, a, raio=GRUPO_S):
    """
    Os grupos de atraso (t_filme - t_dub/a) das amostras: [{"atraso", "n", "idx"}] com pelo menos GRUPO_MIN
    amostras, em ordem de atraso.
    """
    d = t1 - t2 / a
    o = np.argsort(d)
    ds = d[o]
    out, i = [], 0
    while i < len(ds):
        j = i + 1
        while j < len(ds) and ds[j] - ds[j - 1] <= raio:
            j += 1
        if j - i >= GRUPO_MIN:
            out.append({"atraso": float(np.median(ds[i:j])), "n": int(j - i), "idx": o[i:j]})
        i = j
    return out


def velocidade(t1, t2, a_dica=None):
    """
    A velocidade a (tempo da dublagem / tempo do filme) que junta os atrasos das amostras em grupos: busca em
    [VEL_MIN, VEL_MAX] (e a dica da deteccao pelo som), afinada pela inclinacao dentro dos grupos. None sem apoio.
    """
    if len(t1) < 2 * GRUPO_MIN:
        return None
    cand = np.arange(VEL_MIN, VEL_MAX + VEL_PASSO / 2, VEL_PASSO)
    if a_dica:
        cand = np.concatenate([cand, [float(a_dica)]])
    # a velocidade certa junta os atrasos em poucos valores (um por trecho): a soma dos quadrados do histograma
    # (caixas de 0,25 s, em duas fases) e a maior. (Contar vizinhos nao serve: com muitas amostras, uma velocidade
    # errada espalha os atrasos, mas cada um ainda tem vizinhos perto.)
    melhor, a0 = -1.0, None
    for a in cand:
        d = t1 - t2 / a
        v = 0.0
        for fase in (0.0, 0.125):
            _, c = np.unique(np.floor((d - fase) / 0.25).astype(np.int64), return_counts=True)
            v = max(v, float((c.astype(np.float64) ** 2).sum()))
        if v > melhor:
            melhor, a0 = v, float(a)
    if a0 is None or not grupos(t1, t2, a0):
        return None
    a = a0
    for _ in range(2):                              # inclinacao comum dentro dos grupos (minimos quadrados)
        sxy = sxx = 0.0
        for g in grupos(t1, t2, a, 0.4):
            if g["n"] < 4:
                continue
            x, y = t1[g["idx"]], t2[g["idx"]]
            x, y = x - x.mean(), y - y.mean()
            sxy += float((x * y).sum())
            sxx += float((x * x).sum())
        if sxx <= 0:
            break
        a_novo = sxy / sxx
        if not (VEL_MIN - 0.01 <= a_novo <= VEL_MAX + 0.01):
            break
        a = a_novo
    return a


# ----------------------------------------------------------------- o caminho
def _grade_da_dub(td, a, taxa):
    """Para cada passo k da grade (tempo esticado k/taxa), o quadro da dublagem mais perto (ou -1 se longe)."""
    u = td / a
    K = int(math.ceil(float(u[-1]) * taxa)) + 2
    g = np.arange(K) / taxa
    j = np.clip(np.searchsorted(u, g), 1, len(u) - 1)
    j = np.where(np.abs(u[j - 1] - g) <= np.abs(u[j] - g), j - 1, j)
    j[np.abs(u[j] - g) > 0.75 / taxa] = -1
    return j


def colunas(atrasos, principal, taxa=TAXA):
    """
    Os atrasos (em passos da grade) que o caminho examina: BANDA_S em volta de cada atraso visto e
    BANDA_PRINCIPAL_S em volta do principal, com uma coluna MORTA entre faixas separadas. (L, vivo).
    """
    faixas = [(principal - BANDA_PRINCIPAL_S, principal + BANDA_PRINCIPAL_S)]
    faixas += [(x - BANDA_S, x + BANDA_S) for x in atrasos]
    faixas = sorted((int(math.floor(lo * taxa)), int(math.ceil(hi * taxa))) for lo, hi in faixas)
    juntas = []
    for lo, hi in faixas:
        if juntas and lo <= juntas[-1][1] + 1:
            juntas[-1] = (juntas[-1][0], max(juntas[-1][1], hi))
        else:
            juntas.append((lo, hi))
    L, vivo = [], []
    for k, (lo, hi) in enumerate(juntas):
        if k:
            L.append(L[-1] + 1)
            vivo.append(False)
        L.extend(range(lo, hi + 1))
        vivo.extend([True] * (hi - lo + 1))
    L = np.array(L, np.int64)
    if len(L) > MAX_ESTADOS:                         # filme com atrasos espalhados demais: fica perto do principal
        c = int(round(principal * taxa))
        m = np.abs(L - c) <= MAX_ESTADOS // 2
        L, vivo = L[m], list(np.array(vivo)[m])
    return L, np.array(vivo, bool)


def emissoes(F, lf, gi, Dg, ldg, L, vivo, tau, i0, i1):
    """
    As linhas [i0, i1) da tabela do caminho: quanto cada quadro do filme vale em cada atraso L (passos da grade):
    semelhanca - tau (entre EMISSAO_MIN e 1); quadro liso (de qualquer lado): 0; sem dublagem ali ou coluna morta:
    -1.
    """
    g = gi[i0:i1]
    kk = g[:, None] - L[None, :]
    K = len(Dg)
    ok = (kk >= 0) & (kk < K) & vivo[None, :]
    E = np.full(kk.shape, -1.0, np.float32)
    lo, hi = max(0, int(g.min() - L.max())), min(K, int(g.max() - L.min()) + 1)
    if hi > lo:
        S = semelhancas(F[i0:i1], Dg[lo:hi])
        r, c = np.nonzero(ok)
        k = kk[r, c]
        E[r, c] = np.clip(S[r, k - lo] - tau, EMISSAO_MIN, 1.0)
        liso = ldg[k] | lf[i0:i1][r]
        E[r[liso], c[liso]] = 0.0
    # sem dublagem nesse tempo (antes do comeco ou depois do fim dela): -1 (ja esta)
    return E


def caminho(F, lf, gi, Dg, ldg, L, vivo, tau, cancelar=None, prog=None):
    """
    Programacao dinamica: para cada quadro do filme, a coluna (atraso) ou -1 (nenhum). Ficar: 0; um passo: PERTO;
    pular (ou entrar/sair de "nenhum"): CORTE. "Nenhum" vale 0 por quadro.
    """
    prog = prog or (lambda f: None)
    N, Q = len(gi), len(L)
    volta = np.zeros((N, Q), np.uint8)       # 0 ficou, 1 veio da coluna c-1, 2 da c+1, 3 pulo de uma coluna, 4 de "nenhum"
    de_onde = np.zeros(N, np.int64)          # a coluna de onde veio um pulo nesta linha
    nenhum_de = np.full(N, -1, np.int64)     # "nenhum" veio de: -1 = nenhum, senao a coluna
    bloco = 256
    E = emissoes(F, lf, gi, Dg, ldg, L, vivo, tau, 0, min(N, bloco))
    V = E[0].astype(np.float64)
    Vn = 0.0
    neg = -1e18
    for i in range(1, N):
        if i % bloco == 0:
            _cancelou(cancelar)
            prog(i / float(N))
            E = emissoes(F, lf, gi, Dg, ldg, L, vivo, tau, i, min(N, i + bloco))
        e = E[i % bloco]
        jm = int(np.argmax(V))
        vb = float(V[jm])
        esq = np.empty(Q)
        esq[0] = neg
        esq[1:] = V[:-1] - PERTO
        dir_ = np.empty(Q)
        dir_[-1] = neg
        dir_[:-1] = V[1:] - PERTO
        melhor = V.copy()
        esc = np.zeros(Q, np.uint8)
        m = esq > melhor
        melhor[m], esc[m] = esq[m], 1
        m = dir_ > melhor
        melhor[m], esc[m] = dir_[m], 2
        pulo, de_pulo = (vb - CORTE, 3) if vb >= Vn else (Vn - CORTE, 4)
        m = pulo > melhor
        melhor[m], esc[m] = pulo, de_pulo
        volta[i] = esc
        de_onde[i] = jm
        if vb - CORTE > Vn:
            Vn_novo, nenhum_de[i] = vb - CORTE, jm
        else:
            Vn_novo = Vn
        V = melhor + e
        Vn = Vn_novo
    js = np.full(N, -1, np.int64)
    estado = int(np.argmax(V)) if float(V.max()) > Vn else -1
    for i in range(N - 1, -1, -1):
        js[i] = estado
        if i == 0:
            break
        if estado < 0:
            estado = int(nenhum_de[i])
        else:
            k = int(volta[i, estado])
            if k == 1:
                estado -= 1
            elif k == 2:
                estado += 1
            elif k == 3:
                estado = int(de_onde[i])
            elif k == 4:
                estado = -1
    prog(1.0)
    return js


# ----------------------------------------------------------------- trechos e emendas
def _sims(F, gi, Dg, ldg, i0, i1, atraso_passos):
    """Semelhanca dos quadros [i0, i1) do filme com a dublagem no atraso dado (passos da grade); NaN sem dublagem."""
    k = gi[i0:i1] - int(atraso_passos)
    out = np.full(i1 - i0, np.nan, np.float32)
    ok = (k >= 0) & (k < len(Dg))
    if ok.any():
        out[ok] = semelhanca_par(F[i0:i1][ok], Dg[k[ok]])
        out[np.nonzero(ok)[0][ldg[k[ok]]]] = np.nan
    return out


def trechos_do_caminho(js, L, F, lf, gi, Dg, ldg, tau, taxa=TAXA):
    """
    [{"i0", "i1" (primeiro/ultimo quadro bom), "atraso" (s), "bons"}]: atrasos seguidos iguais (ou a um passo)
    viram um trecho; trechos com menos de MIN_TRECHO_S s de quadros bons saem.
    """
    N = len(js)
    corridas, i = [], 0
    while i < N:
        if js[i] < 0:
            i += 1
            continue
        a = i
        while i + 1 < N and js[i + 1] == js[a]:
            i += 1
        c = int(js[a])
        s = _sims(F, gi, Dg, ldg, a, i + 1, L[c])
        bons = np.nonzero((s >= tau) & ~lf[a:i + 1])[0]
        if len(bons):
            corridas.append({"i0": a + int(bons[0]), "i1": a + int(bons[-1]), "passo": int(L[c]),
                             "bons": int(len(bons))})
        i += 1
    juntos = []
    for c in corridas:
        if juntos and abs(c["passo"] - juntos[-1]["passo_ult"]) <= 1:
            u = juntos[-1]
            u["soma"] += c["passo"] * c["bons"]
            u["bons"] += c["bons"]
            u["i1"] = c["i1"]
            u["passo_ult"] = c["passo"]
        else:
            juntos.append({"i0": c["i0"], "i1": c["i1"], "soma": c["passo"] * c["bons"], "bons": c["bons"],
                           "passo_ult": c["passo"]})
    out = []
    for u in juntos:
        if u["bons"] < MIN_TRECHO_S * taxa:
            continue
        out.append({"i0": u["i0"], "i1": u["i1"], "atraso": u["soma"] / float(u["bons"]) / taxa,
                    "bons": u["bons"]})
    return juntar_iguais(out, taxa)


def juntar_iguais(trechos, taxa=TAXA):
    """Dois trechos que ficaram vizinhos (o do meio saiu) e com o mesmo atraso: um so."""
    final = []
    for t in trechos:
        if final and abs(t["atraso"] - final[-1]["atraso"]) <= 1.0 / taxa:
            u = final[-1]
            u["atraso"] = (u["atraso"] * u["bons"] + t["atraso"] * t["bons"]) / float(u["bons"] + t["bons"])
            u["bons"] += t["bons"]
            u["i1"] = t["i1"]
        else:
            final.append(dict(t))
    return final


def _em_ordem(A, B, tf):
    """A dublagem do trecho B comeca depois do fim da de A? (com VOLTA_FOLGA_S de folga)"""
    return float(tf[B["i0"]]) - B["atraso"] >= float(tf[A["i1"]]) - A["atraso"] - VOLTA_FOLGA_S


def conferir_ordem(trechos, lf, tf, taxa=TAXA):
    """
    1.8.5: cenas em OUTRA ORDEM. A sequencia principal e a maior (em quadros bons) em que a dublagem so anda para a
    frente; um trecho fora dela e uma cena que mudou de lugar ("movida": True) se a prova for forte (MOVIDA_*) e se a
    dublagem dele nao tocar tambem em outro trecho (um plano repetido, um flashback). Sem prova, o trecho sai: antes
    ele empurrava os seguintes e a dublagem deles se perdia.
    """
    n = len(trechos)
    if n < 2:
        return trechos
    soma, de = [float(t["bons"]) for t in trechos], [-1] * n
    for k in range(n):
        for j in range(k):
            if soma[j] + trechos[k]["bons"] > soma[k] and _em_ordem(trechos[j], trechos[k], tf):
                soma[k], de[k] = soma[j] + trechos[k]["bons"], j
    k, principal = int(np.argmax(soma)), set()
    while k >= 0:
        principal.add(k)
        k = de[k]
    if len(principal) == n:
        return trechos

    def na_dub(t):
        return float(tf[t["i0"]]) - t["atraso"], float(tf[t["i1"]]) - t["atraso"] + 1.0 / taxa
    fica = {k: trechos[k] for k in principal}
    for k in sorted(set(range(n)) - principal, key=lambda i: -trechos[i]["bons"]):
        t = trechos[k]
        vivos = int((~lf[t["i0"]:t["i1"] + 1]).sum())
        u0, u1 = na_dub(t)
        repete = sum(max(0.0, min(u1, b) - max(u0, a)) for a, b in map(na_dub, fica.values()))
        if t["bons"] >= MOVIDA_MIN_S * taxa and t["bons"] >= MOVIDA_DENSIDADE * vivos and repete <= MOVIDA_REPETE * (u1 - u0):
            fica[k] = dict(t, movida=True)
    return juntar_iguais([fica[k] for k in sorted(fica)], taxa)


def _valores(F, lf, gi, Dg, ldg, tau, i0, i1, atraso, taxa):
    """Quanto cada quadro [i0, i1) do filme vale no atraso dado (como no caminho): lisos e sem dublagem, 0."""
    s = _sims(F, gi, Dg, ldg, i0, i1, round(atraso * taxa))
    v = np.where(np.isnan(s), 0.0, np.clip(s - tau, EMISSAO_MIN, 1.0))
    v[lf[i0:i1]] = 0.0
    return v


def emenda(F, lf, tf, gi, Dg, ldg, tau, A, B, taxa=TAXA):
    """
    1.8.5: a emenda entre os trechos A e B: {"t" (o fim de A no filme), "ini" (o comeco de B), "delta", "volta" (a
    dublagem de B vem de antes da de A), "troca_s"}. Alem do BURACO e da troca simples de ponto_da_emenda, uma parte do
    filme entre os dois pode nao ser de NENHUM dos lados: o filme tem uma cena e a dublagem, outra no lugar (edicoes
    diferentes). Ali a dublagem para (vai o audio original); antes, ela seguia tocando por cima da cena errada. So
    com prova: a parte precisa pagar TROCA_ABRE + TROCA_QUADRO por quadro.
    """
    t, delta = ponto_da_emenda(F, lf, tf, gi, Dg, ldg, tau, A, B, taxa)
    volta = not _em_ordem(A, B, tf)
    out = {"t": t, "ini": t if volta else t + max(0.0, delta), "delta": delta, "volta": volta, "troca_s": 0.0}
    i0, i1 = int(A["i1"]), int(B["i0"]) + 1
    n = i1 - i0
    if n <= 1:
        return out
    CA = np.concatenate([[0.0], np.cumsum(_valores(F, lf, gi, Dg, ldg, tau, i0, i1, A["atraso"], taxa))])
    CB = np.concatenate([[0.0], np.cumsum(_valores(F, lf, gi, Dg, ldg, tau, i0, i1, B["atraso"], taxa))])
    nd = 0 if volta else max(0, int(round(delta * taxa)))
    idx = np.arange(n + 1)

    def tempo(k):
        return float(tf[i0 + k]) if k < n else float(tf[i1 - 1]) + 1.0 / taxa
    junto = CA + CB[-1] - CB[np.minimum(idx + nd, n)]           # B logo depois de A (ou do buraco)
    ka = int(np.argmax(junto))
    if volta:                                                    # (ponto_da_emenda conta um buraco que nao existe)
        out["t"] = out["ini"] = tempo(ka)
    if n - 1 - nd < 1:
        return out
    dir_ = CB[-1] - CB[:n] - TROCA_QUADRO * idx[:n]             # o melhor comeco de B a partir de cada quadro
    melhor_dir = np.maximum.accumulate(dir_[::-1])[::-1]
    ate = np.arange(0, n - nd)
    solto = CA[ate] + melhor_dir[ate + nd] + TROCA_QUADRO * (ate + nd) - TROCA_ABRE
    ks = int(np.argmax(solto))
    if solto[ks] <= junto[ka] + 1e-6:
        return out
    kb = ks + nd + int(np.argmax(dir_[ks + nd:]))
    out.update(t=tempo(ks), ini=tempo(kb), troca_s=(kb - ks - nd) / float(taxa))
    return out


def _ponta(F, lf, tf, gi, Dg, ldg, tau, t, comeco, taxa=TAXA):
    """
    1.8.5: ate onde vai, no comeco (ou no fim) do filme, um trecho que mudou de lugar: a dublagem em volta dele e de
    outra cena, entao ele so cobre o que casa.
    """
    if comeco:
        v = _valores(F, lf, gi, Dg, ldg, tau, 0, t["i0"], t["atraso"], taxa)[::-1]
    else:
        v = _valores(F, lf, gi, Dg, ldg, tau, t["i1"] + 1, len(gi), t["atraso"], taxa)
    k = int(np.argmax(np.concatenate([[0.0], np.cumsum(v)])))
    return float(tf[t["i0"] - k]) if comeco else float(tf[t["i1"] + k]) + 1.0 / taxa


def ponto_da_emenda(F, lf, tf, gi, Dg, ldg, tau, A, B, taxa=TAXA):
    """
    O tempo do filme onde o trecho A acaba (o modelo de BURACO quando B tem atraso maior: a dublagem nao tem os
    (B - A) s do filme logo depois da emenda; senao a troca simples). Entre o ultimo quadro bom de A e o primeiro de
    B. Devolve (t_emenda, delta).
    """
    delta = B["atraso"] - A["atraso"]
    i0, i1 = int(A["i1"]), int(B["i0"]) + 1
    if i1 <= i0 + 1:
        return 0.5 * (float(tf[min(i0, len(tf) - 1)]) + float(tf[min(i1, len(tf) - 1)])), delta

    def val(s):
        return np.where(np.isnan(s), 0.0, np.clip(s - tau, EMISSAO_MIN, 1.0))
    sA = val(_sims(F, gi, Dg, ldg, i0, i1, round(A["atraso"] * taxa)))
    sB = val(_sims(F, gi, Dg, ldg, i0, i1, round(B["atraso"] * taxa)))
    liso = lf[i0:i1]
    sA[liso] = 0.0
    sB[liso] = 0.0
    n = i1 - i0
    nd = int(round(delta * taxa))
    CA = np.concatenate([[0.0], np.cumsum(sA)])
    CB = np.concatenate([[0.0], np.cumsum(sB)])
    idx = np.arange(n + 1)
    if nd > 0:
        D = CA + (CB[-1] - CB[np.minimum(idx + nd, n)])
    else:
        D = CA + (CB[-1] - CB)
    k = int(np.argmax(D))
    # o ponto e o COMECO do quadro k (o primeiro que ja nao e de A): cada quadro da grade vale de tf ate tf + 1/taxa
    t = float(tf[i0 + k]) if k < n else float(tf[i1 - 1]) + 1.0 / taxa
    return t, delta


def pedacos_dos_trechos(trechos, cortes, dur_filme, dur_dub_esticada):
    """
    [[ini_filme, fim_filme, ini_dub_esticada]] (como o fim de detectar_atraso.mapa_trechos). 1.8.5: um corte pode dizer
    onde o trecho seguinte comeca ("ini") e se a dublagem volta ali ("volta"); um trecho pode ter "ini_t"/"fim_t" (as
    pontas de uma cena que mudou de lugar).
    """
    pedacos = []
    for k, t in enumerate(trechos):
        d = t["atraso"]
        c = cortes[k - 1] if k else {}
        fi = max(0.0, d, t.get("ini_t", 0.0)) if k == 0 else c.get("ini", c["t"] + max(0.0, c["delta"]))
        ff = cortes[k]["t"] if k < len(cortes) else min(dur_filme, dur_dub_esticada + d, t.get("fim_t", 1e18))
        if pedacos and not c.get("volta"):           # a dublagem so anda para a frente (fora as cenas que mudaram)
            fim_ant = pedacos[-1][2] + (pedacos[-1][1] - pedacos[-1][0])
            if fi - d < fim_ant:
                fi = fim_ant + d
        fi = max(fi, d, 0.0)
        ff = min(ff, dur_dub_esticada + d, dur_filme)
        if ff - fi > 0.02:
            pedacos.append([float(fi), float(ff), float(fi - d)])
    return pedacos


# ----------------------------------------------------------------- atraso fino (todos os quadros)
CORTE_DE_CENA = 0.5        # semelhanca entre quadros vizinhos da grade abaixo disto: corte de cena


def cortes_de_cena(F, lf):
    """Indices i da grade com um corte de cena entre o quadro i e o i+1 (os dois nao lisos)."""
    if len(F) < 2:
        return np.zeros(0, np.int64)
    if F.ndim == 3:
        F = F[:, F.shape[1] // 2]
    adj = np.einsum("ij,ij->i", F[:-1], F[1:])
    return np.nonzero((adj < CORTE_DE_CENA) & ~lf[:-1] & ~lf[1:])[0]


def centros_das_janelas(trechos, tf, cortes=None):
    """
    Os meios das janelas do atraso fino de cada trecho: uma a cada FINO_ESPACO_S (pelo menos uma), no maximo
    FINO_MAX_JANELAS no total (o espaco cresce em filmes longos). Cada uma vai para o CORTE DE CENA do filme mais
    perto (indices da grade, cortes_de_cena), se houver um ate meio espaco dali: num corte a imagem muda de uma vez e
    o encaixe fica no quadro; numa cena parada, quadros vizinhos sao quase iguais e o atraso escorrega.
    """
    durs = [float(tf[t["i1"]] - tf[t["i0"]]) for t in trechos]
    espaco = max(FINO_ESPACO_S, sum(durs) / float(FINO_MAX_JANELAS))
    tc = (tf[cortes] + 0.5 / TAXA) if cortes is not None and len(cortes) else np.zeros(0)
    out = []
    for t, d in zip(trechos, durs):
        if d < FINO_JANELA_S + 1.0:
            out.append([])
            continue
        n = max(1, min(int(d // espaco) + 1, FINO_MAX_JANELAS))
        a0, a1 = float(tf[t["i0"]]) + 0.5 + FINO_JANELA_S / 2, float(tf[t["i1"]]) - 0.5 - FINO_JANELA_S / 2
        alvos = list(np.linspace(a0, a1, n)) if n > 1 else [0.5 * (a0 + a1)]
        dentro = tc[(tc >= a0) & (tc <= a1)]
        escolhidos = []
        for x in alvos:
            if len(dentro):
                c = float(dentro[np.argmin(np.abs(dentro - x))])
                if abs(c - x) <= 0.5 * max(espaco, d / n) and c not in escolhidos:
                    escolhidos.append(c)
                    continue
            escolhidos.append(float(x))
        out.append(sorted(set(escolhidos)))
    return out


def atraso_fino(ffmpeg, filme, pos_f, dub, pos_d, atempo, atraso, centros, dar_f, dar_d, alvo, tau,
                cancelar=None, fracoes=None):
    """
    O atraso de um trecho medido com TODOS os quadros (nao so a grade), em janelas de FINO_JANELA_S s com meio em
    `centros` (tempo do filme): cada quadro da dublagem com o quadro do filme mais perto, deslocando o atraso de
    FINO_PASSO_S em FINO_PASSO_S ate +-FINO_RAIO_S. Devolve [(meio da janela, atraso)] das janelas que provam.
    """
    achados = []
    raio = FINO_RAIO_ANDA_S if fracoes else FINO_RAIO_S          # (o recorte que anda deixa a grade menos certa)
    deltas = np.arange(-raio, raio + FINO_PASSO_S / 2, FINO_PASSO_S)
    for c in centros:
        _cancelou(cancelar)
        t0 = c - FINO_JANELA_S / 2
        try:
            tf, qf = vid.ler_quadros(ffmpeg, filme, pos_f, t0 - raio - 0.2, FINO_JANELA_S + 2 * raio
                                     + 0.4, cancelar)
            u0 = t0 - atraso
            td, qd = vid.ler_quadros(ffmpeg, dub, pos_d, u0 * atempo, FINO_JANELA_S * atempo, cancelar)
        except vid.Cancelado:
            raise Cancelado()
        if len(tf) < 10 or len(td) < 10:
            continue
        Mfs = [(vid.miniaturas(qf, dar_f, alvo, fr), FORA_DO_CENTRO * 2.0 * abs(fr - 0.5)) for fr in fracoes or (0.5,)]
        Md = vid.miniaturas(qd, dar_d, alvo)
        x = td / atempo
        passo_f = float(np.median(np.diff(tf)))
        pont = np.empty(len(deltas))
        for k, dd in enumerate(deltas):              # (com o recorte que anda, a melhor posicao de cada quadro: a
            s = np.max([vid.semelhanca_perto(tf, Mf, x + atraso + dd, Md, 0.55 * passo_f) - desc     # janela tem um
                        for Mf, desc in Mfs], axis=0)                                # corte de cena, que marca o tempo)
            pont[k] = float(np.mean(s))
        k = int(np.argmax(pont))
        if pont[k] < tau + 0.05 or k in (0, len(deltas) - 1):
            continue
        quase = np.nonzero(pont >= pont[k] - 0.002)[0]
        achados.append((float(c), atraso + float(np.mean(deltas[quase]))))
    return achados


def velocidade_fina(janelas, a):
    """
    A velocidade afinada pelas janelas do atraso fino [(trecho, t, atraso)]: com a velocidade um pouco errada, o
    atraso medido anda dentro de cada trecho (inclinacao s = 1 - a_certa / a). A inclinacao comum (minimos quadrados,
    cada trecho com o seu nivel, sem as janelas muito fora) corrige a, mas SO se explicar as medidas bem melhor
    (VEL_FINA_GANHO) do que um degrau dentro de cada trecho: uma diferenca de edicao de um quadro no meio de um trecho
    (que a grade nao separa) tambem faz o atraso "andar", e nao e velocidade. Os atrasos vao para a velocidade nova
    (a mediana de cada trecho). Devolve (a, {trecho: atraso}, s) ou None.
    """
    por = {}
    for k, t, d in janelas:
        por.setdefault(k, []).append((t, d))
    grupos_ = [np.array(sorted(v)) for v in por.values() if len(v) >= 3]
    if not grupos_ or sum(len(g) for g in grupos_) < 6:
        return None

    def reta(gs):
        sxy = sxx = 0.0
        for g in gs:
            t, d = g[:, 0] - g[:, 0].mean(), g[:, 1] - g[:, 1].mean()
            sxy += float((t * d).sum())
            sxx += float((t * t).sum())
        return sxy / sxx if sxx > 0 else 0.0

    def resid_reta(gs, s_):
        return np.concatenate([(g[:, 1] - s_ * g[:, 0]) - np.mean(g[:, 1] - s_ * g[:, 0]) for g in gs])

    s = reta(grupos_)
    for _ in range(2):                              # tira as janelas muito fora (um encaixe errado)
        r = resid_reta(grupos_, s)
        lim = max(0.015, 3.0 * float(np.median(np.abs(r))))
        novos, k = [], 0
        for g in grupos_:
            m = np.abs(r[k:k + len(g)]) <= lim
            k += len(g)
            if m.sum() >= 3:
                novos.append(g[m])
        if not novos:
            return None
        grupos_ = novos
        s = reta(grupos_)
    if abs(s) < 2e-6 or abs(s) > 0.02:
        return None
    ss_reta = float((resid_reta(grupos_, s) ** 2).sum())
    ss_degrau = 0.0                                 # sem inclinacao, o melhor degrau de cada trecho
    for g in grupos_:
        d = g[:, 1]
        melhor = float(((d - d.mean()) ** 2).sum())
        for c in range(2, len(d) - 1):
            melhor = min(melhor, float(((d[:c] - d[:c].mean()) ** 2).sum() + ((d[c:] - d[c:].mean()) ** 2).sum()))
        ss_degrau += melhor
    if ss_reta > VEL_FINA_GANHO * ss_degrau:
        return None
    a_nova = a * (1.0 - s)
    niveis = {k: float(np.median([(d - s * t) / (1.0 - s) for t, d in v])) for k, v in por.items()}
    return a_nova, niveis, s


# ----------------------------------------------------------------- tudo junto
class Imagens:
    """Os dois videos lidos e prontos para comparar (o recorte escolhido, a velocidade, tau, a grade da dublagem)."""

    def __init__(self, tf, F, lf, td, D, ld, alvo, recorte, a, tau, dar_f, dar_d):
        self.tf, self.F, self.lf, self.td, self.D, self.ld = tf, F, lf, td, D, ld
        self.alvo, self.recorte, self.a, self.tau = alvo, recorte, a, tau
        self.dar_f, self.dar_d = dar_f, dar_d
        self.gi = np.rint(tf * TAXA).astype(np.int64)
        j = _grade_da_dub(td, a, TAXA)
        self.Dg = np.where((j >= 0)[:, None], D[np.maximum(j, 0)], 0.0).astype(np.float32)
        self.ldg = (j < 0) | ld[np.maximum(j, 0)]


def preparar(ffmpeg, filme, pos_f, dub, pos_d, dur_f, dur_d, dar_f, dar_d, atempo_dica=None, cache_dir=None,
             cancelar=None, msg=None, prog=None):
    """
    Le os dois videos (cache), escolhe o recorte (proporcoes diferentes), mede a velocidade e tau pelas amostras.
    Devolve (Imagens, grupos) ou levanta SemImagem.
    """
    msg = msg or (lambda m: None)
    prog = prog or (lambda f: None)
    msg(tr("Lendo a imagem do filme (só na primeira vez; depois fica guardada)..."))
    tf, qf = ler_video(ffmpeg, filme, pos_f, dur_f, TAXA, cache_dir, cancelar, lambda f: prog(0.45 * f))
    msg(tr("Lendo a imagem da fonte da dublagem..."))
    td, qd = ler_video(ffmpeg, dub, pos_d, dur_d, TAXA, cache_dir, cancelar, lambda f: prog(0.45 + 0.2 * f))
    asp_f, asp_d = aspecto(qf, dar_f), aspecto(qd, dar_d)
    hip = [(nome, alvo, None) for nome, alvo in vid.hipoteses_de_recorte(asp_f, asp_d)]
    if len(hip) > 1 and asp_f > asp_d:
        # 1.8.5: num pan&scan o recorte pode seguir a cena (a esquerda, no meio, a direita): o filme em varias posicoes
        hip.append(("pan_scan", min(asp_f, asp_d), FRACOES))
    melhor = None
    for nome, alvo, fracoes in hip:
        _cancelou(cancelar)
        F, df = assinaturas(qf, dar_f, alvo, fracoes=fracoes)
        D, dd = assinaturas(qd, dar_d, alvo)
        lf, ld = df < LISO, dd < LISO
        t1, t2, s1, s2 = amostras(F, lf, tf, D, ld, td, cancelar=cancelar,
                                  prog=lambda f: prog(0.65 + 0.1 * f / len(hip)))
        a = velocidade(t1, t2, atempo_dica)
        if a is None:
            continue
        gs = grupos(t1, t2, a)
        n = sum(g["n"] for g in gs)
        # (o recorte que anda so entra se casar claramente mais: com a camera andando, ele tambem imita outro atraso)
        if melhor is None or n > melhor[0] * (RECORTE_ANDA_GANHO if fracoes else 1.0):
            melhor = (n, nome, alvo, F, lf, D, ld, a, gs, t1, t2, s1)
    if melhor is None or melhor[0] < 2 * GRUPO_MIN:
        raise SemImagem(tr("As imagens do filme e da fonte da dublagem não casam (vídeos diferentes demais)."))
    n, nome, alvo, F, lf, D, ld, a, gs, t1, t2, s1 = melhor
    # tau: entre o que casa (a semelhanca das amostras dos grupos) e o que nao casa (quadros a 20 s dali)
    idx = np.concatenate([g["idx"] for g in gs])
    casa = float(np.median(s1[idx]))
    rs = np.random.RandomState(1)
    ii = np.clip(np.searchsorted(tf, t1[idx]), 0, len(tf) - 1)
    jj = np.clip(np.searchsorted(td, t2[idx] + rs.choice([-1, 1], len(idx)) * rs.uniform(15, 40, len(idx))), 0,
                 len(td) - 1)
    nao = float(np.median(semelhanca_par(F[ii], D[jj])))
    tau = float(np.clip(0.5 * (casa + nao), TAU_MIN, TAU_MAX))
    if casa - nao < 0.2:
        raise SemImagem(tr("As imagens do filme e da fonte da dublagem são parecidas demais em todo lugar para "
                           "comparar."))
    if nome != "igual":
        msg(tr("   proporções diferentes: a imagem é comparada como %s.") %
            (tr("pan&scan (um pedaço da imagem mais larga)") if nome == "pan_scan" else
             tr("open matte (sem o alto e o baixo da imagem mais alta)")))
        if F.ndim == 3:
            msg(tr("   o recorte é procurado em %d posições, da esquerda à direita (num pan&scan ele segue a cena).")
                % F.shape[1])
    msg(tr("   velocidade pela imagem: x%.5f; %d grupo(s) de atraso; semelhança dos quadros que casam %.2f (os que "
           "não casam: %.2f).") % (a, len(gs), casa, nao))
    prog(0.78)
    return Imagens(tf, F, lf, td, D, ld, alvo, nome, a, tau, dar_f, dar_d), gs


def mapa(ffmpeg, filme, pos_f, dub, pos_d, dur_f, dur_d, dar_f=None, dar_d=None, atempo_dica=None, cache_dir=None,
         cancelar=None, msg=None, prog=None, fino=True):
    """
    O mapa por trechos pela imagem. Devolve dict: pedacos [[ini_filme, fim_filme, ini_dub(tempo original)]],
    atempo, trechos [{"ini", "fim", "atraso", "boas"}], cobertura (fracao dos quadros nao lisos do filme com a
    imagem da dublagem), recorte, tau, imagens (Imagens, para pontuar outros mapas). Levanta SemImagem.
    """
    msg = msg or (lambda m: None)
    prog = prog or (lambda f: None)
    im, gs = preparar(ffmpeg, filme, pos_f, dub, pos_d, dur_f, dur_d, dar_f, dar_d, atempo_dica, cache_dir,
                      cancelar, msg, prog)
    principal = max(gs, key=lambda g: g["n"])["atraso"]
    L, vivo = colunas([g["atraso"] for g in gs], principal)
    msg(tr("Procurando cada quadro do filme na dublagem (%d quadros × %d atrasos)...") % (len(im.gi), int(vivo.sum())))
    js = caminho(im.F, im.lf, im.gi, im.Dg, im.ldg, L, vivo, im.tau, cancelar, lambda f: prog(0.78 + 0.14 * f))
    trechos = trechos_do_caminho(js, L, im.F, im.lf, im.gi, im.Dg, im.ldg, im.tau)
    trechos = conferir_ordem(trechos, im.lf, im.tf)
    if not trechos:
        raise SemImagem(tr("Nenhum trecho da imagem da dublagem foi achado no filme."))
    # atraso de cada trecho com todos os quadros
    if fino:
        janelas = []
        centros = centros_das_janelas(trechos, im.tf, cortes_de_cena(im.F, im.lf))
        for n, t in enumerate(trechos):
            _cancelou(cancelar)
            prog(0.92 + 0.05 * n / len(trechos))
            ach = atraso_fino(ffmpeg, filme, pos_f, dub, pos_d, im.a, t["atraso"], centros[n], im.dar_f, im.dar_d,
                              im.alvo, im.tau, cancelar, FRACOES if im.F.ndim == 3 else None)
            janelas += [(n, tc, d) for tc, d in ach]
            if ach:
                t["atraso"] = float(np.median([d for _, d in ach]))
        vf = velocidade_fina(janelas, im.a)
        if vf is not None:
            a_nova, niveis, incl = vf
            msg(tr("   velocidade afinada nos quadros: x%.6f -> x%.6f.") % (im.a, a_nova))
            im.a = a_nova
            for n, t in enumerate(trechos):
                if n in niveis:
                    t["atraso"] = niveis[n]
                else:                                    # sem janela: o atraso da grade, no meio do trecho
                    tc = 0.5 * (float(im.tf[t["i0"]]) + float(im.tf[t["i1"]]))
                    t["atraso"] = (t["atraso"] - incl * tc) / (1.0 - incl)
    cortes = [emenda(im.F, im.lf, im.tf, im.gi, im.Dg, im.ldg, im.tau, A, B) for A, B in zip(trechos, trechos[1:])]
    for t, comeco in ((trechos[0], True), (trechos[-1], False)):
        if t.get("movida"):
            t["ini_t" if comeco else "fim_t"] = _ponta(im.F, im.lf, im.tf, im.gi, im.Dg, im.ldg, im.tau, t, comeco)
    dur_d_est = float(dur_d) / im.a
    ped = pedacos_dos_trechos(trechos, cortes, float(dur_f), dur_d_est)
    if not ped:
        raise SemImagem(tr("Nenhum trecho da imagem da dublagem foi achado no filme."))
    pedacos = [[round(fi, 4), round(ff, 4), round(ui * im.a, 4)] for fi, ff, ui in ped]
    bons = ~im.lf
    casados = int(sum(t["bons"] for t in trechos))
    cobertura = casados / float(max(1, int(bons.sum())))
    prog(1.0)
    return {"pedacos": pedacos, "atempo": float(im.a), "cobertura": float(cobertura), "recorte": im.recorte,
            "tau": im.tau, "imagens": im, "movidas": sum(1 for t in trechos if t.get("movida")),
            "trocadas": sum(1 for c in cortes if c["troca_s"] > 0),
            "trechos": [{"ini": float(im.tf[t["i0"]]), "fim": float(im.tf[t["i1"]]), "atraso": float(t["atraso"]),
                         "boas": int(t["bons"])} for t in trechos]}


def pontuar(im, pedacos, atempo):
    """
    Quanto a imagem apoia um mapa [[ini_filme, fim_filme, ini_dub]]: soma de (semelhanca - tau) dos quadros do filme
    na grade (lisos e fora dos pedacos: 0). Serve para comparar o mapa pelo som com o pela imagem: a mesma conta do
    caminho, sem os custos dos cortes.
    """
    tot = 0.0
    at = float(atempo or 1.0)
    for fi, ff, di in pedacos:
        i0, i1 = np.searchsorted(im.tf, [fi, ff])
        if i1 <= i0:
            continue
        t = im.tf[i0:i1]
        td = di + (t - fi) * at                            # tempo original da dublagem
        k = np.rint(td / im.a * TAXA).astype(np.int64)
        ok = (k >= 0) & (k < len(im.Dg))
        if not ok.any():
            continue
        s = semelhanca_par(im.F[i0:i1][ok], im.Dg[k[ok]])
        v = np.clip(s - im.tau, EMISSAO_MIN, 1.0)
        v[im.lf[i0:i1][ok] | im.ldg[k[ok]]] = 0.0
        tot += float(v.sum())
    return tot
