# SPDX-License-Identifier: MIT
"""
1.8.2: som LPCM de DVD/Blu-ray (pcm_dvd, pcm_bluray) no MKV gerado.

O MKV nao aceita esse formato como ele vem do disco: a geracao parava em "No wav codec tag found for codec pcm_dvd"
(dublagem tirada de um VOB com LPCM, ou o proprio filme num VOB). Agora a faixa vai em FLAC com as MESMAS amostras
(16 bits fica 16, 20/24 bits fica 24), no mesmo lugar em que iria uma dublagem em FLAC comum - conferido amostra a
amostra, inclusive com atraso negativo (o corte do comeco).
O LPCM de 24 bits mono e o caso dificil: os blocos de amostras ficam divididos entre pacotes e o FFmpeg so decodifica
certo a partir do inicio do fluxo.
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

import EternalDub_core as core      # noqa: E402
import EternalDub_fluxo as fluxo    # noqa: E402
import sinais                       # noqa: E402


def amostras(arquivo, pos):
    """A faixa de audio `pos` em 32 bits mono, com a amostra 0 no tempo 0 do arquivo."""
    b = subprocess.run(["ffmpeg", "-v", "error", "-copyts", "-i", arquivo, "-map", "0:a:%d" % pos, "-af",
                        "aresample=async=1:first_pts=0", "-ac", "1", "-c:a", "pcm_s32le", "-f", "s32le", "pipe:1"],
                       capture_output=True).stdout
    return np.frombuffer(b, np.int32)


class TestLPCM(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pasta = tempfile.mkdtemp(prefix="eternaldub_lpcm_")
        cls.ferr = core.achar_ferramentas()
        cls.ferr.aplicar()
        cls.som = sinais.tons(8.0, semente=5)
        cls.filme = sinais.filme_com_video(cls.pasta, "filme", cls.som)
        cls.wav = os.path.join(cls.pasta, "dub.wav")
        sinais.gravar_wav(cls.wav, cls.som)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.pasta, ignore_errors=True)

    def gerar(self, src, atraso, nome):
        film = core.sondar_arquivo(self.filme)
        d = core.Dublagem(arquivo=src, faixa=0, nome="Dub", idioma="por", atraso_ms=atraso, tipo=fluxo.DUBLAGEM)
        saida = os.path.join(self.pasta, nome + ".mkv")
        core.montar(film, [d], saida, False, self.ferr, lambda m: None, lambda v: None)
        return saida

    def caso(self, nome, opc_lpcm, opc_flac, bits):
        vob = os.path.join(self.pasta, nome + ".vob")
        sinais.codificar(self.wav, vob, *opc_lpcm, "-f", "vob")
        flac = os.path.join(self.pasta, nome + ".flac")
        sinais.codificar(self.wav, flac, *opc_flac)
        inteira = amostras(flac, 0)
        for atraso in (0, 250, -300, -1234):
            ref = amostras(self.gerar(flac, atraso, "%s_flac_%d" % (nome, atraso)), 1)
            saida = self.gerar(vob, atraso, "%s_lpcm_%d" % (nome, atraso))
            info = core._sondar_faixa_audio(saida, 1, self.ferr)
            self.assertEqual(info["codec"], "flac")
            self.assertEqual(info["bits"], bits)
            a = amostras(saida, 1)
            n = min(len(a), len(ref))
            self.assertGreater(n, 48000 * 6)
            # 1.8.5: com atraso negativo, a copia so corta entre blocos de audio: os primeiros milissegundos podem ficar em
            # silencio, e onde o som comeca depende do tamanho do bloco. O FFmpeg de dezembro de 2026 passou a comecar o
            # LPCM antes do FLAC (perde menos). O que NAO pode mudar: cada amostra que existe esta no lugar exato dela.
            desloc = atraso * 48
            comeca = [int(np.argmax(y != 0)) for y in (a, ref)]
            for y, c in zip((a, ref), comeca):
                self.assertLess(c - max(0, desloc), 48 * 100, "%s, atraso %d ms: comeca tarde demais" % (nome, atraso))
                self.assertTrue(np.array_equal(y[c:n], inteira[c - desloc:n - desloc]),
                                "%s, atraso %d ms: as amostras não estão no lugar exato" % (nome, atraso))
            c = max(comeca)
            self.assertTrue(np.array_equal(a[c:n], ref[c:n]),
                            "%s, atraso %d ms: não ficou igual à mesma dublagem em FLAC" % (nome, atraso))

    def test_dublagem_lpcm_16_bits(self):
        self.caso("lpcm16", ["-c:a", "pcm_dvd", "-sample_fmt", "s16"], ["-c:a", "flac", "-sample_fmt", "s16"], 16)

    def test_dublagem_lpcm_24_bits_mono(self):
        self.caso("lpcm24", ["-c:a", "pcm_dvd", "-sample_fmt", "s32"], ["-c:a", "flac", "-sample_fmt", "s32"], 24)

    def test_filme_num_vob_com_lpcm(self):
        """O proprio filme num VOB com LPCM: a faixa dele vai em FLAC e a conferencia de integridade a reconhece pelas
        amostras (os pacotes mudam; as amostras nao)."""
        vob = os.path.join(self.pasta, "filme_lpcm.vob")
        dur = len(self.som) / sinais.SR
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                        "testsrc2=s=720x576:r=25:d=%.3f" % dur, "-i", self.wav, "-map", "0:v", "-map", "1:a",
                        "-c:v", "mpeg2video", "-b:v", "4M", "-c:a", "pcm_dvd", "-sample_fmt", "s16", "-shortest",
                        "-f", "vob", vob], check=True, stdin=subprocess.DEVNULL)
        film = core.sondar_arquivo(vob)
        self.assertEqual(film.audios[0].codec, "pcm_dvd")
        flac = os.path.join(self.pasta, "dub_filme.flac")
        sinais.codificar(self.wav, flac, "-c:a", "flac")
        d = core.Dublagem(arquivo=flac, faixa=0, nome="Dub", idioma="por", atraso_ms=0, tipo=fluxo.DUBLAGEM)
        saida = os.path.join(self.pasta, "filme_lpcm.mkv")
        core.montar(film, [d], saida, False, self.ferr, lambda m: None, lambda v: None)
        final = core.sondar_arquivo(saida)
        self.assertEqual([f.codec for f in final.audios][:1], ["flac"])
        res = core.verificar_integridade(film, saida, self.ferr, lambda m: None, lambda v: None)
        self.assertTrue(res and all(ok for _, ok in res), res)
        # (as amostras em si, como a conferencia de integridade: o MKV comeca no zero, o VOB em ~0,5 s)
        def puras(arq):
            return subprocess.run(["ffmpeg", "-v", "error", "-i", arq, "-map", "0:a:0", "-c:a", "pcm_s32le", "-f",
                                   "s32le", "pipe:1"], capture_output=True).stdout
        self.assertEqual(puras(saida), puras(vob), "a faixa do filme não tem as mesmas amostras")


if __name__ == "__main__":
    unittest.main()
