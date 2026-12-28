# SPDX-License-Identifier: MIT
"""
1.8.5: edicoes diferentes. Cenas em OUTRA ORDEM na dublagem (ela precisa voltar), cenas TROCADAS (o filme tem uma e a
dublagem, outra no lugar) e um pan&scan em que o recorte segue a cena. Do mapa ao arquivo final, amostra por amostra.
"""
import os
import shutil
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import EternalDub_core as core           # noqa: E402
import EternalDub_emendas as emendas     # noqa: E402
import EternalDub_imagem as im           # noqa: E402
import sinais                            # noqa: E402
import test_imagem as ti                 # noqa: E402

TAXA = im.TAXA
N = 2400
I = np.arange(N)


def _mapa(F, D, lf=None):
    x, a, trechos = ti._rodar(F, D, lf=lf)
    trechos = im.conferir_ordem(trechos, x.lf, x.tf)
    g = (x.F, x.lf, x.tf, x.gi, x.Dg, x.ldg, x.tau)
    cortes = [im.emenda(*g, A, B) for A, B in zip(trechos, trechos[1:])]
    for t, k, comeco in ((trechos[0], "ini_t", True), (trechos[-1], "fim_t", False)):
        if t.get("movida"):
            t[k] = im._ponta(*g, t, comeco)
    return im.pedacos_dos_trechos(trechos, cortes, len(F) / TAXA, len(D) / TAXA), trechos, cortes


def _conta(ped, onde):
    """(certos, sem dublagem, errados, sobre uma cena que a dublagem nao tem) em quadros. onde[k]: o quadro da
    dublagem do quadro k do filme (-1: ela nao tem)."""
    c = np.zeros(4, int)
    for k, v in enumerate(onde):
        t = (k + 0.5) / TAXA
        p = next((p for p in ped if p[0] <= t < p[1]), None)
        toca = None if p is None else p[2] + t - p[0]
        if v < 0:
            c[3] += toca is not None
        elif toca is None:
            c[1] += 1
        else:
            c[0 if abs(toca - (v + 0.5) / TAXA) < 0.15 else 2] += 1
    return tuple(int(x) for x in c)


class TestMapa(unittest.TestCase):
    F = ti._unitarios(N)

    def ordem(self, o):
        onde = np.full(N, -1)
        onde[o] = np.arange(len(o))
        ped, trechos, cortes = _mapa(self.F, self.F[o])
        return _conta(ped, onde), trechos, cortes

    def test_cenas_em_outra_ordem(self):
        for nome, o in (("para depois", np.r_[I[:400], I[640:1600], I[400:640], I[1600:]]),
                        ("para antes", np.r_[I[:400], I[1360:1600], I[400:1360], I[1600:]]),
                        ("vizinhas", np.r_[I[:800], I[960:1120], I[800:960], I[1120:]]),
                        ("o comeco no fim", np.r_[I[240:], I[:240]])):
            with self.subTest(nome):
                conta, trechos, cortes = self.ordem(o)
                self.assertEqual(conta, (N, 0, 0, 0))
                self.assertEqual(sum(1 for t in trechos if t.get("movida")), 1)
                self.assertEqual(sum(1 for c in cortes if c["volta"]), 1)

    def test_o_fim_no_comeco_e_uma_cena_extra(self):
        conta, _, _ = self.ordem(np.r_[I[2200:], I[:1000], I[1200:2200]])
        self.assertEqual(conta, (N - 200, 0, 0, 0))

    def test_cena_trocada(self):
        for nf, nd in ((160, 120), (120, 160), (24, 16), (40, 400)):
            with self.subTest(filme=nf / TAXA, dublagem=nd / TAXA):
                D = np.concatenate([self.F[:800], ti._unitarios(nd, semente=77), self.F[800 + nf:]])
                onde = np.full(N, -1)
                onde[:800], onde[800 + nf:] = I[:800], np.arange(800 + nd, len(D))
                ped, _, cortes = _mapa(self.F, D)
                self.assertEqual(_conta(ped, onde), (N - nf, 0, 0, 0))
                self.assertGreater(cortes[0]["troca_s"], 0)

    def test_cortes_comuns_nao_viram_troca(self):
        ped, trechos, cortes = _mapa(self.F, self.F[np.r_[I[:800], I[880:]]])
        self.assertEqual([[round(v, 3) for v in p] for p in ped], [[0.0, 200.0, 0.0], [220.0, 600.0, 200.0]])
        self.assertEqual((cortes[0]["volta"], cortes[0]["troca_s"]), (False, 0.0))
        lf = np.zeros(N, bool)
        lf[780:830] = True                       # tela preta em volta da emenda nao prova nada: a dublagem fica
        ped, _, cortes = _mapa(self.F, self.F[np.r_[I[:800], I[880:]]], lf)
        self.assertEqual(cortes[0]["troca_s"], 0.0)

    def test_plano_repetido_nao_e_cena_movida(self):
        """O filme mostra de novo (extra) 5 s que ja passaram: a dublagem nao volta para eles, nem perde o resto."""
        F = np.concatenate([self.F[:1000], self.F[300:340], self.F[1000:]])
        ped, trechos, _ = _mapa(F, self.F)
        onde = np.r_[I[:1000], np.full(40, -1), I[1000:]]
        self.assertFalse(any(t.get("movida") for t in trechos))
        self.assertEqual(_conta(ped, onde), (N, 0, 0, 0))

    def test_recorte_em_varias_posicoes(self):
        rs = np.random.RandomState(3)
        F = np.stack([ti._unitarios(50, semente=s) for s in range(5)], axis=1)
        quais = rs.randint(0, 5, 50)
        D = F[I[:50], quais]
        self.assertTrue((im.semelhanca_par(F, D) > 0.9).all())
        S = im.semelhancas(F, D)
        np.testing.assert_allclose(np.diag(S), im.semelhanca_par(F, D), atol=1e-5)
        self.assertTrue((S.argmax(axis=1) == I[:50]).all())


