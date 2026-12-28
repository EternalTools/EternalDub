## 🇧🇷 EternalDub 1.8.4

**⬇️ Jeito mais fácil:** instale pelo [EternalTools](https://github.com/EternalTools/EternalTools/releases/latest), que também cuida do FFmpeg e das atualizações.

Esta versão vem de um issue aqui no GitHub: um DVD com **cenas extras** e uma dublagem de **VHS** sem elas. A dublagem continuava tocando por cima da cena extra e não se realinhava depois. Obrigado, gatsuslayer!

### 🎞️ Cortes achados pela imagem

Com uma dublagem em outro idioma, só a música e os efeitos são iguais nos dois áudios. Numa cena extra longa e com pouca música, o som sozinho não bastava. Agora, quando o filme e a fonte da dublagem têm **vídeo** (a captura do VHS, por exemplo), a **Sincronização trecho por trecho** compara os dois vídeos **quadro a quadro**:

- acha as cenas que só o DVD tem, e nelas entra o **áudio original** do filme, no lugar exato;
- depois de cada cena extra, a dublagem volta **sincronizada**;
- velocidade diferente (PAL × NTSC), 4:3 × 16:9 (pan&scan ou open matte) e SD × HD não atrapalham.

Num teste de 15 minutos com três cenas extras (45 s, 12,5 s e 90 s), um VHS 0,3% mais lento e com a fita oscilando, todas as cenas extras ficaram no lugar certo, com um erro típico de 5 milésimos de segundo. Na 1.8.3, a dublagem tocava por cima de quase dois terços delas.

O programa faz também o mapa pelo som e fica com o que a imagem confirma melhor. No mesmo idioma (LD → Blu-ray), continua o mapa pelo som, preciso no milésimo de segundo. A imagem de cada vídeo é lida uma vez só (num filme longo, uns minutos) e fica guardada.

Para ligar ou desligar: **Sincronização ▸ Cortes também pela imagem**. Se o áudio da dublagem veio de um arquivo e o vídeo dela está em outro, use **Sincronização ▸ Vídeo de referência...**.

### ⬇️ Ou só esta ferramenta

| Arquivo | O que é |
|---|---|
| **`EternalDub-Windows-pasta.zip`** (recomendado) | Extraia a pasta e abra o `EternalDub.exe`. |
| `EternalDub-Windows-um-arquivo.zip` | O programa num arquivo só. Demora mais para abrir. |

**Assim, precisa do FFmpeg.** Para instalar, abra o Terminal do Windows e rode `winget install Gyan.FFmpeg`. Se preferir, coloque o `ffmpeg.exe` e o `ffprobe.exe` na mesma pasta do `EternalDub.exe`.

Os projetos salvos nas versões anteriores continuam abrindo.

[Guia completo](https://github.com/EternalTools/EternalDub/blob/main/README.pt-BR.md) · [Detalhes técnicos de cada versão](https://github.com/EternalTools/EternalDub/blob/main/CHANGELOG.md) · [Achou um problema?](https://github.com/EternalTools/EternalDub/issues)

---

---

## 🇺🇸 EternalDub 1.8.4

**⬇️ The easiest way:** install it from [EternalTools](https://github.com/EternalTools/EternalTools/releases/latest), which also takes care of FFmpeg and updates.

This version comes from an issue here on GitHub: a DVD with **extra scenes** and a **VHS** dub without them. The dub kept playing over the extra scene and didn't re-align afterwards. Thanks, gatsuslayer!

### 🎞️ Cuts found by picture

With a dub in another language, only the music and effects are the same in both audio tracks. In a long extra scene with little music, the sound alone wasn't enough. Now, when the movie and the dub's source have **video** (the VHS capture, for example), **Sync section by section** compares the two videos **frame by frame**:

- it finds the scenes only the DVD has, and the movie's **original audio** goes into them, in the exact place;
- after each extra scene, the dub comes back **in sync**;
- a different speed (PAL × NTSC), 4:3 × 16:9 (pan&scan or open matte) and SD × HD don't get in the way.

In a 15-minute test with three extra scenes (45 s, 12.5 s and 90 s) and a VHS 0.3% slower with a wobbling tape, every extra scene landed in the right place, with a typical error of 5 milliseconds. In 1.8.3, the dub played over almost two thirds of them.

The program also makes the map from the sound and keeps the one the picture confirms best. In the same language (LD → Blu-ray) the sound map stays, accurate to the millisecond. Each video's picture is read only once (a few minutes for a long movie) and kept.

To turn it on or off: **Sync ▸ Find cuts by picture too**. If the dub's audio came from one file and its video is in another, use **Sync ▸ Reference video...**.

### ⬇️ Or just this tool

| File | What it is |
|---|---|
| **`EternalDub-Windows-pasta.zip`** (recommended) | Extract the folder and open `EternalDub.exe`. |
| `EternalDub-Windows-um-arquivo.zip` | The program in a single file. Takes longer to open. |

**This way, FFmpeg is required.** To install it, open Windows Terminal and run `winget install Gyan.FFmpeg`. If you prefer, put `ffmpeg.exe` and `ffprobe.exe` in the same folder as `EternalDub.exe`.

Projects saved in earlier versions still open.

[Full guide](https://github.com/EternalTools/EternalDub/blob/main/README.md) · [Technical details of each version](https://github.com/EternalTools/EternalDub/blob/main/CHANGELOG.md) · [Found a problem?](https://github.com/EternalTools/EternalDub/issues)
