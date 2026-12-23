# SPDX-License-Identifier: MIT
"""
EternalDub_album.py - 1.8: um ALBUM inteiro (uma pasta com as faixas, um ou mais discos) como uma faixa so.

Um show lancado em disco vem em faixas (CD1/01..08, CD2/01..08), mas e uma apresentacao continua: para sincronizar
com o video do show, as faixas sao juntadas na ordem, amostra por amostra, num FLAC unico (o "album montado"), que
entra no EternalDub como qualquer musica (o assistente pergunta se e ao vivo). Nada e reamostrado nem recodificado
com perdas: cada faixa e lida inteira (com o total de amostras e o MD5 do proprio FLAC conferidos, como uma master),
gravada em sequencia e o FLAC gravado e lido de volta e comparado (MD5) com o que foi juntado.

A ordem:
  - discos: as subpastas (CD1, CD2, Disc 2...) em ordem natural; faixas soltas na pasta formam um disco so;
  - faixas de cada disco: a ordem do .cue, se houver (um FILE por faixa), senao a ordem natural dos nomes;
  - os nomes das musicas: TITLE do .cue, senao a etiqueta "title" do arquivo, senao o nome do arquivo sem o numero.
Um .cue com UM arquivo e varias faixas (imagem do disco) tambem serve: as faixas viram pontos dentro dele (INDEX 01).

Onde cada faixa comeca no album montado (amostras) fica guardado: depois da sincronia, cada musica e localizada no
video (capitulos com os nomes das musicas, e o relatorio de quais musicas o video tem e quais nao).
"""
import hashlib
import json
import os
import re
from dataclasses import dataclass, field, asdict

import EternalDub_master as master
import EternalDub_musica as musica
from EternalDub_i18n import tr

VERSAO_ALBUM = "1.8.2"

EXTENSOES = (".flac", ".wav", ".aif", ".aiff", ".wv", ".ape", ".alac", ".m4a", ".mp3", ".ogg", ".opus", ".wma",
             ".aac", ".mka", ".tak", ".tta")
SEM_PERDAS = (".flac", ".wav", ".aif", ".aiff", ".wv", ".ape", ".alac", ".tak", ".tta")
QUADROS_CUE = 75                    # MSF do .cue: minutos:segundos:quadros (75 por segundo)


class AlbumInvalido(Exception):
    pass


@dataclass
class FaixaAlbum:
    caminho: str
    titulo: str
    disco: int = 1
    numero: int = 0
    ini_s: float = 0.0              # dentro do arquivo (imagem de disco + .cue); 0 = o arquivo inteiro
    fim_s: float = None             # idem; None = ate o fim do arquivo
    amostras: int = 0               # preenchido ao montar
    inicio: int = 0                 # amostra (no album montado) em que a faixa comeca; preenchido ao montar


@dataclass
class Album:
    pasta: str
    nome: str
    faixas: list = field(default_factory=list)
    sr: int = 0
    canais: int = 0
    bits: int = 0
    arquivo: str = ""               # o album montado (FLAC)
    amostras: int = 0

    def para_dict(self):
        d = asdict(self)
        return d

    @classmethod
    def de_dict(cls, d):
        if not d:
            return None
        a = cls(**{k: v for k, v in d.items() if k != "faixas"})
        a.faixas = [FaixaAlbum(**f) for f in d.get("faixas", [])]
        return a

    def duracao(self):
        return self.amostras / float(self.sr) if self.sr else 0.0

    def inicios_s(self):
        """[(segundo no album montado em que a faixa comeca, faixa)]"""
        return [(f.inicio / float(self.sr), f) for f in self.faixas]


# ----------------------------------------------------------------- ordem e nomes
def _natural(s):
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", s)]


def _ler_texto(caminho):
    with open(caminho, "rb") as f:
        b = f.read()
    for cod in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return b.decode(cod)
        except UnicodeDecodeError:
            continue
    return b.decode("latin-1", "replace")


def _aspas(v):
    v = v.strip()
    if len(v) >= 2 and v[0] == '"' and v[-1] == '"':
        return v[1:-1]
    return v


def _msf(v):
    m = re.match(r"(\d+):(\d+):(\d+)", v.strip())
    if not m:
        return None
    return int(m.group(1)) * 60 + int(m.group(2)) + int(m.group(3)) / float(QUADROS_CUE)


