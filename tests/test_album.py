# SPDX-License-Identifier: MIT
"""
1.8: ALBUM inteiro (uma pasta com as faixas, um ou mais discos) sincronizado com o video de um show.

  - a ordem: discos pelas subpastas, faixas pelo .cue (ou ordem natural), nomes do .cue/etiqueta/arquivo;
  - o album montado: as faixas juntadas sem perdas (MD5), onde cada uma comeca;
  - o alinhamento faixa a faixa: cada faixa achada no video em qualquer ordem, com a velocidade dela (4o elemento
    do pedaco), faixas seguidas no album e no video viram um pedaco so; um pedaco falso nao corta um verdadeiro;
  - o tocador com velocidade por pedaco: os pedacos na velocidade 1 continuam copia exata;
  - os capitulos com os nomes das musicas.
Caso real que motivou: Michael Jackson, Yokohama 1987 (o video da TV com 96 min; o bootleg em 2 CDs, 16 faixas, com
3 faixas fora da ordem do show e tiradas de outra fonte, 0,05% mais rapida).
"""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import EternalDub_album as album_mod    # noqa: E402
import EternalDub_alinhamento as al     # noqa: E402
import EternalDub_core as core          # noqa: E402
import EternalDub_master as master      # noqa: E402
import EternalDub_musica as musica      # noqa: E402
import sinais                           # noqa: E402

TEM_FFMPEG = shutil.which("ffmpeg") is not None
SR_M = 44100
VEL = 1.0005                            # a faixa "de outra fonte": tocada 0,05% mais rapido no video


def _flac(caminho, x, sr=SR_M):
    wav = caminho + ".wav"
    sinais.gravar_wav_estereo(wav, x, sr)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", wav, "-c:a", "flac", caminho], check=True,
                   stdin=subprocess.DEVNULL)
    os.remove(wav)
    return caminho


def _pcm(caminho):
    return np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", caminho, "-map", "0:a:0", "-f", "s16le", "-"],
                                        capture_output=True, check=True).stdout, "<i2").reshape(-1, 2)


class TestOrdem(unittest.TestCase):
    """A ordem e os nomes das faixas (sem FFmpeg: so arquivos vazios e .cue)."""

    def setUp(self):
        self.p = tempfile.mkdtemp(prefix="eternaldub_t_album_")

    def tearDown(self):
        shutil.rmtree(self.p, ignore_errors=True)

    def _arq(self, *partes):
        c = os.path.join(self.p, *partes)
        os.makedirs(os.path.dirname(c), exist_ok=True)
        open(c, "wb").close()
        return c

    def test_discos_e_ordem_natural(self):
        for n in ("10. Dez.flac", "2. Dois.flac", "1. Um.flac"):
            self._arq("Disc 2", n)
        self._arq("Disc 10", "01 - Final.flac")
        self._arq("CD1", "01. Primeira.flac")
        self._arq("CD1", "capa.jpg")
        a = album_mod.ler_album(self.p)
        self.assertEqual([(f.disco, f.titulo) for f in a.faixas],
                         [(1, "Primeira"), (2, "Um"), (2, "Dois"), (2, "Dez"), (3, "Final")])
        self.assertEqual(a.nome, os.path.basename(self.p))

    def test_cue_manda_na_ordem_e_nos_nomes(self):
        for n in ("01. A.flac", "02. B.flac", "03. C's.flac"):
            self._arq("CD1", n)
        with open(os.path.join(self.p, "CD1", "disco.cue"), "w", encoding="cp1252") as f:
            f.write('PERFORMER "Alguém"\nTITLE "Ao Vivo"\n'
                    'FILE "02. B.flac" WAVE\n  TRACK 01 AUDIO\n    TITLE "Bê"\n    INDEX 01 00:00:00\n'
                    'FILE "01. A.flac" WAVE\n  TRACK 02 AUDIO\n    TITLE "Á"\n    INDEX 01 00:00:00\n'
                    'FILE "03. C\'s.flac" WAVE\n  TRACK 03 AUDIO\n    TITLE "C\'s"\n    INDEX 01 00:00:00\n')
        a = album_mod.ler_album(self.p)
        self.assertEqual([f.titulo for f in a.faixas], ["Bê", "Á", "C's"])
        self.assertEqual([os.path.basename(f.caminho) for f in a.faixas], ["02. B.flac", "01. A.flac", "03. C's.flac"])

    def test_cue_de_imagem_do_disco(self):
        self._arq("disco.flac")
        with open(os.path.join(self.p, "disco.cue"), "w", encoding="utf-8") as f:
            f.write('FILE "disco.flac" WAVE\n'
                    '  TRACK 01 AUDIO\n    TITLE "Um"\n    INDEX 01 00:00:00\n'
                    '  TRACK 02 AUDIO\n    TITLE "Dois"\n    INDEX 00 03:58:00\n    INDEX 01 04:00:37\n')
        a = album_mod.ler_album(self.p)
        self.assertEqual([(f.titulo, f.ini_s, f.fim_s) for f in a.faixas],
                         [("Um", 0.0, 240.0 + 37 / 75.0), ("Dois", 240.0 + 37 / 75.0, None)])

    def test_pasta_sem_audio(self):
        self._arq("leia-me.txt")
        with self.assertRaises(album_mod.AlbumInvalido):
            album_mod.ler_album(self.p)


