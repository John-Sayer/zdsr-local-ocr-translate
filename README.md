# ZDSR Local OCR and Translation

English | [简体中文](README.zh.md)

Local OCR and translation for the ZDSR screen reader. Both addins send their
work to one small service on `127.0.0.1`; with a local backend, images and
text never leave the machine.

- **Local OCR** - PP-OCRv6 through RapidOCR and ONNX Runtime, with optional
  GPU acceleration and a CPU fallback.
- **Local translation** - any OpenAI-compatible local backend, or a
  llama.cpp `llama-server` started on demand.
- **One service** - the OCR addin and the translation addin share the same
  process, configuration and log.

This repository combines the two addins. If you only need translation, the
standalone [zdsr-local-translate](https://github.com/John-Sayer/zdsr-local-translate)
project remains available.

Documentation: [docs/](docs/) (API, addins, OCR, models, dependencies,
troubleshooting).

## Status

This is an early project. Interfaces and configuration may change.

## Tested environment

Tested on Windows 11 x64 with ZDSR 26.7, Python 3.14.7, .NET SDK 10.0.401,
RapidOCR 3.9.2 and ONNX Runtime GPU 1.30.0. The translation backend was
llama.cpp b11461 with Hy-MT3-1.8B Q8_0 on an NVIDIA GPU.

An NVIDIA GPU is optional; CPU OCR works but is slower. Exact dependency
versions are in [docs/DEPENDENCIES.md](docs/DEPENDENCIES.md). Other versions
may work but have not been tested.

## Quick start

Exit ZDSR before installing: the addin DLLs are locked while it runs.

```powershell
git clone https://github.com/John-Sayer/zdsr-local-ocr.git
cd zdsr-local-ocr

py -3 -m venv .venv
.venv\Scripts\python -m pip install -r service\requirements.txt

powershell -NoProfile -File scripts\install.ps1 `
    -ZdsrDir "C:\Program Files (x86)\zdsr\zdsr" `
    -PythonExe ".venv\Scripts\pythonw.exe"

powershell -NoProfile -File scripts\download-models.ps1
```

The installer builds both addins, installs the runtime to
`%LOCALAPPDATA%\zdsr-local-ocr`, and copies the addins into ZDSR.

Edit the service configuration:

```text
%LOCALAPPDATA%\zdsr-local-ocr\service\config.json
```

Set the translation backend:

- **OpenAI-compatible** (LM Studio or another local server):

  ```json
  {
    "backend": "openai",
    "base_url": "http://127.0.0.1:1234",
    "model": "the model id shown by the server"
  }
  ```

- **llama-server** (the service starts and stops it):

  ```json
  {
    "backend": "llama-server",
    "llama_server": "C:\\path\\to\\llama-server.exe",
    "model_path": "C:\\path\\to\\translation-model.gguf"
  }
  ```

Start ZDSR, then choose:

- `本地OCR` as the OCR engine;
- `本地翻译` as the translation engine.

The OCR addin offers four subtypes: filtered or unfiltered, with or without
translation into Chinese.

## OCR models

`scripts\download-models.ps1` downloads the PP-OCRv6 `small` models
(about 31 MB) to the installed service. Use `-Size medium` for the larger
models. See [docs/MODELS.md](docs/MODELS.md) for manual download links and
licenses.

## Configuration

The installed service reads
`%LOCALAPPDATA%\zdsr-local-ocr\service\config.json`. The repository's
`service/config.example.json` is a template; edit the installed copy.

Common settings:

| Key | Default | Meaning |
|---|---|---|
| `port` | `26610` | Local service port. The addins use this port. |
| `backend` | `openai` | `openai` or `llama-server`. |
| `chunk_tokens` | `700` | Long-text chunk size for translation. |
| `ocr.size` | `small` | `small` or `medium` OCR models. |
| `ocr.use_cuda` | `true` | Use the GPU when available. |
| `ocr.limit_side` | `960` | Longest image edge before detection. |
| `ocr.gpu_mem_mb` | `2048` | GPU memory cap for OCR. |
| `filter.min_chars` | `1` | Drop shorter lines when filtering. |
| `subtitle.enabled` | `true` | Stabilise continuous OCR output. |

`glossary.txt` and `filter.txt` are optional and are re-read when they
change. Copy the `.example.txt` files next to `config.json` and rename them.

## Documentation

- [Local service API](docs/API.md)
- [Addins](docs/ADDIN.md)
- [OCR](docs/OCR.md)
- [Models](docs/MODELS.md)
- [Dependencies](docs/DEPENDENCIES.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)

## Privacy

The service listens on `127.0.0.1` only. It has no telemetry and makes no
cloud calls. If you configure a remote OpenAI-compatible backend, text will
leave the machine; that is outside the local-only design.

## Contributing

Issues and pull requests are welcome. Run `python tools/check_repo.py`
before publishing changes.

## Disclaimer

This is an independent third-party project. It is not affiliated with,
endorsed by, or authorized by ZDSR or its developer. ZDSR is a trademark of
its owner.

The repository does not include ZDSR binaries, SDK files, icons, or any code
that bypasses ZDSR licensing. Release artifacts must not add them.

## License

Apache-2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE).

The ZDSR SDK is proprietary and is not included. You need a licensed ZDSR
installation to build and use the addins.