def ler_cue(caminho):
    """
    Um .cue: {"titulo", "artista", "faixas": [{"arquivo" (caminho completo), "numero", "titulo", "inicio_s"}]}.
    inicio_s: o INDEX 01 da faixa dentro do arquivo dela (0 quando cada faixa e um arquivo).
    """
    pasta = os.path.dirname(caminho)
    out = {"titulo": "", "artista": "", "faixas": []}
    arquivo, atual = None, None
    for linha in _ler_texto(caminho).splitlines():
        partes = linha.strip().split(None, 1)
        if not partes:
            continue
        cmd, resto = partes[0].upper(), partes[1] if len(partes) > 1 else ""
        if cmd == "FILE":
            m = re.match(r'\s*("([^"]*)"|(\S+))', resto)
            nome = (m.group(2) if m and m.group(2) is not None else (m.group(3) if m else "")) or ""
            arquivo = os.path.join(pasta, nome)
        elif cmd == "TRACK":
            n = re.match(r"(\d+)\s+(\S+)", resto)
            if n and n.group(2).upper() != "AUDIO":
                atual = None
                continue
            atual = {"arquivo": arquivo, "numero": int(n.group(1)) if n else len(out["faixas"]) + 1, "titulo": "",
                     "inicio_s": None}
            out["faixas"].append(atual)
        elif cmd == "TITLE":
            if atual is None:
                out["titulo"] = _aspas(resto)
            else:
                atual["titulo"] = _aspas(resto)
        elif cmd == "PERFORMER" and atual is None:
            out["artista"] = _aspas(resto)
        elif cmd == "INDEX" and atual is not None:
            n = re.match(r"(\d+)\s+(\S+)", resto)
            if n and int(n.group(1)) == 1:
                atual["inicio_s"] = _msf(n.group(2))
    for f in out["faixas"]:
        if f["inicio_s"] is None:
            f["inicio_s"] = 0.0
    return out


def _titulo_do_arquivo(caminho, ferr=None):
    """A etiqueta "title" do arquivo, se houver, senao o nome sem o numero da faixa e sem a extensao."""
    if ferr is not None:
        try:
            import json as _json
            import subprocess
            p = subprocess.run([ferr.ffprobe, "-v", "error", "-show_entries", "format_tags=title:stream_tags=title",
                                "-of", "json", caminho], capture_output=True, timeout=30, **master._KW)
            j = _json.loads(p.stdout.decode("utf-8", "replace") or "{}")
            for fonte in [j.get("format", {})] + j.get("streams", []):
                for k, v in (fonte.get("tags") or {}).items():
                    if k.lower() == "title" and str(v).strip():
                        return str(v).strip()
        except Exception:
            pass
    nome = os.path.splitext(os.path.basename(caminho))[0]
    return re.sub(r"^\s*(\d+\s*[-._)]\s*|\d+\s+)", "", nome).strip() or nome


def _audios_da_pasta(pasta):
    return sorted([os.path.join(pasta, n) for n in os.listdir(pasta)
                   if os.path.splitext(n)[1].lower() in EXTENSOES and os.path.isfile(os.path.join(pasta, n))],
                  key=lambda c: _natural(os.path.basename(c)))


def _faixas_do_disco(pasta, disco, ferr=None):
    """As faixas de uma pasta (um disco), na ordem do .cue (se houver um que fale dos arquivos dela) ou natural."""
    audios = _audios_da_pasta(pasta)
    cues = sorted([os.path.join(pasta, n) for n in os.listdir(pasta) if n.lower().endswith(".cue")],
                  key=lambda c: _natural(os.path.basename(c)))
    for cue in cues:
        try:
            c = ler_cue(cue)
        except OSError:
            continue
        existentes = [f for f in c["faixas"] if f["arquivo"] and os.path.isfile(f["arquivo"])]
        if not existentes or len(existentes) != len(c["faixas"]):
            continue
        faixas = []
        por_arquivo = {}
        for f in c["faixas"]:
            por_arquivo.setdefault(os.path.normcase(os.path.abspath(f["arquivo"])), []).append(f)
        for f in c["faixas"]:
            irmas = por_arquivo[os.path.normcase(os.path.abspath(f["arquivo"]))]
            k = irmas.index(f)
            fim = irmas[k + 1]["inicio_s"] if k + 1 < len(irmas) else None
            faixas.append(FaixaAlbum(caminho=f["arquivo"], titulo=f["titulo"] or _titulo_do_arquivo(f["arquivo"], ferr),
                                     disco=disco, numero=f["numero"],
                                     ini_s=f["inicio_s"] if len(irmas) > 1 else 0.0,
                                     fim_s=fim if len(irmas) > 1 else None))
        return faixas, c
    return [FaixaAlbum(caminho=a, titulo=_titulo_do_arquivo(a, ferr), disco=disco, numero=i + 1)
            for i, a in enumerate(audios)], None