class TestEmendas(unittest.TestCase):
    # o filme: 0-20 | 20-30 (a dublagem tem em 60-70) | 30-70 (dela 20-60) | 70-90
    P = [[0.0, 20.0, 0.0], [20.0, 30.0, 60.0], [30.0, 70.0, 20.0], [70.0, 90.0, 70.0]]

    def modelo(self):
        return emendas.MapaEditavel.de_trechos(self.P, 1.0, 90.0, 90.0)

    def test_saltos_e_o_que_fica_de_fora(self):
        m = self.modelo()
        self.assertEqual(m.saltos(), ["avanca", "volta", "avanca"])
        self.assertEqual(m.problemas(), [])
        self.assertAlmostEqual(m.fora_da_dublagem(), 0.0)
        c = core.cortes_dos_pedacos(self.P, 1.0)
        self.assertEqual([(x["ordem"], round(x["salto_s"], 3), x["remocao"]) for x in c],
                         [("avanca", 40.0, 0.0), ("volta", 50.0, 0.0), ("avanca", 10.0, 0.0)])
        comum = emendas.MapaEditavel.de_trechos([[0.0, 20.0, 0.0], [22.0, 40.0, 25.0]], 1.0)
        self.assertEqual(comum.saltos(), [""])
        self.assertAlmostEqual(comum.fora_da_dublagem(), 5.0)

    def test_editar_nao_desfaz_a_ordem(self):
        m = self.modelo()
        antes = m.atrasos()
        self.assertAlmostEqual(m.mover_emenda(1, 31.5), 31.5)
        np.testing.assert_allclose(m.atrasos(), antes)
        self.assertEqual(m.para_trechos()[2], [31.5, 70.0, 21.5])
        m.deslocar_trecho(1, 0.1)                                   # so a cena movida: os vizinhos ficam onde estao
        np.testing.assert_allclose(m.atrasos(), [antes[0], antes[1] + 0.1, antes[2], antes[3]], atol=1e-9)
        m.deslocar_trecho(2, -0.2)
        np.testing.assert_allclose(m.atrasos(), [antes[0], antes[1] + 0.1, antes[2] - 0.2, antes[3]], atol=1e-9)
        self.assertEqual(m.problemas(), [])


def _montar(plano, x, sr, bloco=None):
    C = x.shape[1]
    dados, pos, saida = x.astype("<f4").tobytes(), [0], []

    def ler(n):
        n = min(n, 4096 * 4 * C)                                    # (um pipe entrega aos poucos)
        b = dados[pos[0]:pos[0] + n]
        pos[0] += len(b)
        return b
    m = core.MontadorPedacos(plano, C, sr, ler, lambda a: saida.append(np.array(a)), bloco=bloco)
    m.executar()
    return np.concatenate(saida)


