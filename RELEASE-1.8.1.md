## 🇧🇷 Novidades da 1.8.1

Detalhes no `CHANGELOG.md`.

- **1.8.1:** num vídeo longo (um show de 1h30), a conferência depois de gerar falhava por falta de memória (`MemoryError`, que aparecia como `IndexError`). Agora o filtro trabalha em blocos, com o mesmo resultado, e a busca no show de 96 min leva 38 s.

**Da 1.8.0:**

- **Álbuns inteiros.** O áudio de um show em várias faixas (um disco ao vivo, um bootleg em 2 CDs) agora entra de uma vez: **Dublagens ▸ Adicionar álbum (pasta)...** (Ctrl+Shift+L) ou arraste a pasta. A ordem e os nomes vêm do `.cue` de cada disco ou dos nomes dos arquivos; as faixas são juntadas **sem perdas**, conferidas pelo MD5.
- **Cada música achada no vídeo, em qualquer ordem, com a velocidade dela.** O show raramente segue a ordem do disco, e um disco ao vivo montado de fontes diferentes pode ter faixas em velocidades diferentes. Cada faixa é procurada no vídeo inteiro e alinhada ali; cada pedaço passa pela prova da forma de onda. Onde o álbum não tem o trecho (abertura, conversa, uma música que não está no disco), fica o som do vídeo.
- **O resultado na ordem do vídeo** (onde está cada música, inteira ou quanto dela, as que faltam) e **capítulos com o nome das músicas** no MKV.
- **Velocidade por pedaço** em todo o programa: prévia, montagem (cópia exata onde a velocidade é 1), onda, aba Emendas e conferência.
- Exemplo real: Michael Jackson, Yokohama 1987 (2 CDs, 16 faixas, vídeo de 96 min): as 16 músicas achadas fora da ordem do disco, três faixas corrigidas de uma fonte 0,05% mais lenta, atraso final entre −3,0 e +3,4 ms (mediana 0,4 ms).

**Como usar:** baixe `EternalDub-Windows-pasta.zip`, extraia e abra `EternalDub.exe`. Precisa do FFmpeg: instalado (`winget install Gyan.FFmpeg`) ou com `ffmpeg.exe` e `ffprobe.exe` na mesma pasta do `EternalDub.exe` (veja o README).

---

## 🇺🇸 What's new in 1.8.1

Details in `CHANGELOG.md`.

- **1.8.1:** on a long video (a 1.5-hour show), the check after generating failed for lack of memory (`MemoryError`, shown as `IndexError`). The filter now works in blocks, with the same result, and the search on the 96-min show takes 38 s.

**From 1.8.0:**

- **Whole albums.** A show's audio in several tracks (a live album, a 2-CD bootleg) now goes in at once: **Dubs ▸ Add album (folder)...** (Ctrl+Shift+L) or drag the folder in. The order and names come from each disc's `.cue` or from the file names; the tracks are joined **losslessly**, checked by MD5.
- **Each song found in the video, in any order, at its own speed.** A show rarely follows the disc's order, and a live album assembled from different sources can have tracks at different speeds. Each track is searched for in the whole video and aligned there; each piece goes through the waveform proof. Where the album lacks the stretch (opening, talk, a song not on the disc), the video's sound stays.
- **The result in the video's order** (where each song is, whole or how much of it, the missing ones) and **chapters with the song names** in the MKV.
- **Per-piece speed** throughout the program: preview, assembly (exact copy where the speed is 1), waveform, Splices tab and check.
- Real example: Michael Jackson, Yokohama 1987 (2 CDs, 16 tracks, a 96-min video): all 16 songs found out of the disc's order, three tracks corrected from a source 0.05% slower, final delay between −3.0 and +3.4 ms (median 0.4 ms).

**How to use:** download `EternalDub-Windows-pasta.zip`, extract it and open `EternalDub.exe`. FFmpeg is required: installed (`winget install Gyan.FFmpeg`) or with `ffmpeg.exe` and `ffprobe.exe` in the same folder as `EternalDub.exe` (see the README).