def ler_album(pasta, ferr=None):
    """
    O album de uma pasta: as faixas dela (um disco) ou das subpastas (um disco por subpasta), na ordem. Levanta
    AlbumInvalido se nao houver audio.
    """
    pasta = os.path.abspath(pasta)
    if not os.path.isdir(pasta):
        raise AlbumInvalido(tr("Não é uma pasta: %s") % pasta)
    subpastas = sorted([os.path.join(pasta, n) for n in os.listdir(pasta) if os.path.isdir(os.path.join(pasta, n))],
                       key=lambda c: _natural(os.path.basename(c)))
    discos = [p for p in subpastas if _audios_da_pasta(p)]
    faixas = []
    if _audios_da_pasta(pasta):
        fx, _ = _faixas_do_disco(pasta, 1, ferr)
        faixas += fx
    for i, p in enumerate(discos):
        fx, _ = _faixas_do_disco(p, len({f.disco for f in faixas}) + 1, ferr)
        faixas += fx
    if not faixas:
        raise AlbumInvalido(tr("Nenhum áudio nesta pasta nem nas subpastas dela:\n%s") % pasta)
    nome = re.sub(r"\s+", " ", os.path.basename(pasta)).strip()
    return Album(pasta=pasta, nome=nome, faixas=faixas)


# ----------------------------------------------------------------- montar
def pasta_dos_albuns():
    p = os.path.join(os.path.expanduser("~"), ".eternaldub", "albuns")
    os.makedirs(p, exist_ok=True)
    return p


def assinatura(album):
    """Muda se qualquer faixa mudar (caminho, tamanho, data) ou a ordem: o album montado guardado nao serve mais."""
    h = hashlib.sha1(VERSAO_ALBUM.encode())
    for f in album.faixas:
        st = os.stat(f.caminho)
        h.update(("%s|%d|%d|%s|%s\n" % (os.path.abspath(f.caminho), st.st_size, int(st.st_mtime), f.ini_s,
                                        f.fim_s)).encode("utf-8", "replace"))
    return h.hexdigest()[:12]


def _nome_seguro(s):
    s = re.sub(r"[^\w .,()-]+", "_", s, flags=re.UNICODE).strip(" .")
    return (s or "album")[:80]


def caminho_montado(album, pasta=None):
    return os.path.join(pasta or pasta_dos_albuns(), "%s [%s].flac" % (_nome_seguro(album.nome), assinatura(album)))


def conferir_formatos(album, ferr):
    """
    Todas as faixas tem de ter a mesma taxa e os mesmos canais (juntar sem reamostrar). Preenche sr/canais/bits do
    album (bits: o maior; 16 -> 24 bits e so acrescentar zeros, sem perda). Devolve [avisos] (fontes com perdas).
    """
    avisos = []
    formatos = {}
    for f in album.faixas:
        info = master.sondar_faixa(f.caminho, 0, ferr)
        formatos.setdefault((info["sr"], info["canais"]), []).append(f)
        exata = info["codec"] in master.SEM_PERDAS and 0 < info["bits"] <= 24
        if not exata:
            avisos.append(tr("%s não é sem perdas (%s): as amostras decodificadas entram como estão.")
                          % (os.path.basename(f.caminho), info["codec"]))
        album.bits = max(album.bits, 16 if info["bits"] <= 16 and exata else 24)
    if len(formatos) > 1:
        descr = "; ".join("%d Hz, %d canal(is): %s" % (sr, c, ", ".join(os.path.basename(x.caminho) for x in fs[:3]))
                          for (sr, c), fs in formatos.items())
        raise AlbumInvalido(tr("As faixas têm formatos diferentes e não dá para juntá-las sem reamostrar:\n%s")
                            % descr)
    (album.sr, album.canais), = formatos.keys()
    return avisos