class TestJuntarPedacos(unittest.TestCase):
    def test_colar_sobrepor(self):
        # faixa 2 e 3 seguidas no album e no video (2 ms de diferenca): um pedaco so
        ped = [[10.0, 60.0, 50.0, 1.0], [60.002, 110.0, 100.0, 1.0], [116.0, 166.0, 0.0, 1.0005]]
        self.assertEqual(al._juntar_pedacos_do_album(ped), [[10.0, 110.0, 50.0, 1.0], [116.0, 166.0, 0.0, 1.0005]])
        # um pedaco curto em cima do fim de um longo: o curto cede
        ped = [[0.0, 100.0, 0.0, 1.0], [90.0, 100.0, 300.0, 1.0], [100.0, 150.0, 100.0, 1.0]]
        self.assertEqual(al._juntar_pedacos_do_album(ped), [[0.0, 150.0, 0.0, 1.0]])
        # velocidades diferentes nao colam
        ped = [[0.0, 10.0, 0.0, 1.0], [10.0, 20.0, 10.0, 1.0005]]
        self.assertEqual(len(al._juntar_pedacos_do_album(ped)), 2)


class TestTocadorPorPedaco(unittest.TestCase):
    def test_exato_e_reamostrado(self):
        sr, f = 8000, 313.0
        n = np.arange(sr * 30)
        x = np.rint(10000.0 * np.sin(2 * np.pi * f * n / sr)).astype(np.int16).reshape(-1, 1)
        ped = [[0.0, 10.0, 0.0], [10.0, 20.0, 15.0, 1.0004]]       # o 2o pedaco com a velocidade dele
        toc = master.TocadorMusica(x, sr, ped, 1.0, alta=True)
        self.assertFalse(toc.exato)
        y = toc.gerar(0, 20 * sr)
        self.assertEqual(y.dtype.kind, "f")
        F = toc.F
        # o 1o pedaco: as amostras da master, exatas (inteiro / 32768)
        self.assertTrue(np.array_equal(np.rint(y[:10 * sr] * 32768.0).astype(np.int16), x[:10 * sr]))
        # o 2o: a master lida na velocidade dele (o seno no lugar certo)
        t = np.arange(12 * sr, 18 * sr) / sr
        esperado = 10000.0 / 32768.0 * np.sin(2 * np.pi * f * (15.0 + (t - 10.0) * 1.0004))
        self.assertLess(np.abs(y[12 * sr:18 * sr, 0] - esperado).max(), 2e-3)
        iguais, _ = toc.contagem(so_exatos=True)
        self.assertEqual(iguais, 10 * sr)              # (a passagem para o 2o pedaco fica depois do fim do 1o)
        self.assertGreater(F, 0)


