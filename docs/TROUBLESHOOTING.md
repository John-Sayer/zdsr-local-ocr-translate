# Troubleshooting

## The service does not start

- Check that Python 3.10 or newer is installed: `python --version`.
- Run the service in a console to see the error:

  ```powershell
  python service\server.py
  ```

- Make sure port 26610 is free.
- Check `python_path.txt` in the installed service directory. It must point
  to a Python interpreter with the packages from `service\requirements.txt`.
- Check `service_root.txt` next to each addin DLL. It must point to the
  installed runtime directory (`%LOCALAPPDATA%\zdsr-local-ocr` by default),
  which contains `service\server.py` and `start.vbs`.

## The OCR engine reports missing model files

Download the models:

```powershell
scripts\download-models.ps1
```

The default location is
`%LOCALAPPDATA%\zdsr-local-ocr\service\models\ppocrv6`. If you use another
directory, set `ocr.model_dir` in `config.json`; relative paths are resolved
against the service directory.

The dictionary file `ppocrv6_dict.txt` is required for recognition.

## OCR is slow or uses the CPU

Check which providers ONNX Runtime sees:

```powershell
python -c "import onnxruntime; print(onnxruntime.get_available_providers())"
```

`CUDAExecutionProvider` must be in the list. If it is missing:

- Install `onnxruntime-gpu`, not `onnxruntime`.
- Install a CUDA runtime compatible with the ONNX Runtime version.
- The service adds `site-packages\nvidia\*\bin` to the DLL search path. If
  you installed the CUDA libraries elsewhere, add that directory to `PATH`.
- Update the NVIDIA driver.

If the GPU is busy and memory allocation fails, the service falls back to
CPU. Lower `ocr.limit_side` or `ocr.gpu_mem_mb`, or set
`ocr.cpu_fallback` to `false` to see the original error.

## ZDSR does not list the engines

- The DLLs must be in the exact directories:

  ```text
  <ZDSR>\addins\OCR\LocalOCRAddin\LocalOCRAddin.dll
  <ZDSR>\addins\Translation\LocalTranslationAddin\LocalTranslationAddin.dll
  ```

- The addins are 32-bit (`x86`) and target .NET Framework 4.8. A 64-bit
  build will not load.
- Restart ZDSR after installing. ZDSR locks the DLLs while it is running.
- Check ZDSR's own log for addin load errors.

## Translation does nothing

ZDSR may still be using its built-in translation engine. Open ZDSR's
translation engine settings, choose `本地翻译`, add the language pair
(for example automatic to Chinese) and set it as the default.

The selected engine is recorded in ZDSR's `translation.json` under the
user data directory (`bDefault`), not in `main.ini`. Changing the engine in
the ZDSR settings is the supported way.

## Connection reset (WinError 10054)

The local backend may restart while a model loads or while it switches
models. The service retries with backoff and opens a new connection for each
attempt. The addins also retry a request that fails before any response.

If the error persists:

- Make sure only one copy of the service is running. Run
  `scripts\restart-service.ps1`.
- If you use LM Studio, check that its local server is enabled and the model
  is loaded.
- Avoid running another client that repeatedly switches the same backend
  model at the same time.

## Context overflow

The service splits long text into chunks of `chunk_tokens` (default 700).
If you see context errors, lower `chunk_tokens` or raise the backend context
size (`context` for the `llama-server` backend; the model context setting in
LM Studio for the `openai` backend).

## The model is slow or does not load

- Check `model_path` or the LM Studio model id in `config.json`.
- For the `llama-server` backend, confirm that `llama-server.exe` supports
  the model format and that the GPU has enough memory.
- The first request after an idle period includes model loading time.
- With the `llama-server` backend, the service stops the model after
  `idle_minutes` of inactivity to free memory.
- A llama.cpp build must support your GPU architecture. Very new NVIDIA
  GPUs need a recent CUDA build.

## The translation addin reports a timeout

The addin waits up to 180 seconds. Very large documents can exceed this.
Split the text into smaller selections, or raise `chunk_tokens` carefully
while keeping it inside the model context.

## Proxy interference

The addins and the service talk to `127.0.0.1` and bypass the system proxy.
If you use a system-wide proxy, make sure localhost is in its bypass list.

## Logs

- `logs/service.log` - one line per OCR/translation request, timings and
  errors. The file is rotated to `service.log.old` at 2 MB.
- `logs/llama-server.log` - output from the llama-server process.
- ZDSR's own log - addin load errors.

When the service is started with `pythonw.exe`, it has no console window, so
the log file is the place to look.