def montar_album(album, ferr, msg=None, prog=None, cancelar=None, pasta=None):
    """
    Junta as faixas num FLAC unico (album.arquivo), sem perdas, e marca onde cada faixa comeca. Se o mesmo album ja
    foi montado (mesma assinatura) e o arquivo confere, so reaproveita. Devolve o album.
    """
    avisos = conferir_formatos(album, ferr)
    for a in avisos:
        if msg:
            msg(a)
    destino = caminho_montado(album, pasta)
    meta = destino + ".json"
    if os.path.isfile(destino) and os.path.isfile(meta):
        try:
            with open(meta, encoding="utf-8") as f:
                guardado = Album.de_dict(json.load(f))
            info = master.info_do_flac(destino)
            if guardado and info and info["amostras"] == guardado.amostras and \
                    len(guardado.faixas) == len(album.faixas):
                if msg:
                    msg(tr("Álbum já montado antes: %s") % destino)
                return guardado
        except (OSError, ValueError, TypeError, KeyError):
            pass
    tmp = destino + ".parcial.flac"
    grav = master._GravadorFlac(tmp, album.sr, album.canais, album.bits, ferr)
    total = 0
    try:
        for i, f in enumerate(album.faixas):
            if cancelar is not None and cancelar.is_set():
                raise RuntimeError(tr("Cancelado."))
            if msg:
                msg(tr("Álbum: faixa %d de %d: %s") % (i + 1, len(album.faixas), f.titulo))
            m = master.ler_master(f.caminho, 0, ferr, cancelar)
            x = m.pcm
            if f.ini_s or f.fim_s is not None:                 # faixa dentro de uma imagem de disco (.cue)
                a = int(round(f.ini_s * album.sr))
                b = int(round(f.fim_s * album.sr)) if f.fim_s is not None else len(x)
                x = x[a:b]
            if x.dtype.kind == "f":
                pass                                           # (fonte com perdas: o gravador arredonda)
            elif album.bits == 24 and m.bits <= 16:
                x = x.astype("int32") << 8                     # 16 -> 24 bits: sem perda
            f.inicio, f.amostras = total, len(x)
            grav.escrever(x)
            total += len(x)
            if prog:
                prog(100.0 * (i + 1) / len(album.faixas))
        grav.fechar()
    except BaseException:
        grav.abortar()
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    if msg:
        msg(tr("Álbum: conferindo o FLAC gravado (MD5)..."))
    if master.md5_do_audio(tmp, album.bits, ferr, cancelar) != grav.md5.hexdigest():
        os.remove(tmp)
        raise RuntimeError(tr("O álbum montado não confere com as faixas (MD5). Nada foi aproveitado."))
    os.replace(tmp, destino)
    album.arquivo, album.amostras = destino, total
    with open(meta, "w", encoding="utf-8") as f:
        json.dump(album.para_dict(), f, ensure_ascii=False, indent=1)
    return album


# ----------------------------------------------------------------- o album no video
def no_video(album, pedacos, atempo):
    """
    Onde cada musica do album aparece no video, pelos pedacos da sincronia ([[ini_video, fim_video, ini_album], ...],
    segundos; ini_album no tempo original do album; atempo: album -> video, video = ini + (t_album - ini_album)/atempo).
    [{"faixa", "inicio_video" (onde o comeco dela, ou o primeiro trecho dela, esta no video; None: nao esta),
      "comeco_no_video" (o proprio comeco da musica esta no video), "coberto_s", "duracao_s"}]
    """
    at = float(atempo or 1.0)
    sr = float(album.sr)
    out = []
    for f in album.faixas:
        a0, a1 = f.inicio / sr, (f.inicio + f.amostras) / sr
        primeiro, coberto, comeco = None, 0.0, False
        for p in pedacos:
            vi, vf, di, atp = musica.vel_do_pedaco(p, at)
            vf = min(vf, 1e7)
            df = di + (vf - vi) * atp                          # trecho do album que este pedaco cobre
            x0, x1 = max(a0, di), min(a1, df)
            if x1 <= x0:
                continue
            coberto += x1 - x0
            t = vi + (x0 - di) / atp
            if primeiro is None or t < primeiro:
                primeiro = t
            if x0 - a0 < 0.5:
                comeco = True
        out.append({"faixa": f, "inicio_video": primeiro, "comeco_no_video": comeco, "coberto_s": coberto,
                    "duracao_s": a1 - a0})
    return out


def capitulos(album, pedacos, atempo, fim_video=None, abertura=None):
    """
    Capitulos com os nomes das musicas: [(inicio_s, titulo)] em ordem, so as musicas que estao no video (no ponto
    em que comecam ali). abertura: nome do capitulo do comeco do video, se a primeira musica comeca depois de 5 s.
    """
    caps = []
    for x in no_video(album, pedacos, atempo):
        if x["inicio_video"] is None or x["coberto_s"] < min(10.0, 0.5 * x["duracao_s"]):
            continue
        if fim_video is not None and x["inicio_video"] >= fim_video:
            continue
        caps.append((max(0.0, x["inicio_video"]), x["faixa"].titulo))
    caps.sort()
    if abertura and caps and caps[0][0] > 5.0:
        caps.insert(0, (0.0, abertura))
    return caps


def ffmetadata_dos_capitulos(caps, fim_s):
    """O arquivo FFMETADATA1 com os capitulos (ms)."""
    def esc(s):
        return re.sub(r"([=;#\\\n])", r"\\\1", s)
    linhas = [";FFMETADATA1"]
    for i, (t, titulo) in enumerate(caps):
        fim = caps[i + 1][0] if i + 1 < len(caps) else fim_s
        linhas += ["[CHAPTER]", "TIMEBASE=1/1000", "START=%d" % int(round(t * 1000)),
                   "END=%d" % int(round(max(fim, t + 0.001) * 1000)), "title=%s" % esc(titulo)]
    return "\n".join(linhas) + "\n"
