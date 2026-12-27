# SPDX-License-Identifier: MIT
"""
1.8.3: o feedback do BusterD (LD -> Blu-ray no mesmo idioma: "drift em partes").

  * o mapa de uma dublagem afinado pela FORMA DE ONDA (alinhamento.afinar_mapa_pela_onda): uma diferenca de edicao
    de 1 quadro (41,7 ms), que o mapa por trechos juntava (ele junta ate 80 ms), vira uma emenda no ponto exato, e o
    atraso de cada trecho fica abaixo de 1 ms; uma fita oscilando (VHS) NAO vira emendas; um som que nao e o mesmo
    nao muda nada;
  * o caminho do fluxo Musica num video longo (so a faixa de atrasos em volta do global) da o MESMO caminho que a
    tabela inteira;
  * o video de referencia com proporcoes diferentes (16:9 x 4:3): as hipoteses de recorte centrado.
Tudo so com numpy (roda tambem no teste do Windows).
"""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import sinais                               # noqa: E402
import detectar_atraso as da                # noqa: E402
import EternalDub_alinhamento as al         # noqa: E402
import EternalDub_video as vid              # noqa: E402

SR = 8000
QUADRO = 1 / 23.976


def _filme(dur, semente=5):
    """Falas (duas vozes se alternando) + musica 10 dB abaixo, mono a 8 kHz."""
    rs = np.random.RandomState(semente)
    n = int(dur * SR)
    a = sinais.fala_sintetica(dur, sr=SR, semente=semente, f0=(110.0, 180.0))
    b = sinais.fala_sintetica(dur, sr=SR, semente=semente + 3, f0=(190.0, 280.0))
    y, t, quem = np.zeros(n), 0.0, 0
    while t < dur - 1:
        d = rs.uniform(2.0, 6.0)
        i0, i1 = int(t * SR), min(n, int((t + d) * SR))
        y[i0:i1] += (a if quem == 0 else b)[i0:i1]
        quem ^= 1
        t += d + rs.uniform(0.5, 3.0)
    m = sinais.musica(dur, sr=SR, semente=semente + 1).mean(axis=1)[:n]
    voz = float(np.sqrt(np.mean(y[np.abs(y) > 1e-4] ** 2)))
    x = y + m / float(np.sqrt(np.mean(m ** 2))) * voz * 10 ** (-10 / 20.0)
    return (0.3 * x / np.abs(x).max()).astype(np.float32)


def _ruido(x, db=-35.0, semente=1):
    rs = np.random.RandomState(semente)
    return (x + float(np.sqrt(np.mean(x ** 2))) * 10 ** (db / 20.0) * rs.randn(len(x))).astype(np.float32)


def _erro_ms(pedacos, verdade, t0, t1, atempo=1.0):
    """Maior |erro| (ms) do mapa contra a verdade (t_filme -> t_dub) em [t0, t1), longe das emendas (0,3 s)."""
    pior = 0.0
    for t in np.arange(t0, t1, 0.5):
        v = verdade(t)
        if v is None:
            continue
        for p in pedacos:
            if p[0] + 0.3 <= t < p[1] - 0.3:
                pior = max(pior, abs(1000.0 * (p[2] + (t - p[0]) * atempo - v)))
                break
    return pior