@unittest.skipUnless(TEM_FFMPEG, "precisa do FFmpeg")
class TestAlbumNoVideo(unittest.TestCase):
    """
    Album: CD1 = [Um, Dois], CD2 = [Tres] (3 musicas diferentes, 40 s cada). Video (48 kHz, mono, gravado de TV):
    8 s de abertura | Dois | Tres (seguidas) | 6 s de conversa | Um tocada 0,05% mais rapido | 4 s.
    """

    @classmethod
    def setUpClass(cls):
        cls.p = tempfile.mkdtemp(prefix="eternaldub_t_album_")
        cls.ferr = core.achar_ferramentas()
        cls.mus = [sinais.musica(40.0, sr=SR_M, semente=s, bpm=b) for s, b in ((7, 112.0), (21, 97.0), (33, 128.0))]
        pasta = os.path.join(cls.p, "Banda - Ao Vivo")
        os.makedirs(os.path.join(pasta, "CD1"))
        os.makedirs(os.path.join(pasta, "CD2"))
        _flac(os.path.join(pasta, "CD1", "01. Um.flac"), cls.mus[0])
        _flac(os.path.join(pasta, "CD1", "02. Dois.flac"), cls.mus[1])
        _flac(os.path.join(pasta, "CD2", "01. Tres.flac"), cls.mus[2])
        cls.pasta = pasta
        um, dois, tres = cls.mus
        partes = []
        sr = 48000
        partes.append(sinais.som_de_clipe(sinais.musica(8.0, sr=SR_M, semente=50), SR_M, 0.0, 8.0, sr=sr, falas=7.0))
        partes.append(sinais.som_de_clipe(np.concatenate([dois, tres]), SR_M, 0.0, 80.0, sr=sr, wow_ms=0.0))
        partes.append(sinais.som_de_clipe(um * 0.0, SR_M, 0.0, 6.0, sr=sr, falas=5.5, semente=8))
        partes.append(sinais.som_de_clipe(um, SR_M, 0.0, 40.0 / VEL, sr=sr, velocidade=VEL, wow_ms=0.0))
        partes.append(sinais.som_de_clipe(um * 0.0, SR_M, 0.0, 4.0, sr=sr, falas=3.5, semente=9))
        cls.video = sinais.filme_com_video(cls.p, "show", np.concatenate(partes))
        cls.alb = album_mod.montar_album(album_mod.ler_album(pasta, cls.ferr), cls.ferr, pasta=cls.p)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.p, ignore_errors=True)

    def test_album_montado(self):
        a = self.alb
        self.assertEqual([f.titulo for f in a.faixas], ["Um", "Dois", "Tres"])
        self.assertEqual((a.sr, a.canais, a.bits), (SR_M, 2, 16))
        self.assertEqual([f.inicio for f in a.faixas], [0, 40 * SR_M, 80 * SR_M])
        juntas = np.concatenate([_pcm(f.caminho) for f in a.faixas])
        self.assertEqual(hashlib.md5(_pcm(a.arquivo).tobytes()).hexdigest(), hashlib.md5(juntas.tobytes()).hexdigest())
        # montar de novo: aproveita o que ja esta montado
        msgs = []
        b = album_mod.montar_album(album_mod.ler_album(self.pasta, self.ferr), self.ferr, msgs.append, pasta=self.p)
        self.assertEqual(b.arquivo, a.arquivo)
        self.assertTrue(any("já montado" in m for m in msgs), msgs)

    def test_formatos_diferentes(self):
        p = os.path.join(self.p, "misturado")
        os.makedirs(p, exist_ok=True)
        _flac(os.path.join(p, "1.flac"), self.mus[0][:SR_M], SR_M)
        _flac(os.path.join(p, "2.flac"), self.mus[0][:SR_M], 48000)
        with self.assertRaises(album_mod.AlbumInvalido):
            album_mod.conferir_formatos(album_mod.ler_album(p), self.ferr)

    def _detectar(self):
        return core.detectar(self.video, 0, self.alb.arquivo, 0, fluxo_da_faixa="musica", ao_vivo=True,
                             album=self.alb.para_dict())

    def test_alinhamento_faixa_a_faixa(self):
        r = self._detectar()
        ped = r["pedacos"]
        self.assertEqual(r["status"], "CORTES", r)
        self.assertEqual(len(ped), 2, ped)
        a, b = ped
        # Dois + Tres: um pedaco so, comecando em 8 s do video, no comeco de "Dois" (40 s do album), velocidade 1
        self.assertAlmostEqual(a[0], 8.0, delta=0.02)
        self.assertAlmostEqual(a[2] - (a[0] - 8.0), 40.0, delta=0.005)
        self.assertGreater(a[1], 87.5)
        self.assertEqual(musica.vel_do_pedaco(a, 1.0)[3], 1.0)
        # Um: depois da conversa, com a velocidade dela
        self.assertAlmostEqual(b[0] - b[2] / VEL, 94.0, delta=0.01)
        self.assertAlmostEqual(b[3], VEL, delta=2e-5)
        self.assertTrue(r["velocidades_por_faixa"])
        self.assertEqual(len(r["album"]), 3)

    def test_arquivo_e_capitulos(self):
        r = self._detectar()
        d = core.Dublagem(arquivo=self.alb.arquivo, faixa=0, nome=self.alb.nome, tipo="musica",
                          modo_velocidade="fita", ao_vivo=True, album=self.alb.para_dict(), seguir_fita=False,
                          seguir_pontas=False)
        core.aplicar_alinhamento(d, r, cortar=True)
        self.assertTrue(musica.velocidades_por_pedaco(d.trechos))
        film = core.sondar_arquivo(self.video)
        # onde cada musica esta no video
        nv = {x["faixa"].titulo: x for x in core.musicas_no_video(d)}
        self.assertAlmostEqual(nv["Dois"]["inicio_video"], 8.0, delta=0.02)
        self.assertAlmostEqual(nv["Tres"]["inicio_video"], 48.0, delta=0.02)
        self.assertAlmostEqual(nv["Um"]["inicio_video"], 94.0, delta=0.02)
        caps, _ = core.capitulos_para_o_arquivo(film, [d], self.ferr)
        self.assertEqual([c[1] for c in caps], ["Abertura", "Dois", "Tres", "Um"])
        # o arquivo: Dois e Tres sao copia exata (fora das passagens); os capitulos vao para o MKV
        tmp = tempfile.mkdtemp(dir=self.p)
        msgs = []
        fontes = core._preparar_dublagens([d], film, tmp, self.ferr, msgs.append, ref_pos=0)
        rel = fontes[0]["relatorio"]
        self.assertTrue(rel["conferido"])
        y = _pcm(fontes[0]["src"])
        m = _pcm(self.alb.arquivo)
        o, i0 = int(round(d.trechos[0][0] * SR_M)), int(round(d.trechos[0][2] * SR_M))
        F = int(round(0.25 * SR_M))
        n = 70 * SR_M
        self.assertTrue(np.array_equal(y[o + F:o + n], m[i0 + F:i0 + n]))
        saida = os.path.join(self.p, "final.mkv")
        cmd = core.comando_ffmpeg(film, fontes, saida, False, self.ferr, tmp, msgs.append)
        subprocess.run(cmd, check=True, capture_output=True)
        p = subprocess.run(["ffprobe", "-v", "error", "-show_chapters", "-of", "json", saida], capture_output=True,
                           check=True)
        import json
        cap = json.loads(p.stdout)["chapters"]
        self.assertEqual([c["tags"]["title"] for c in cap], ["Abertura", "Dois", "Tres", "Um"])
        self.assertAlmostEqual(float(cap[3]["start_time"]), 94.0, delta=0.02)


try:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication
    import EternalDub_gui as gui
    import EternalDub_i18n as i18n
    TEM_QT = True
except Exception:                                    # pragma: no cover
    TEM_QT = False


@unittest.skipUnless(TEM_QT and TEM_FFMPEG, "precisa do PySide6 e do FFmpeg")
class TestJanelaAlbum(TestAlbumNoVideo):
    """A janela: Adicionar album -> junta (tarefa) -> assistente (ao vivo) -> Detectar -> o resumo das musicas."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.app = QApplication.instance() or QApplication([])
        i18n.definir("pt")
        QSettings.setPath(QSettings.Format.NativeFormat, QSettings.Scope.UserScope, os.path.join(cls.p, "config"))
        cls._pasta_antiga = album_mod.pasta_dos_albuns
        cls.albuns = os.path.join(cls.p, "albuns")
        os.makedirs(cls.albuns, exist_ok=True)
        album_mod.pasta_dos_albuns = lambda: cls.albuns

    @classmethod
    def tearDownClass(cls):
        album_mod.pasta_dos_albuns = cls._pasta_antiga
        super().tearDownClass()

    def _esperar(self, j, limite=300.0):
        import time
        fim = time.monotonic() + limite
        while time.monotonic() < fim:
            self.app.processEvents()
            if not j._ocupado() and not j._fila:
                return True
            time.sleep(0.02)
        return False

    def test_janela(self):
        import EternalDub_fluxo as fluxo
        j = gui.Janela()
        vistos = []
        orig = gui.QMessageBox.exec
        try:
            j._carregar_filme(self.video)
            self.assertTrue(j.a_add_album.isEnabled())
            j._adicionar_album(self.pasta, escolha=dict(sinais.ESCOLHA_MUS, ao_vivo=True, preservar=True),
                               confirmar=False)
            self.assertTrue(self._esperar(j), "a juncao do album nao terminou")
            d = j.dubs[0]
            self.assertEqual(d.nome, "Banda - Ao Vivo")
            self.assertTrue(d.album and d.ao_vivo and not d.seguir_fita and not d.seguir_pontas)
            self.assertEqual(os.path.dirname(d.arquivo), self.albuns)
            # o resultado da deteccao (o mesmo que a tarefa entregaria)
            r = core.detectar(self.video, 0, d.arquivo, 0, fluxo_da_faixa=fluxo.MUSICA, ao_vivo=True, album=d.album)
            j._confirmar = lambda *_a: True
            gui.QMessageBox.exec = lambda box: vistos.append(box.text()) or 0
            j._aplicar_resultado([d], r, (d.arquivo, d.faixa))
            self.assertTrue(self._esperar(j), "a medicao nao terminou")
            self.assertTrue(musica.velocidades_por_pedaco(d.trechos), d.trechos)
            texto = "\n".join(vistos) + "\n" + j.txt_log.toPlainText()
            self.assertIn("3 de 3 músicas", texto)
            self.assertIn("Dois: em 0:08", texto)
            self.assertIn("Um: em 1:34", texto)
            self.assertIn("4 capítulos", texto)
            # o projeto guarda o album
            proj = os.path.join(self.p, "p.eternaldub")
            core.salvar_projeto(proj, self.video, 0, j.dubs)
            self.assertEqual(core.abrir_projeto(proj)["dublagens"][0].album["nome"], "Banda - Ao Vivo")
        finally:
            gui.QMessageBox.exec = orig
            j._fila.clear()
            if j._atual:
                j._atual[0].cancelar.set()
                j._atual[0].wait(5000)
            self.app.processEvents()
            j.player.parar(silencioso=True)
            j.close()
            j.carregador.encerrar()
            i18n.definir_show(False)


class TestEmendasPorPedaco(unittest.TestCase):
    """O mapa editavel (aba Emendas) com uma velocidade por pedaco: mover/inserir/tirar emendas mantem a de cada um."""

    def test_editar(self):
        import EternalDub_emendas as em
        T = [[10.0, 60.0, 50.0], [60.002, 110.0, 100.0, 1.0], [116.0, 166.0, 0.0, 1.0005]]
        m = em.MapaEditavel.de_trechos(T, 1.0, 200, 200)
        self.assertEqual(m.para_trechos(), T)                           # nada editado: volta como entrou
        m2 = m.copia()
        m2.mover_emenda(1, 112.0)                                       # o alinhamento de cada pedaco continua
        p = m2.para_trechos()
        self.assertEqual(p[2][3], 1.0005)
        self.assertAlmostEqual(p[2][2], (p[2][0] - 116.0) * 1.0005, places=4)
        m3 = m.copia()
        k = m3.inserir_emenda(140.0, 0.5)                               # parte o 3o pedaco: os dois na velocidade dele
        p = m3.para_trechos()
        self.assertEqual((k, p[2][3], p[3][3]), (2, 1.0005, 1.0005))
        self.assertAlmostEqual(p[3][2], (140.5 - 116.0 - 0.5) * 1.0005, places=4)


class TestVideoLongo(unittest.TestCase):
    """1.8.1: um show de 96 min nao pode pedir uma FFT do video inteiro (MemoryError no Windows)."""

    def test_banda_em_blocos(self):
        rng = np.random.default_rng(1)
        x = rng.standard_normal(300000).astype(np.float32)
        x[100000:100010] += 30.0
        inteiro = musica._banda(x, 8000)
        antes = musica.BANDA_BLOCO, musica.BANDA_MARGEM
        try:
            musica.BANDA_BLOCO, musica.BANDA_MARGEM = 1 << 15, 1 << 13
            blocos = musica._banda(x, 8000)
        finally:
            musica.BANDA_BLOCO, musica.BANDA_MARGEM = antes
        # igual no meio (so as primeiras/ultimas amostras mudam: zeros em vez da volta circular da FFT inteira)
        self.assertLess(float(np.max(np.abs(inteiro[200:-200] - blocos[200:-200]))), 1e-5)

    def test_erro_sem_texto(self):
        self.assertEqual(core.resumo_erro(MemoryError()), "MemoryError")
        self.assertEqual(core.resumo_erro(RuntimeError("a\nb: falhou")), "b: falhou")


class TestCapitulos(unittest.TestCase):
    def test_ffmetadata(self):
        txt = album_mod.ffmetadata_dos_capitulos([(0.0, "Abertura"), (8.0, "Um; dois=três")], 20.0)
        self.assertIn("START=8000", txt)
        self.assertIn("END=20000", txt)
        self.assertIn("title=Um\\; dois\\=três", txt)
        self.assertTrue(txt.startswith(";FFMETADATA1"))


if __name__ == "__main__":
    unittest.main()
