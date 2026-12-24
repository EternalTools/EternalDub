## 🇧🇷 EternalDub 1.8.2

**⬇️ Jeito mais fácil:** instale pelo [EternalTools](https://github.com/EternalTools/EternalTools/releases/latest), que também cuida do FFmpeg e das atualizações.

Agora dá para sincronizar um **disco ao vivo inteiro** com o vídeo do show de uma vez só, e as dublagens tiradas de DVDs acelerados voltam ao **tom certo de voz**.

Se você está na 1.7.0, esta versão traz também tudo da 1.7.1, da 1.8.0 e da 1.8.1.

### 💿 Álbuns inteiros

Tem o áudio do show separado em faixas (um disco ao vivo, um bootleg em 2 CDs)? Com o vídeo aberto, arraste a pasta do álbum para a janela ou use **Dublagens ▸ Adicionar álbum (pasta)**. O EternalDub:

- **acha cada música no vídeo**, mesmo que o show esteja em outra ordem que a do disco;
- **junta as faixas sem perda** e acerta a velocidade de cada uma, se for diferente;
- **mantém o som do vídeo** onde o álbum não tem o trecho (abertura, conversa, uma música que ficou de fora);
- **cria capítulos com o nome das músicas**, se o vídeo ainda não tiver capítulos.

Exemplo real: Michael Jackson em Yokohama, 1987 (2 CDs e 96 minutos de vídeo). As 16 músicas foram achadas, e a diferença medida para o som do vídeo não passou de 3,4 milésimos de segundo.

### 🎙️ Vozes no tom certo

Muitos DVDs PAL tocam cerca de 4% mais rápido que o filme, e as vozes ficam mais agudas. Agora o EternalDub compara a trilha sonora da dublagem com a do filme, descobre se isso aconteceu e recomenda a correção certa. Se não tiver certeza, ele pergunta.

> **Vale refazer?** Se você usou a 1.7.0 numa dublagem que tinha **cortes e velocidade diferente** ao mesmo tempo, as vozes podem ter ficado agudas demais. Sincronize de novo nesta versão para conferir.

### 🔧 Correções

- **Áudio LPCM de DVD e Blu-ray** não interrompe mais a geração. Ele entra em FLAC, com exatamente o mesmo som.
- **Vídeos longos** (shows de 1h30, por exemplo) não aparecem mais como "Falhou" por falta de memória na conferência final.
- **Usar um atraso só** não desfaz mais a correção de velocidade. Antes, a dublagem ia saindo de sincronia ao longo do filme.

### ✨ Interface

Os textos da tela ficaram mais curtos. Pare o mouse em cima de um item para ver a explicação completa.

### ⬇️ Ou só esta ferramenta

| Arquivo | O que é |
|---|---|
| **`EternalDub-Windows-pasta.zip`** (recomendado) | Extraia a pasta e abra o `EternalDub.exe`. |
| `EternalDub-Windows-um-arquivo.zip` | O programa num arquivo só. Demora mais para abrir. |

**Assim, precisa do FFmpeg.** Para instalar, abra o Terminal do Windows e rode `winget install Gyan.FFmpeg`. Se preferir, coloque o `ffmpeg.exe` e o `ffprobe.exe` na mesma pasta do `EternalDub.exe`.

Os projetos salvos nas versões anteriores continuam abrindo.

[Guia completo](https://github.com/EternalTools/EternalDub/blob/main/README.pt-BR.md) · [Detalhes técnicos de cada versão](https://github.com/EternalTools/EternalDub/blob/main/CHANGELOG.md) · [Achou um problema?](https://github.com/EternalTools/EternalDub/issues)

---

## 🇺🇸 EternalDub 1.8.2

**⬇️ The easiest way:** install it from [EternalTools](https://github.com/EternalTools/EternalTools/releases/latest), which also takes care of FFmpeg and updates.

You can now sync a **whole live album** to the show's video in one go, and dubs taken from sped-up DVDs get their **right voice pitch** back.

If you are on 1.7.0, this version also brings everything from 1.7.1, 1.8.0 and 1.8.1.

### 💿 Whole albums

Is the show's audio split into tracks (a live album, a 2-CD bootleg)? With the video open, drag the album folder onto the window or use **Dubs ▸ Add album (folder)**. EternalDub:

- **finds each song in the video**, even if the show follows a different order from the disc;
- **joins the tracks losslessly** and corrects each one's speed if it differs;
- **keeps the video's sound** where the album lacks the stretch (opening, talk, a song that was left out);
- **creates chapters with the song names**, if the video has no chapters yet.

Real example: Michael Jackson in Yokohama, 1987 (2 CDs and a 96-minute video). All 16 songs were found, and the measured difference from the video's sound never exceeded 3.4 milliseconds.

### 🎙️ Voices at the right pitch

Many PAL DVDs play about 4% faster than the movie, which makes the voices higher. EternalDub now compares the dub's soundtrack with the movie's, finds out whether that happened and recommends the right correction. If it isn't sure, it asks.

> **Worth redoing?** If you used 1.7.0 on a dub that had **both cuts and a different speed**, the voices may have come out too high. Sync it again in this version to check.

### 🔧 Fixes

- **LPCM audio from DVD and Blu-ray** no longer stops the process. It goes in as FLAC, with exactly the same sound.
- **Long videos** (1.5-hour shows, for example) no longer show as "Failed" because the final check ran out of memory.
- **Use a single delay** no longer undoes the speed correction. Before, the dub drifted out of sync along the movie.

### ✨ Interface

On-screen text is shorter. Hover over an item to see the full explanation.

### ⬇️ Or just this tool

| File | What it is |
|---|---|
| **`EternalDub-Windows-pasta.zip`** (recommended) | Extract the folder and open `EternalDub.exe`. |
| `EternalDub-Windows-um-arquivo.zip` | The program in a single file. Takes longer to open. |

**This way, FFmpeg is required.** To install it, open Windows Terminal and run `winget install Gyan.FFmpeg`. If you prefer, put `ffmpeg.exe` and `ffprobe.exe` in the same folder as `EternalDub.exe`.

Projects saved in earlier versions still open.

[Full guide](https://github.com/EternalTools/EternalDub/blob/main/README.md) · [Technical details of each version](https://github.com/EternalTools/EternalDub/blob/main/CHANGELOG.md) · [Found a problem?](https://github.com/EternalTools/EternalDub/issues)
