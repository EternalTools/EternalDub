# SPDX-License-Identifier: MIT
"""
1.8.4: a sincronia por trechos PELA IMAGEM (EternalDub_imagem; issue #1: um DVD com cenas extras e a dublagem de um
VHS sem elas). Unitarios com assinaturas sinteticas (sem FFmpeg) e, com FFmpeg, um filme 16:9 a 24 quadros/s com uma
cena extra de 20 s e outra de 3 s, contra a fonte da dublagem em 4:3 (pan&scan), 29,97 quadros/s, 0,3% mais lenta,
mais borrada e com outra cor. No fim, o mapear() do nucleo com a dublagem em OUTRO idioma: so a trilha em comum.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import EternalDub_imagem as im      # noqa: E402

TAXA = im.TAXA


def _unitarios(n, semente=4):
    rs = np.random.RandomState(semente)
    F = rs.randn(n, 192).astype(np.float32)
    return F / np.linalg.norm(F, axis=1, keepdims=True)


def _rodar(F, D, a=1.0, lf=None, ld=None, tau=0.5):
    tf = np.arange(len(F)) / TAXA
    td = np.arange(len(D)) / TAXA * a
    lf = np.zeros(len(F), bool) if lf is None else lf
    ld = np.zeros(len(D), bool) if ld is None else ld
    t1, t2, s1, s2 = im.amostras(F, lf, tf, D, ld, td)
    a_med = im.velocidade(t1, t2)
    x = im.Imagens(tf, F, lf, td, D, ld, None, "igual", a_med, tau, None, None)
    gs = im.grupos(t1, t2, a_med)
    L, vivo = im.colunas([g["atraso"] for g in gs], max(gs, key=lambda g: g["n"])["atraso"])
    js = im.caminho(x.F, x.lf, x.gi, x.Dg, x.ldg, L, vivo, x.tau)
    trechos = im.trechos_do_caminho(js, L, x.F, x.lf, x.gi, x.Dg, x.ldg, x.tau)
    return x, a_med, trechos


class TestCaminho(unittest.TestCase):
    def test_cena_extra_no_filme(self):
        F = _unitarios(600)
        D = np.concatenate([F[:200], F[280:]])                  # o filme tem 20 s (50 s a 70 s) que a dublagem nao tem
        x, a, tr = _rodar(F, D)
        self.assertAlmostEqual(a, 1.0, places=3)
        self.assertEqual([round(t["atraso"], 2) for t in tr], [0.0, 20.0])
        t, delta = im.ponto_da_emenda(x.F, x.lf, x.tf, x.gi, x.Dg, x.ldg, x.tau, tr[0], tr[1])
        self.assertAlmostEqual(t, 50.0, places=6)
        self.assertAlmostEqual(delta, 20.0, places=6)
        ped = im.pedacos_dos_trechos(tr, [{"t": t, "delta": delta}], 150.0, len(D) / TAXA)
        self.assertEqual([[round(v, 3) for v in p] for p in ped], [[0.0, 50.0, 0.0], [70.0, 150.0, 50.0]])

    def test_material_que_so_a_dublagem_tem(self):
        F = _unitarios(600)
        extra = _unitarios(40, semente=9)                       # 10 s que o filme nao tem (um logotipo, outra cena)
        D = np.concatenate([F[:300], extra, F[300:]])
        x, a, tr = _rodar(F, D)
        self.assertEqual([round(t["atraso"], 2) for t in tr], [0.0, -10.0])
        t, delta = im.ponto_da_emenda(x.F, x.lf, x.tf, x.gi, x.Dg, x.ldg, x.tau, tr[0], tr[1])
        self.assertAlmostEqual(t, 75.0, places=6)
        ped = im.pedacos_dos_trechos(tr, [{"t": t, "delta": delta}], 150.0, len(D) / TAXA)
        self.assertEqual([[round(v, 3) for v in p] for p in ped], [[0.0, 75.0, 0.0], [75.0, 150.0, 85.0]])

    def test_tela_preta_nao_quebra_o_trecho(self):
        F = _unitarios(600)
        lf = np.zeros(600, bool)
        lf[250:290] = True                                      # 10 s de tela preta no meio (os dois tem)
        D = F.copy()
        ld = lf.copy()
        x, a, tr = _rodar(F, D, lf=lf, ld=ld)
        self.assertEqual(len(tr), 1)
        self.assertEqual(round(tr[0]["atraso"], 2), 0.0)

    def test_velocidade_e_varios_trechos(self):
        # dublagem 0,3% mais lenta (o tempo dela anda 1,003 x o do filme), tres cenas extras
        rs = np.random.RandomState(2)
        t1 = np.sort(rs.uniform(0, 3000, 600))
        extras = [(500.0, 545.0), (1200.0, 1212.5), (2000.0, 2090.0)]
        tira = np.array([sum(min(max(t - a0, 0), a1 - a0) for a0, a1 in extras) for t in t1])
        fora = np.array([any(a0 <= t < a1 for a0, a1 in extras) for t in t1])
        t1 = t1[~fora]
        t2 = (t1 - tira[~fora] + 4.0) * 1.003
        a = im.velocidade(t1, t2 + rs.normal(0, 0.03, len(t2)))
        self.assertAlmostEqual(a, 1.003, places=4)
        gs = im.grupos(t1, t2, a)
        self.assertEqual(len(gs), 4)

    def test_pontuar_prefere_o_mapa_certo(self):
        F = _unitarios(600)
        D = np.concatenate([F[:200], F[280:]])
        x, a, tr = _rodar(F, D)
        certo = [[0.0, 50.0, 0.0], [70.0, 150.0, 50.0]]
        errado = [[0.0, 130.0, 0.0]]                             # a dublagem seguindo por cima da cena extra
        self.assertGreater(im.pontuar(x, certo, 1.0), im.pontuar(x, errado, 1.0) + im.VANTAGEM_MIN)


# ----------------------------------------------------------------- com FFmpeg: videos de verdade
def _textura(k):
    rs = np.random.RandomState(1000 + k)
    base = rs.randint(10, 245, (9, 16)).astype(np.float32)
    return np.kron(base, np.ones((12, 12), np.float32))          # 108 x 192


DUR = 150.0
EXTRAS = [(50.0, 70.0), (100.0, 103.0)]
VEL = 1.003


def _plano(t):
    """O filme muda de plano a cada 1,5 a 4,5 s (sempre o mesmo sorteio)."""
    rs = np.random.RandomState(77)
    ini, k = 0.0, 0
    while True:
        d = rs.uniform(1.5, 4.5)
        if t < ini + d:
            return k, t - ini
        ini += d
        k += 1


def quadro_filme(t):
    """96 x 54 (16:9) do filme no tempo t: a textura do plano andando para o lado."""
    k, u = _plano(t)
    tex = _textura(k)
    x = int(u * 14) % 96
    return tex[:, x:x + 96][::2, :][:54]


def kept():
    bord = [0.0] + [x for e in EXTRAS for x in e] + [DUR]
    out, c = [], 2.0
    for a0, a1 in zip(bord[::2], bord[1::2]):
        out.append((a0, a1, c))
        c += a1 - a0
    return out


def tempo_do_filme(c):
    for a0, a1, c0 in kept():
        if c0 <= c < c0 + (a1 - a0):
            return a0 + c - c0
    return None


def quadro_dub(t):
    """64 x 48 (4:3, pan&scan) da fonte da dublagem no tempo t (dela): mais borrada, mais clara, 0,3% mais lenta."""
    f = tempo_do_filme(t / VEL)
    if f is None:
        return np.full((48, 64), 30.0, np.float32)
    q = quadro_filme(f)[:, 12:84]                                # o meio do 16:9 (72 x 54)
    yi, xi = np.linspace(0, 53, 48).astype(int), np.linspace(0, 71, 64).astype(int)
    q = q[yi][:, xi]
    q = 0.25 * (np.roll(q, 1, 0) + np.roll(q, -1, 0) + np.roll(q, 1, 1) + np.roll(q, -1, 1))
    return q * 0.9 + 25.0


def gravar(caminho, W, H, fps, n, fonte, wav=None):
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", "%dx%d" % (W, H), "-r", fps,
           "-i", "pipe:0"]
    if wav:
        cmd += ["-i", wav, "-map", "0:v", "-map", "1:a", "-c:a", "flac", "-shortest"]
    cmd += ["-c:v", "ffv1", caminho]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(n):
        p.stdin.write(np.clip(fonte(i), 0, 255).astype(np.uint8).tobytes())
    p.stdin.close()
    assert p.wait() == 0


def verdade(t):
    """O tempo ORIGINAL da dublagem para o tempo t do filme (None nas cenas extras)."""
    for a0, a1, c0 in kept():
        if a0 <= t < a1:
            return (c0 + t - a0) * VEL
    return None


def erros(pedacos, atempo):
    E, extras_ok, extras_mal = [], 0, 0
    for t in np.arange(2.0, DUR - 2.0, 0.25):
        em = next((p[2] + (t - p[0]) * atempo for p in pedacos if p[0] <= t < p[1]), None)
        v = verdade(t)
        if v is None:
            if any(a0 + 0.3 <= t < a1 - 0.3 for a0, a1 in EXTRAS):
                extras_ok += em is None
                extras_mal += em is not None
            continue
        if any(abs(t - a) < 0.3 for e in EXTRAS for a in e):
            continue
        E.append(abs(em - v) if em is not None else 99.0)
    return np.array(E), extras_ok, extras_mal


SR_T = 16000


def _sons():
    """O som do filme (trilha + falas) e o da dublagem em OUTRO idioma (a mesma trilha, outras falas), cortado como
    a imagem dela e 0,3% mais lento."""
    import sinais
    trilha = sinais.musica(DUR, sr=SR_T, semente=3).mean(axis=1)
    fala_a = sinais.fala_sintetica(DUR, sr=SR_T, semente=5)
    fala_b = sinais.fala_sintetica(DUR, sr=SR_T, semente=21, f0=(190.0, 280.0))
    filme = 0.5 * trilha + 0.8 * fala_a
    dub_cheia = 0.5 * trilha + 0.8 * fala_b
    partes = [np.zeros(int(2.0 * SR_T))] + [dub_cheia[int(a0 * SR_T):int(a1 * SR_T)] for a0, a1, _ in kept()]
    cat = np.concatenate(partes)
    n = int(len(cat) * VEL)
    dub = np.interp(np.arange(n) / VEL, np.arange(len(cat)), cat)
    k = 0.3 / max(np.abs(filme).max(), np.abs(dub).max())
    return filme * k, dub * k


@unittest.skipUnless(shutil.which("ffmpeg"), "precisa do FFmpeg")
class TestVideosDeVerdade(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import sinais
        cls.pasta = p = tempfile.mkdtemp(prefix="eternaldub_imagem_")
        cls.filme = os.path.join(p, "dvd.mkv")
        cls.dub = os.path.join(p, "vhs.mkv")
        som_f, som_d = _sons()
        sinais.gravar_wav(os.path.join(p, "f.wav"), som_f, SR_T)
        sinais.gravar_wav(os.path.join(p, "d.wav"), som_d, SR_T)
        gravar(cls.filme, 96, 54, "24000/1001", int(DUR * 24000 / 1001), lambda i: quadro_filme(i * 1001 / 24000.0),
               os.path.join(p, "f.wav"))
        dur_dub = (DUR - sum(b - a for a, b in EXTRAS) + 2.0) * VEL
        gravar(cls.dub, 64, 48, "30000/1001", int(dur_dub * 30000 / 1001), lambda i: quadro_dub(i * 1001 / 30000.0),
               os.path.join(p, "d.wav"))
        cls.dur_dub = dur_dub

    def test_mapear_do_nucleo_escolhe_a_imagem(self):
        """Dublagem em outro idioma: so a trilha em comum. O mapa pela imagem ganha e as cenas extras ficam sem ela."""
        import EternalDub_core as core
        core.achar_ferramentas().aplicar()
        log = []
        m = core.mapear(self.filme, 0, self.dub, 0, 1.0, None, None, msg=log.append, fluxo_da_faixa="dublagem")
        self.assertEqual((m.get("imagem") or {}).get("escolha"), "imagem", "\n".join(log))
        E, ok, mal = erros(m["pedacos"], m["atempo"])
        self.assertEqual(mal, 0, m["pedacos"])
        self.assertLess(float(np.median(E)), 0.045, m["pedacos"])
        self.assertEqual(len(m["cortes"]), 2)
        self.assertTrue(all(c["silencio"] > 2.5 for c in m["cortes"]), m["cortes"])
        # sem a imagem (o menu desligado), fica so o som: o resultado nao leva "imagem"
        try:
            m2 = core.mapear(self.filme, 0, self.dub, 0, 1.0, None, None, fluxo_da_faixa="dublagem", imagem=False)
        except RuntimeError:
            m2 = {}
        self.assertNotIn("imagem", m2)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.pasta, ignore_errors=True)

    def test_mapa_pela_imagem(self):
        cache = os.path.join(self.pasta, "cache")
        m = im.mapa("ffmpeg", self.filme, 0, self.dub, 0, DUR, self.dur_dub, 16 / 9.0, 4 / 3.0, None, cache)
        self.assertEqual(m["recorte"], "pan_scan")
        self.assertAlmostEqual(m["atempo"], VEL, delta=1e-3)     # (150 s: a grade de 0,25 s limita)
        E, ok, mal = erros(m["pedacos"], m["atempo"])
        self.assertEqual(mal, 0, m["pedacos"])
        self.assertGreater(ok, 70)
        self.assertLess(float(np.median(E)), 0.045, m["pedacos"])       # (o atraso fino: no quadro)
        self.assertLess(float(E.max()), 0.30, m["pedacos"])
        self.assertTrue(any(f.endswith(".img.npz") for f in os.listdir(cache)))      # (a imagem ficou guardada)
        m2 = im.mapa("ffmpeg", self.filme, 0, self.dub, 0, DUR, self.dur_dub, 16 / 9.0, 4 / 3.0, None, cache)
        self.assertEqual(m2["pedacos"], m["pedacos"])

    def test_video_que_nao_tem_nada_a_ver(self):
        outro = os.path.join(self.pasta, "outro.mkv")
        rs = np.random.RandomState(5)
        gravar(outro, 64, 48, "25", int(60 * 25), lambda i: np.kron(rs.randint(0, 255, (6, 8)), np.ones((8, 8))))
        with self.assertRaises(im.SemImagem):
            im.mapa("ffmpeg", self.filme, 0, outro, 0, DUR, 60.0, 16 / 9.0, 4 / 3.0, None, None)


if __name__ == "__main__":
    unittest.main()