class TestMontagem(unittest.TestCase):
    def test_amostra_por_amostra(self):
        sr = 1000
        rs = np.random.RandomState(1)
        x = rs.uniform(-1, 1, (90 * sr, 2)).astype(np.float32)
        planos = {"movida": TestEmendas.P,
                  "o fim primeiro": [[0.0, 20.0, 70.0], [20.0, 60.0, 0.0], [61.0, 80.0, 45.0]],
                  "duas voltas": [[0.0, 10.0, 60.0], [10.0, 20.0, 30.0], [20.0, 30.0, 0.0], [30.0, 50.0, 40.0]],
                  "a mesma cena duas vezes": [[0.0, 30.0, 0.0], [30.0, 40.0, 5.0], [40.0, 60.0, 30.0]],
                  "passa do fim da dublagem": [[0.0, 20.0, 80.0], [20.0, 40.0, 10.0]]}
        for nome, ped in planos.items():
            for bloco in (None, 137):
                with self.subTest(nome, bloco=bloco):
                    y = _montar(core.plano_de_pedacos(ped, 1.0, sr), x, sr, bloco)
                    F = 8
                    for fi, ff, di in ped:                          # fora dos 8 ms das pontas: as amostras exatas
                        a, b, i = int(fi * sr), int(ff * sr), int(di * sr)
                        b = min(b, a + len(x) - i)
                        np.testing.assert_array_equal(y[a + F:b - F], x[i + F:i + b - a - F], nome)

    def test_sem_volta_nada_muda(self):
        m = core.MontadorPedacos([[0, 100, 0], [100, 300, 150], [350, 500, 349]], 1, 1000, lambda n: b"", lambda a: None)
        self.assertEqual(m.guardados, [])                           # (1 amostra de recuo e so arredondamento)


@unittest.skipUnless(shutil.which("ffmpeg"), "precisa do FFmpeg")
class TestArquivoFinalEPrevia(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pasta = tempfile.mkdtemp(prefix="eternaldub_ordem_")
        cls.ferr = core.achar_ferramentas()
        cls.x = sinais.tons(90.0, semente=1)
        cls.dub = sinais.dublagem_flac(cls.pasta, "dub", cls.x)
        cls.filme = sinais.filme_com_video(cls.pasta, "filme", sinais.tons(92.0, base=500.0, passo=23.0, semente=2))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.pasta, ignore_errors=True)

    def test_previa_igual_ao_arquivo(self):
        import EternalDub_audio as audio
        from sinais import SR
        from test_audio import TestPrevia
        for atempo in (1.0, 1.001):
            ped = [[fi, ff, round(di * atempo, 4)] for fi, ff, di in TestEmendas.P]
            d = core.Dublagem(arquivo=self.dub, faixa=0, trechos=ped, atempo=atempo)
            saida = os.path.join(self.pasta, "final_%s.flac" % atempo)
            core.montar_por_pedacos(d.arquivo, 0, core.pedacos_efetivos(d), atempo, saida, self.ferr)
            final = sinais.decodificar(saida)
            if atempo == 1.0:
                y = np.asarray(self.x).reshape(len(self.x), -1)[:, 0]
                z = np.asarray(final).reshape(len(final), -1)[:, 0]
                for fi, ff, di in ped:
                    a, b, i = (int(round(v * SR)) for v in (fi + 0.01, ff - 0.01, di + 0.01))
                    self.assertLess(float(np.abs(z[a:b] - y[i:i + b - a]).max()), 2e-4)
            for t0, t1 in ((15.0, 25.0), (27.0, 33.0), (66.0, 74.0), (18.0, 72.0), (21.0, 24.0)):
                blocos = []
                audio.Previa(self.ferr, "dub", t0, t1, dub=d).executar(blocos.append)
                p = np.concatenate(blocos)
                a, borda = int(round(t0 * SR)), int(0.012 * SR)
                esperado = np.asarray(final).reshape(len(final), -1)[a:a + len(p), 0]
                self.assertGreater(len(p), 0.99 * (t1 - t0) * SR)
                if atempo == 1.0:
                    dif = np.abs(p[borda:-borda] - esperado[borda:len(p) - borda])
                    self.assertLess(float(dif.max()), 2e-4, (t0, t1))
                    continue
                # (o filtro de velocidade nao repete a onda lendo do meio; o TEMPO tem de bater, dos dois lados da emenda)
                for c in range(borda, len(p) - SR - borda, SR):
                    if any(abs((a + c + SR / 2) / SR - x[0]) < 0.6 for x in ped):
                        continue
                    ms, corr = TestPrevia.atraso_entre(p[c:c + SR], esperado[c:c + SR])
                    self.assertLess(abs(ms), 2.0, (t0, t1, c / SR))
                    self.assertGreater(corr, 0.9, (t0, t1, c / SR))


if __name__ == "__main__":
    unittest.main()
