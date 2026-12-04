# ZDSR Local OCR and Translation (zdsr-local-ocr-translate)

English | [简体中文](README.zh.md)

This is a local OCR and local translation addin set for the ZDSR screen reader.

Once installed, image recognition, subtitle OCR and foreign-language translation in ZDSR are handled by models on your own computer. As long as you use a local translation model, images and text are not sent to the internet, and there is no per-request API quota to buy.

> **Only need translation?**
> If you only need text translation and do not want to deal with OCR and Python dependencies, use the standalone translation project: [zdsr-local-translate](https://github.com/John-Sayer/zdsr-local-translate).

---

## What it can do

- **Offline OCR**: based on PP-OCRv6, running through RapidOCR and ONNX Runtime. If the computer has an NVIDIA GPU, it is used automatically for fast recognition; without a GPU it falls back to the CPU.
- **OCR and translation together**: the OCR addin has four modes. It can return the original text only, or recognise and translate into Chinese in one step. You can also filter out unwanted lines with your own rules.
- **Offline text translation**: connect to LM Studio or another local OpenAI-compatible service, or let the addin start and stop llama.cpp's `llama-server` on demand so it does not use GPU memory when idle.
- **One service for both addins**: the OCR addin and the translation addin share one background service on `127.0.0.1:26610`, one configuration file and one log.
- **Two-column recognition**: For documents, web pages, and list/detail layouts with a left and right column, it reads the left column first and then the right, instead of joining the two columns into one sentence.
- **Reading order cleanup**: Fragments on the same visual line are joined into one sentence, then output from top to bottom and left to right, without jumping around.
- **Noise filtering**: Removes watermarks, version numbers, frame rates, fixed button labels, and similar clutter. You can filter by four rule types: drop a line containing text, drop a line by regular expression, delete only the matched part, and correct recurring OCR mistakes; you can also drop lines that are too short or text that is much larger than the body.
- **Stable continuous recognition**: When watching video or subtitles, it waits for the text to settle before reading, so the same sentence is not read again and again; persistent text such as a status bar is not repeated; when the screen goes blank, the previous screen is not left behind.

---

## Before you start

This is an early open-source project; configuration keys and interfaces may still change. Check that the computer has the following:

- **System and screen reader**: 64-bit Windows 10 or Windows 11, and a licensed ZDSR installation that supports OCR and translation addins.
- **Build tools**: Python 3 (to run the local service), the .NET SDK and the .NET Framework 4.8 Targeting Pack (only needed to build the two addin DLLs).
- **Hardware**: an NVIDIA GPU is optional. OCR also runs on the CPU, but more slowly.
- **Translation backend (choose one)**:
  - Option A: use **LM Studio** (or another local OpenAI-compatible server), load a translation model and enable its local server.
  - Option B: download **llama.cpp** (which includes `llama-server.exe`) and a GGUF translation model. The addin starts the server when needed and stops it after it has been idle.

### Tested environment

The following environment was fully tested. Other similar versions usually work but were not tested one by one:

- OS: Windows 11 x64
- ZDSR: 26.7
- Runtime and build: Python 3.14.7, .NET SDK 10.0.401
- OCR dependencies: RapidOCR 3.9.2, ONNX Runtime GPU 1.30.0 (NVIDIA GPU)
- Translation backend: llama.cpp b11461 + Tencent Hunyuan Hy-MT3-1.8B (Q8_0 quantisation)

See [docs/DEPENDENCIES.md](docs/DEPENDENCIES.md) for the full dependency list and licences.

---

## Step-by-step installation

> **Note**: fully exit ZDSR before you start. ZDSR locks the addin DLLs while it is running, and the copy will fail if it is still open. The first OCR request waits for the model to load; later requests are faster. If the model is not downloaded yet, translation still works.

### Step 1: download the code and install the Python dependencies

Open PowerShell and run these four commands. They clone the code, create a separate `.venv` virtual environment and install the OCR packages:

```powershell
git clone https://github.com/John-Sayer/zdsr-local-ocr-translate.git
cd zdsr-local-ocr-translate

py -3 -m venv .venv
.venv\Scripts\python -m pip install -r service\requirements.txt
```

### Step 2: build and install the two addins

Still in PowerShell, run the installer. If ZDSR is not installed in the default location, change the path after `-ZdsrDir`:

```powershell
powershell -NoProfile -File scripts\install.ps1 `
    -ZdsrDir "C:\Program Files (x86)\zdsr\zdsr" `
    -PythonExe ".venv\Scripts\pythonw.exe"
```

The command builds both addins, installs the background service to `%LOCALAPPDATA%\zdsr-local-ocr`, and copies the built addins into ZDSR's addin directories.

### Step 3: download the OCR models

Run the model download script. By default it downloads the lightweight PP-OCRv6 `small` models (about 31 MB) into the installed service directory:

```powershell
powershell -NoProfile -File scripts\download-models.ps1
```

If you want the larger model for better small-text recognition, add `-Size medium`, download again, and change `ocr.size` to `medium` in the configuration file. See [docs/MODELS.md](docs/MODELS.md) for manual download links and model licences.

### Step 4: configure the translation model

Open the installed configuration file in Notepad. Edit the installed copy below, not the `config.example.json` template in the repository:

```text
%LOCALAPPDATA%\zdsr-local-ocr\service\config.json
```

Change the fields for the translation method you chose:

- **LM Studio (or another local OpenAI-compatible service)**: set `backend` to `"openai"`, then fill in the local service address and the model ID shown by the software:

```json
{
  "backend": "openai",
  "base_url": "http://127.0.0.1:1234",
  "model": "the model ID shown by LM Studio"
}
```

- **llama-server (the addin starts and stops it)**: set `backend` to `"llama-server"`, then fill in the full paths to `llama-server.exe` and the `.gguf` model file. In JSON, write each backslash as `\\`:

```json
{
  "backend": "llama-server",
  "llama_server": "C:\\path\\to\\llama-server.exe",
  "model_path": "C:\\path\\to\\translation-model.gguf"
}
```

### Step 5: enable the addins in ZDSR

Restart ZDSR and switch the engines in its settings:

- **OCR engine**: choose **`本地OCR`**.
- **Translation engine**: choose **`本地翻译`**, add the language pairs you need and set it as the default.

`本地OCR` provides four recognition types. Use ZDSR's shortcut for switching the OCR type to cycle through them:

- **Filtered**: recognise the original text and remove noise lines according to your rules.
- **Unfiltered**: return every recognised line unchanged.
- **Translate to Chinese, filtered**: filter noise first, then translate foreign text into Chinese.
- **Translate to Chinese, unfiltered**: translate all recognised foreign text into Chinese without filtering.

---

## Common settings and useful features

The configuration file is `%LOCALAPPDATA%\zdsr-local-ocr\service\config.json`. The most commonly changed settings are:

| Key | Default | Description |
|---|---|---|
| `port` | `26610` | Local service port. Both addins connect to this port. |
| `backend` | `openai` | Translation backend: `openai` or `llama-server`. |
| `chunk_tokens` | `700` | Approximate token size of each chunk when translating long text, to avoid context errors. |
| `ocr.size` | `small` | OCR model size: `small` or `medium`. |
| `ocr.use_cuda` | `true` | Prefer the NVIDIA GPU for OCR. |
| `ocr.limit_side` | `960` | Scale the longest image edge to this size before recognition. Smaller is faster; larger is better for small text. |
| `ocr.gpu_mem_mb` | `2048` | GPU memory limit for OCR, in MB. |
| `filter.min_chars` | `1` | When filtering, drop lines shorter than this number of characters. |
| `subtitle.enabled` | `true` | Stabilise continuous subtitle recognition and avoid repeated reading. |

### Glossary and filter rules (optional)

Two example files are installed next to `config.json`:

- **Custom glossary**: copy `glossary.example.txt` to `glossary.txt` to fix the translation of proper nouns.
- **Custom OCR filter rules**: copy `filter.example.txt` to `filter.txt` to hide watermarks, version numbers, frame-rate counters and other noise.

Both files take effect when saved; no service restart is needed.

---

## More documentation

For interface details, other translation models, or installation errors, see the detailed English documentation in `docs`:

- [Local service HTTP API (docs/API.md)](docs/API.md)
- [ZDSR addins and manual build (docs/ADDIN.md)](docs/ADDIN.md)
- [OCR engine, reading order and subtitle stabilisation (docs/OCR.md)](docs/OCR.md)
- [OCR and translation model downloads and settings (docs/MODELS.md)](docs/MODELS.md)
- [Dependency versions and licences (docs/DEPENDENCIES.md)](docs/DEPENDENCIES.md)
- [Troubleshooting (docs/TROUBLESHOOTING.md)](docs/TROUBLESHOOTING.md)

---

## Privacy

The local service listens only on the loopback address `127.0.0.1`. It has no telemetry and does not send your screenshots or text to any cloud server.

If you change the `openai` backend's `base_url` to a remote online service, text will be sent to the server you specify. That is no longer a purely local setup; please handle the data accordingly.

## Contributing

Issues and pull requests are welcome. Before submitting changes, run `python tools/check_repo.py` as a pre-release check.

## Disclaimer

This is an independent third-party open-source project. It is not affiliated with, endorsed by, or officially authorised by ZDSR or its developer, Zhiduo Technology. "争渡" and "ZDSR" are trademarks of their owner.

This repository does not contain any ZDSR binaries, SDK files or icons, and does not contain any code that bypasses ZDSR licensing. Do not add such content to any package or release artifact.

## Licence

This project is released under **Apache-2.0**. See [LICENSE](LICENSE) and [NOTICE](NOTICE).

ZDSR and its addin SDK are proprietary and are not distributed with this repository. Building and using the addins requires a legally installed and licensed copy of ZDSR.
