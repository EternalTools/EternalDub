# SPDX-License-Identifier: MIT
"""
1.7.1: o tom da dublagem. Uma dublagem em outra velocidade (o caso classico: DVD feito de uma copia PAL, 4,27% mais
rapido) e corrigida do jeito que o TOM MEDIDO pede, e do mesmo jeito com ou sem cortes:
  - a copia acelerou e o tom subiu junto (como uma fita): corrigir como fita devolve as vozes ao tom original;
  - quem fez a copia ja corrigiu o tom: corrigir mantendo o tom (atempo).
O tom e medido pela trilha que a dublagem tem em comum com o filme (musica e efeitos), com falas diferentes por cima.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import sinais                           # noqa: E402

try:
    import EternalDub_core as core
    import EternalDub_musica as musica
except Exception:                                    # pragma: no cover
    core = None

TEM_FFMPEG = shutil.which("ffmpeg") is not None
SR = 48000
PAL = 25.0 / (24000.0 / 1001.0)                      # 1,0427: a copia PAL toca 4,27% mais rapido


def _trilha(dur, semente=7):
    """Musica e efeitos (a mesma no filme e na dublagem), mono a 48 kHz."""
    m = sinais.musica(dur, sr=SR, semente=semente)
    return 0.6 * m.mean(axis=1) if m.ndim == 2 else 0.6 * m


def _fala(dur, semente):
    f = sinais.fala_sintetica(dur, sr=SR, semente=semente)
    return 0.35 * f[:int(dur * SR)]


@unittest.skipUnless(core is not None and TEM_FFMPEG, "precisa do FFmpeg")
class TestTomMedido(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp(prefix="eternaldub_t_tom_")
        dur = 170.0
        trilha = _trilha(dur)
        cls.filme = sinais.dublagem_flac(cls.dir, "filme", trilha + _fala(dur, 5))
        dub = sinais.dublagem_flac(cls.dir, "dub_original", trilha + _fala(dur, 9))
        # (outra trilha de verdade: nada a ver com a do filme - nao uma musica no mesmo tom, que mediria o mesmo tom)
        ruido = np.random.RandomState(4).randn(int(dur * SR)) * 0.05
        outra = sinais.dublagem_flac(cls.dir, "outra", ruido + _fala(dur, 9))

        def converter(entrada, nome, filtro):
            saida = os.path.join(cls.dir, nome + ".mka")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", entrada, "-af", filtro, *sinais.FLAC_EXATO, saida],
                           check=True, stdin=subprocess.DEVNULL)
            return saida
        # a copia PAL como fita (o tom sobe junto) e a copia PAL com o tom corrigido (atempo)
        cls.fita = converter(dub, "dub_fita", "asetrate=%d,aresample=%d" % (round(SR * PAL), SR))
        cls.tempo = converter(dub, "dub_tempo", "atempo=%.8f" % PAL)
        cls.outra = converter(outra, "outra_fita", "asetrate=%d,aresample=%d" % (round(SR * PAL), SR))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, ignore_errors=True)

    def _detectar(self, dub):
        return core.detectar(self.filme, 0, dub, 0, fluxo_da_faixa="dublagem")

    def test_tom_subiu_junto_pede_fita(self):
        r = self._detectar(self.fita)
        self.assertIn(r["status"], ("VELOCIDADE", "DERIVA"))
        self.assertAlmostEqual(1.0 / r["atempo"], PAL, places=3)
        t = r["tom"]
        self.assertEqual(t["decisao"], "fita", t)
        self.assertAlmostEqual(t["cents_medido"], -musica.cents(r["atempo"]), delta=core.TOM_TOL)
        self.assertGreater(t["no_tom_da_velocidade"] - t["no_mesmo_tom"], core.TOM_MARGEM)

    def test_tom_ja_corrigido_pede_atempo(self):
        r = self._detectar(self.tempo)
        self.assertIn(r["status"], ("VELOCIDADE", "DERIVA"))
        t = r["tom"]
        self.assertEqual(t["decisao"], "tempo", t)
        self.assertLessEqual(abs(t["cents_medido"]), core.TOM_TOL)

    def test_trilha_diferente_nao_decide(self):
        # outra trilha (nada em comum com o filme): a medida nao pode inventar um tom
        r = {"status": "VELOCIDADE", "confianca": "ALTA", "atempo": 1.0 / PAL, "atraso_ms": 0, "grupos": []}
        t = core.medir_tom(self.filme, 0, self.outra, 0, r)
        self.assertIsNone(t["decisao"], t)

    def test_diferenca_inaudivel_vai_como_fita(self):
        r = {"status": "DERIVA", "confianca": "ALTA", "atempo": 1.0 / 1.001, "atraso_ms": 0, "grupos": []}
        t = core.medir_tom(self.filme, 0, self.fita, 0, r)
        self.assertEqual((t["decisao"], t["motivo"]), ("fita", "inaudivel"))
        self.assertIsNone(core.tom_do_resultado(self.filme, 0, self.fita, 0, dict(r, atempo=1.0)))


class TestJanelasDoTom(unittest.TestCase):
    @unittest.skipUnless(core is not None, "precisa do nucleo")
    def test_grupos_e_mapeamento(self):
        at = 1.0 / PAL
        r = {"atempo": at, "atraso_ms": 170, "tempo_grupos": "filme",
             "grupos": [{"ini": 130.0, "fim": 600.0, "atraso_ms": 170}, {"ini": 870.0, "fim": 1210.0,
                                                                           "atraso_ms": 48737}]}
        js = core.janelas_do_tom(r, 1354.0, 1249.0)
        self.assertEqual(len(js), core.TOM_JANELAS)
        for t, td in js:
            g = r["grupos"][0] if t < 700 else r["grupos"][1]
            self.assertTrue(g["ini"] <= t <= g["fim"])
            self.assertAlmostEqual(td, (t - g["atraso_ms"] / 1000.0) * at, places=6)
        # sem grupos: o filme inteiro, pulando o 1o minuto
        js = core.janelas_do_tom({"atempo": 1.0, "atraso_ms": 0, "grupos": []}, 300.0, 300.0)
        self.assertTrue(all(t >= 60.0 for t, _ in js))


if __name__ == "__main__":
    unittest.main()


try:
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication
    import EternalDub_gui as gui
    import EternalDub_i18n as i18n
    TEM_QT = True
except Exception:                                    # pragma: no cover
    TEM_QT = False


@unittest.skipUnless(TEM_QT and TEM_FFMPEG, "precisa do PySide6 e do FFmpeg")
class TestJanelaDoTom(unittest.TestCase):
    """Os dois caminhos (velocidade so; cortes + velocidade) corrigem do mesmo jeito: o do tom medido."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        i18n.definir("pt")
        cls.pasta = p = tempfile.mkdtemp(prefix="eternaldub_t_tom_gui_")
        QSettings.setPath(QSettings.Format.NativeFormat, QSettings.Scope.UserScope, os.path.join(p, "config"))
        x = sinais.tons(20.0)
        cls.video = sinais.filme_com_video(p, "filme", x)
        cls.dub = sinais.dublagem_flac(p, "dub", x)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.pasta, ignore_errors=True)

    def _resultado(self, status, decisao):
        at = 1.0 / PAL
        tom = {"cents_velocidade": -musica.cents(at), "cents_medido": 72.0, "no_tom_da_velocidade": 0.4,
               "no_mesmo_tom": 0.01, "janelas": 12, "a_favor": 12, "decisao": decisao,
               "motivo": {"fita": "tom_subiu_junto", "tempo": "tom_ja_corrigido"}.get(decisao, "sem_certeza")}
        grupos = [{"ini": 0.0, "fim": 9.0, "atraso_ms": 100}, {"ini": 10.0, "fim": 20.0, "atraso_ms": 2100}] \
            if status == "CORTES" else []
        return {"fluxo": "dublagem", "metodo": "audio", "status": status, "confianca": "ALTA", "atraso_ms": 100,
                "atempo": at, "descricao_velocidade": "dublagem 4,27% mais rápida que o filme (fonte PAL 25 fps vs "
                "23,976 fps)", "deriva_s_por_hora": 0.08, "grupos": grupos, "tempo_grupos": "filme",
                "modo": "completo", "falhas": [], "tom": tom}

    def _rodar(self, r, clicar):
        """Aplica o resultado clicando, em cada janela que abrir, o botao que `clicar(box)` escolher."""
        j = gui.Janela()
        vistos = []
        orig = gui.QMessageBox.exec

        def exec_(box):
            vistos.append(box.text())
            b = clicar(box)
            if b is not None:
                b.click()
            return 0
        gui.QMessageBox.exec = exec_
        try:
            j._carregar_filme(self.video)
            j._adicionar_arquivos([self.dub], escolha=sinais.ESCOLHA_DUB)
            d = j.dubs[0]
            j._aplicar_resultado([d], r)
            log = j.txt_log.toPlainText() if hasattr(j, "txt_log") else ""
            return d, vistos, log
        finally:
            gui.QMessageBox.exec = orig
            j._fila.clear()
            if j._atual:
                j._atual[0].cancelar.set()
                j._atual[0].wait(5000)
            self.app.processEvents()
            j.player.parar(silencioso=True)
            j.close()

    def test_velocidade_recomenda_o_tom_medido(self):
        for decisao, modo in (("fita", "fita"), ("tempo", "tempo")):
            d, vistos, _ = self._rodar(self._resultado("DERIVA", decisao), lambda box: box.defaultButton())
            self.assertEqual((d.modo_velocidade, round(1 / d.atempo, 4)), (modo, round(PAL, 4)), decisao)
            self.assertIn("Tom medido", vistos[0])
            self.assertIn("4,27%", vistos[0])                 # (nao mais "o atraso muda 0,08 s por hora")
            self.assertNotIn("0.08 s por hora", vistos[0])

    def test_cortes_corrigem_do_mesmo_jeito(self):
        def um_atraso(box):
            return next(b for b in box.buttons() if b.accessibleName().startswith("Usar um atraso só"))
        d, vistos, _ = self._rodar(self._resultado("CORTES", "fita"), um_atraso)
        self.assertEqual(len(vistos), 1)                      # o tom medido decide: nao pergunta de novo
        self.assertIn("Velocidade:", vistos[0])
        self.assertIn("como fita", vistos[0])
        self.assertEqual(d.modo_velocidade, "fita")
        self.assertAlmostEqual(1 / d.atempo, PAL, places=4)   # (antes, um atraso so voltava a velocidade ao normal)

    def test_cortes_sem_certeza_perguntam(self):
        def escolher(box):
            for b in box.buttons():
                if b.accessibleName().startswith("Usar um atraso só") or b.accessibleName().startswith("Corrigir como fita"):
                    return b
            return None
        d, vistos, _ = self._rodar(self._resultado("CORTES", None), escolher)
        self.assertEqual(len(vistos), 2)                      # os cortes e, depois, como corrigir a velocidade
        self.assertNotIn("Não corrigir", vistos[1])
        self.assertEqual(d.modo_velocidade, "fita")
