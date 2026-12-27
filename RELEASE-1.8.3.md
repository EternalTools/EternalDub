## 🇧🇷 EternalDub 1.8.3

**⬇️ Jeito mais fácil:** instale pelo [EternalTools](https://github.com/EternalTools/EternalTools/releases/latest), que também cuida do FFmpeg e das atualizações.

Esta versão vem do retorno de um usuário do fórum, que sincronizou o áudio de um **Laserdisc** com um **Blu-ray** no mesmo idioma. Obrigado, BusterD!

### 🎯 Mesmo idioma, sem drift em partes

Um LD, VHS ou DVD no mesmo idioma do Blu-ray tem as mesmas falas, gravadas igual. Agora, na **Sincronização trecho por trecho**, cada trecho é conferido pela forma de onda:

- uma diferença de edição de **1 ou 2 quadros** vira uma emenda no ponto exato (antes ela sumia, e a sincronia ficava uns 20 milésimos fora por vários minutos);
- o atraso de cada trecho fica abaixo de **1 milésimo de segundo**;
- só onde a onda prova: uma dublagem em outro idioma, ou um VHS com a velocidade oscilando, continua como antes.

Num teste de 20 minutos com 1 quadro a menos, 2 s a mais e 5 s a menos, o erro caiu de 21 para 0,1 milésimo de segundo.

**Qual fluxo usar num filme?** Para um filme no mesmo idioma, adicione a faixa como **[A] Dublagem** e use **Sincronizar trecho por trecho**. O assistente agora avisa quando você escolhe **Música** num vídeo longo.

### 💿 Blu-ray: dá para ver o que está acontecendo

Abrir uma playlist (.mpls) não é como abrir um arquivo: o filme inteiro é **copiado** para um MKV e depois **lido de novo** para conferir. Isso leva minutos, e parecia que o programa tinha travado. Agora:

- a janela mostra o **tamanho** de cada versão, e o botão Juntar diz quanto tempo leva;
- o Registro mostra cada etapa (lendo, juntando, conferindo);
- o **Cancelar** funciona também enquanto as playlists são lidas.

### 🎞️ Vídeo de referência

**Sincronização ▸ Vídeo de referência...** usa o vídeo de outro arquivo (por exemplo, a captura do LD de onde o áudio saiu) para conferir as emendas grandes pela imagem. Resolução diferente (SD × HD) não importa. Com proporções diferentes (4:3 × 16:9), ele tenta os dois recortes mais comuns (pan&scan e open matte) e só usa a imagem onde ela confirma.

### 🔧 Também

- O fluxo **Música** num filme inteiro usa muito menos memória e termina bem mais rápido.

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

## 🇺🇸 EternalDub 1.8.3

**⬇️ The easiest way:** install it from [EternalTools](https://github.com/EternalTools/EternalTools/releases/latest), which also takes care of FFmpeg and updates.

This version comes from a forum user's feedback: he synced a **Laserdisc**'s audio to a **Blu-ray** in the same language. Thanks, BusterD!

### 🎯 Same language, no drift in parts

An LD, VHS or DVD in the same language as the Blu-ray has the same dialogue, recorded the same way. Now, in **Sync section by section**, every section is checked by the waveform:

- an edit difference of **1 or 2 frames** becomes a splice at the exact point (before, it vanished, and the sync stayed about 20 milliseconds off for minutes);
- each section's delay lands under **1 millisecond**;
- only where the waveform proves it: a dub in another language, or a VHS whose speed wobbles, stays as before.

In a 20-minute test with 1 frame missing, 2 s extra and 5 s missing, the error went from 21 to 0.1 milliseconds.

**Which workflow for a movie?** For a movie in the same language, add the track as **[A] Dub** and use **Sync section by section**. The assistant now warns you when you choose **Music** for a long video.

### 💿 Blu-ray: you can see what's going on

Opening a playlist (.mpls) is not like opening a file: the whole movie is **copied** into an MKV and then **read again** to check it. That takes minutes, and it looked as if the program had frozen. Now:

- the window shows each version's **size**, and the Join button says how long it takes;
- the Log shows each stage (reading, joining, checking);
- **Cancel** also works while the playlists are being read.

### 🎞️ Reference video

**Sync ▸ Reference video...** uses the video of another file (for example, the LD capture the audio came from) to check the big splices against the picture. A different resolution (SD × HD) doesn't matter. With different aspect ratios (4:3 × 16:9) it tries the two most common crops (pan&scan and open matte) and only uses the picture where it confirms.

### 🔧 Also

- The **Music** workflow on a whole movie uses much less memory and finishes much faster.

### ⬇️ Or just this tool

| File | What it is |
|---|---|
| **`EternalDub-Windows-pasta.zip`** (recommended) | Extract the folder and open `EternalDub.exe`. |
| `EternalDub-Windows-um-arquivo.zip` | The program in a single file. Takes longer to open. |

**This way, FFmpeg is required.** To install it, open Windows Terminal and run `winget install Gyan.FFmpeg`. If you prefer, put `ffmpeg.exe` and `ffprobe.exe` in the same folder as `EternalDub.exe`.

Projects saved in earlier versions still open.

[Full guide](https://github.com/EternalTools/EternalDub/blob/main/README.md) · [Technical details of each version](https://github.com/EternalTools/EternalDub/blob/main/CHANGELOG.md) · [Found a problem?](https://github.com/EternalTools/EternalDub/issues)
