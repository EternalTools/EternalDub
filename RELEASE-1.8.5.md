## 🇧🇷 EternalDub 1.8.5

**⬇️ Jeito mais fácil:** instale pelo [EternalTools](https://github.com/EternalTools/EternalTools/releases/latest), que também cuida do FFmpeg e das atualizações.

Esta versão continua um issue daqui do GitHub: um Blu-ray e um VHS que são **edições bem diferentes** do mesmo filme, com partes da dublagem ainda fora de sincronia. Obrigado de novo, gatsuslayer!

### 🎬 Edições diferentes do mesmo filme

Com vídeo no filme e na fonte da dublagem, a **Sincronização trecho por trecho** agora resolve três casos em que a 1.8.4 falhava:

- **Cenas trocadas:** o Blu-ray tem uma cena e o VHS, outra no lugar. Antes, as falas da cena errada tocavam por cima. Agora a dublagem para ali e entra o **áudio original**.
- **Cenas em outra ordem:** a dublagem vai buscar cada cena onde ela estiver. Antes, um trecho grande podia ficar sem dublagem.
- **VHS em tela cheia** de um filme widescreen (pan&scan): o programa acompanha o recorte quando ele anda pela cena.

Na aba **Emendas**, as cenas em outra ordem aparecem com **⇄**, e dá para ouvir (F9) e ajustar cada uma. O **Registro** diz quantas foram achadas.

**Limites:** precisa de vídeo nos dois arquivos (ou de um **Vídeo de referência**). Uma cena trocada por outra exatamente da mesma duração, ou uma cena movida com menos de 8 segundos, ainda precisa de ajuste à mão.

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

## 🇺🇸 EternalDub 1.8.5

**⬇️ The easiest way:** install it from [EternalTools](https://github.com/EternalTools/EternalTools/releases/latest), which also takes care of FFmpeg and updates.

This version follows up on an issue here on GitHub: a Blu-ray and a VHS that are **quite different editions** of the same movie, with parts of the dub still out of sync. Thanks again, gatsuslayer!

### 🎬 Different editions of the same movie

With video in the movie and in the dub's source, **Sync section by section** now solves three cases where 1.8.4 failed:

- **Replaced scenes:** the Blu-ray has one scene and the VHS has another in its place. Before, the wrong scene's dialogue played over it. Now the dub stops there and the **original audio** goes in.
- **Scenes in a different order:** the dub gets each scene from wherever it is. Before, a long stretch could end up without the dub.
- **Full-screen VHS** of a widescreen movie (pan&scan): the program follows the crop when it moves around the scene.

In the **Splices** tab, scenes in a different order are marked with **⇄**, and you can listen to each one (F9) and adjust it. The **Log** says how many were found.

**Limits:** it needs video in both files (or a **Reference video**). A scene replaced by another of exactly the same length, or a moved scene shorter than 8 seconds, still needs adjusting by hand.

### ⬇️ Or just this tool

| File | What it is |
|---|---|
| **`EternalDub-Windows-pasta.zip`** (recommended) | Extract the folder and open `EternalDub.exe`. |
| `EternalDub-Windows-um-arquivo.zip` | The program in a single file. Takes longer to open. |

**This way, FFmpeg is required.** To install it, open Windows Terminal and run `winget install Gyan.FFmpeg`. If you prefer, put `ffmpeg.exe` and `ffprobe.exe` in the same folder as `EternalDub.exe`.

Projects saved in earlier versions still open.

[Full guide](https://github.com/EternalTools/EternalDub/blob/main/README.md) · [Technical details of each version](https://github.com/EternalTools/EternalDub/blob/main/CHANGELOG.md) · [Found a problem?](https://github.com/EternalTools/EternalDub/issues)