class TestAfinarPelaOnda(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.DUR = 180.0
        cls.filme = _filme(cls.DUR)

    def test_um_quadro_a_menos_vira_emenda_exata(self):
        # a dublagem (mesmo idioma, de outra copia) comeca 2 s antes e nao tem 1 quadro do filme aos 60 s
        f, Q = self.filme, QUADRO
        corte = int(60.0 * SR)
        sem = int(round(Q * SR))
        dub = _ruido(np.concatenate([np.zeros(2 * SR, np.float32) + 0.0, f[:corte], f[corte + sem:]]))

        def verdade(t):                          # t do filme -> t da dublagem
            if t < 60.0:
                return t + 2.0
            if t >= 60.0 + Q:
                return t + 2.0 - Q
            return None
        # o mapa por trechos, como ele sai: um trecho so, com o meio-termo (~21 ms errado dos dois lados)
        mapa = [[0.0, self.DUR - 1.0, 2.0 - Q / 2.0]]
        self.assertGreater(_erro_ms(mapa, verdade, 1, self.DUR - 2), 15.0)
        novos, rel = al.afinar_mapa_pela_onda(f, dub, mapa, 1.0, SR)
        self.assertEqual(len(rel["degraus"]), 1, rel)
        self.assertAlmostEqual(rel["degraus"][0]["delta_ms"], -1000.0 * Q, delta=0.5)
        self.assertAlmostEqual(rel["degraus"][0]["t"], 60.0, delta=0.05)
        self.assertEqual(len(novos), 2, novos)
        self.assertLess(_erro_ms(novos, verdade, 1, self.DUR - 2), 1.0)
        # o buraco no filme tem o tamanho do quadro que a dublagem nao tem
        self.assertAlmostEqual(novos[1][0] - novos[0][1], Q, delta=0.002)

    def test_velocidade_diferente_tambem(self):
        # 0,1% mais lenta (24 x 23,976): a janela da dublagem e reamostrada na conta
        f = self.filme
        vel = 1.001
        n = int(len(f) * vel)
        dub = _ruido(np.interp(np.arange(n) / vel, np.arange(len(f)), f).astype(np.float32), semente=3)
        verdade = lambda t: t * vel                                       # noqa: E731
        mapa = [[0.0, self.DUR - 1.0, 0.012]]                             # 12 ms fora (o mapa em quadros de 20 ms)
        novos, rel = al.afinar_mapa_pela_onda(f, dub, mapa, vel, SR)
        self.assertEqual(rel["degraus"], [])
        self.assertLess(_erro_ms(novos, verdade, 1, self.DUR - 2, vel), 1.0)

    def test_velocidade_fina(self):
        # o mapa saiu com a velocidade 20 ppm fora (uma rampa de 3,6 ms em 3 min): a onda acha a rampa, corrige a
        # velocidade e mede tudo de novo
        f = self.filme
        vel = 1.001
        n = int(len(f) * vel)
        dub = _ruido(np.interp(np.arange(n) / vel, np.arange(len(f)), f).astype(np.float32), semente=4)
        verdade = lambda t: t * vel                                       # noqa: E731
        mapa = [[0.0, self.DUR - 1.0, 0.0]]
        self.assertGreater(_erro_ms(mapa, verdade, 1, self.DUR - 2, vel * (1 + 20e-6)), 1.5)
        novos, rel = al.afinar_mapa_pela_onda(f, dub, mapa, vel * (1 + 20e-6), SR)
        self.assertAlmostEqual(rel["atempo"], vel, delta=vel * 2e-6)
        self.assertLess(_erro_ms(novos, verdade, 1, self.DUR - 2, rel["atempo"]), 0.5)

    def test_fita_oscilando_nao_vira_emenda(self):
        # VHS: a velocidade escorrega devagar (+-25 ms): nada de degraus (o atraso de cada trecho e a mediana)
        f = self.filme
        w = sinais.deriva_vhs(25.0, 3)
        tc = np.arange(int(len(f) + 2 * SR)) / float(SR)
        pos = tc - 1.0 - w(tc)
        ok = (pos >= 0) & (pos < len(f) / float(SR) - 0.01)
        dub = np.zeros(len(tc), np.float32)
        dub[ok] = np.interp(pos[ok] * SR, np.arange(len(f)), f)
        novos, rel = al.afinar_mapa_pela_onda(f, _ruido(dub, -30.0), [[0.0, self.DUR - 1.0, 1.0]], 1.0, SR)
        self.assertEqual(rel["degraus"], [], rel["degraus"])
        self.assertEqual(len(novos), 1)
        self.assertEqual(rel["atempo"], 1.0)                              # e nenhuma "velocidade" inventada

    def test_som_diferente_nao_muda_nada(self):
        outro = _filme(self.DUR, semente=21)
        mapa = [[0.0, self.DUR - 1.0, 0.5]]
        novos, rel = al.afinar_mapa_pela_onda(self.filme, outro, mapa, 1.0, SR)
        self.assertEqual(novos, mapa)
        self.assertFalse(rel["aplicado"])

    def test_niveis_exigem_salto_firme(self):
        t = np.arange(30) * 2.0
        degrau = [(x, 0.010 if x < 30 else -0.030) for x in t]        # um salto de 40 ms, firme dos dois lados
        rampa = [(x, 0.0005 * x) for x in t]                          # escorrega 30 ms em 60 s, devagar
        self.assertEqual(len(al._niveis(degrau)), 2)
        self.assertEqual(len(al._niveis(rampa)), 1)


class TestCaminhoNaFaixa(unittest.TestCase):
    def test_faixa_da_o_mesmo_caminho(self):
        # um "clipe" com um corte (a master pula 7 s aos 60 s) e outra mixagem: o caminho com a tabela inteira e o
        # caminho so na faixa em volta do atraso global tem de ser o mesmo
        m = sinais.musica(150.0, sr=SR, semente=9).mean(axis=1).astype(np.float32)
        clipe = _ruido(np.concatenate([m[int(3 * SR):int(63 * SR)], m[int(70 * SR):int(140 * SR)]]), -25.0)
        a, b = da.caracteristicas_audio(clipe), da.caracteristicas_audio(m)
        esc, _ = da.busca_global(a, b, al.TAXA, 160.0, [(1.0, "")])
        q = int(round(esc["offset"] * al.TAXA))
        inteiro = al.caminho(a, b, al.TAXA, q)
        antes = al.CAMINHO_CELULAS_MAX
        try:
            al.CAMINHO_CELULAS_MAX = 1e5                                # obriga o modo em faixa
            self.assertIsNotNone(al.faixa_do_caminho(a.shape[1], b.shape[1], al.TAXA, q))
            faixa = al.caminho(a, b, al.TAXA, q)
        finally:
            al.CAMINHO_CELULAS_MAX = antes
        self.assertIsNone(al.faixa_do_caminho(a.shape[1], b.shape[1], al.TAXA, q))   # num clipe: a tabela cabe
        np.testing.assert_allclose(faixa["atraso"], inteiro["atraso"])
        np.testing.assert_array_equal(faixa["salto"], inteiro["salto"])
        np.testing.assert_allclose(faixa["ncc"], inteiro["ncc"], atol=1e-9)
        self.assertTrue(np.any(np.abs(np.diff(inteiro["atraso"])) > 5.0))           # (o corte esta la)


class TestProporcoes(unittest.TestCase):
    """O video de referencia: 16:9 (com tarjas, num quadro 4:3 de 64x48) x 4:3 pan&scan e open matte."""

    @staticmethod
    def _cena(n, h, w, semente=4):
        rs = np.random.RandomState(semente)
        base = rs.rand(n, 1, h // 6 + 1, w // 6 + 1)
        img = np.kron(base, np.ones((1, 1, 6, 6)))[:, 0, :h, :w]
        return (40 + 180 * img).astype(np.float32)

    def test_pan_scan(self):
        cena = self._cena(8, 36, 64)                     # a imagem 16:9 inteira (64 x 36)
        larga = np.zeros((8, 48, 64), np.float32)
        larga[:, 6:42, :] = cena                         # num quadro 4:3 com tarjas em cima e embaixo
        meio = cena[:, :, 8:56]                          # o pan&scan centrado: 48 x 36 (4:3)
        linhas, colunas = np.linspace(0, 35, 48).astype(int), np.linspace(0, 47, 64).astype(int)
        estreita = meio[:, linhas][:, :, colunas]       # o 4:3 lido em 64x48, como o FFmpeg entrega
        a_larga, a_estreita = vid.aspecto_util(larga, 4 / 3.0), vid.aspecto_util(estreita, 4 / 3.0)
        self.assertAlmostEqual(a_larga, 16 / 9.0, delta=0.05)
        self.assertAlmostEqual(a_estreita, 4 / 3.0, delta=0.05)
        hip = dict(vid.hipoteses_de_recorte(a_larga, a_estreita))
        self.assertEqual(set(hip), {"pan_scan", "open_matte"})
        sem = (vid.miniaturas(larga) * vid.miniaturas(estreita)).sum(axis=1).mean()
        com = (vid.miniaturas(larga, 4 / 3.0, hip["pan_scan"]) *
               vid.miniaturas(estreita, 4 / 3.0, hip["pan_scan"])).sum(axis=1).mean()
        self.assertGreater(com, 0.9)
        self.assertGreater(com, sem + 0.1)

    def test_proporcoes_parecidas_nao_recortam(self):
        self.assertEqual(vid.hipoteses_de_recorte(1.78, 1.77), [("igual", None)])
        self.assertEqual(vid.hipoteses_de_recorte(None, 1.33), [("igual", None)])


if __name__ == "__main__":
    unittest.main()


try:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QFileDialog
    import EternalDub_gui as gui
    import EternalDub_core as core
    import EternalDub_i18n as i18n
    TEM_QT = True
except Exception:                                   # pragma: no cover
    TEM_QT = False


@unittest.skipUnless(TEM_QT, "precisa do PySide6")
class TestJanela(unittest.TestCase):
    """O aviso do assistente (filme no fluxo Musica), a coluna Tamanho do Blu-ray e o video de referencia."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        i18n.definir("pt")

    def test_assistente_avisa_filme_no_fluxo_musica(self):
        arq = core.Arquivo("dub.flac", [core.Faixa(0, "audio", "flac", idioma="eng")], 7000.0)
        longo = core.Arquivo("filme.mkv", [core.Faixa(0, "video", "h264"), core.Faixa(1, "audio", "flac")], 7000.0)
        curto = core.Arquivo("clipe.mkv", [core.Faixa(0, "video", "h264"), core.Faixa(1, "audio", "flac")], 240.0)
        for filme, espera in ((longo, True), (curto, False)):
            dlg = gui.AssistenteEntrada([arq], filme)
            dlg.opcoes[gui.fluxo.MUSICA].setChecked(True)
            dlg.rb_clipe.setChecked(True)
            self.assertEqual(dlg.lbl_filme_longo.isVisibleTo(dlg), espera)
            dlg.rb_vivo.setChecked(True)                       # num show, nada a avisar
            self.assertFalse(dlg.lbl_filme_longo.isVisibleTo(dlg))
            dlg.opcoes[gui.fluxo.DUBLAGEM].setChecked(True)
            self.assertFalse(dlg.lbl_filme_longo.isVisibleTo(dlg))
            dlg.close()

    def test_escolha_do_blu_ray_mostra_o_tamanho(self):
        lista = [{"nome": "00800", "duracao_s": 7000.0, "itens": 1, "capitulos": 20, "angulos": 1, "faixas": "V",
                  "recomendada": True, "nota": "", "falta": False, "tamanho": 31_400_000_000}]
        dlg = gui.EscolherPlaylist("DISCO", lista, "00800")
        self.assertEqual(dlg.tab.item(0, 5).text(), "31.4 GB")
        self.assertIn("31.4 GB", dlg.b_ok.toolTip())
        self.assertIn("lê tudo de novo", dlg.b_ok.toolTip())
        dlg.chk_conferir.setChecked(False)
        self.assertNotIn("lê tudo de novo", dlg.b_ok.toolTip())
        dlg.close()


@unittest.skipUnless(TEM_QT and __import__("shutil").which("ffmpeg"), "precisa do PySide6 e do FFmpeg")
class TestVideoDeReferencia(unittest.TestCase):
    """Sincronizacao > Video de referencia...: escolhe, guarda no projeto e o nucleo acha o video dele."""

    def setUp(self):
        import shutil
        import tempfile
        self.app = QApplication.instance() or QApplication([])
        i18n.definir("pt")
        self.p = tempfile.mkdtemp(prefix="eternaldub_vref_")
        self.addCleanup(shutil.rmtree, self.p, True)
        x = (0.1 * np.sin(2 * np.pi * 440 * np.arange(8000 * 6) / 8000.0)).astype(np.float32)
        self.filme = sinais.filme_com_video(self.p, "filme", x, 8000)
        self.ref = sinais.filme_com_video(self.p, "captura_ld", x, 8000)
        self.dub = sinais.dublagem_flac(self.p, "dub", x, 8000)

    def test_escolher_guardar_e_achar(self):
        j = gui.Janela()
        orig = QFileDialog.getOpenFileName
        try:
            j._carregar_filme(self.filme)
            d = core.Dublagem(self.dub, 0, nome="LD", idioma="eng")
            j.dubs.append(d)
            j._dub_atual = lambda: d
            QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (self.ref, ""))
            j.acao_video_ref()
            self.assertEqual(d.video_ref, {"arquivo": os.path.normpath(self.ref), "pos": 0})
            self.assertIn("Vídeo de referência de LD", j.txt_log.toPlainText())
            caminho, faixa = core.video_de_referencia(d.video_ref)
            self.assertEqual(caminho, os.path.normpath(self.ref))
            self.assertEqual(faixa.tipo, "video")
            proj = os.path.join(self.p, "p.eternaldub")
            core.salvar_projeto(proj, self.filme, 0, [d])
            self.assertEqual(core.abrir_projeto(proj)["dublagens"][0].video_ref, d.video_ref)
            self.assertIsNone(core.video_de_referencia({"arquivo": os.path.join(self.p, "sumiu.mkv")}))
            self.assertIsNone(core.video_de_referencia({"arquivo": self.dub}))          # so audio: nada
        finally:
            QFileDialog.getOpenFileName = orig
            j.player.parar(silencioso=True)
            j.close()
            j.carregador.encerrar()
