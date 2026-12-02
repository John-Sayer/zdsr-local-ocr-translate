# Dependencies

## Runtime

| Component | Version | Required | License | Notes |
|---|---|---|---|---|
| Windows | 10 or 11, x64 | Yes | Proprietary | The addins are 32-bit .NET Framework DLLs. |
| ZDSR | A version with OCR and translation addin support | Yes | Proprietary | Not included. Install it separately. |
| Python | 3.10 or newer | Yes | PSF | The service is written in Python. |
| RapidOCR | 3.9.x | Yes | Apache-2.0 | OCR pipeline. |
| ONNX Runtime | 1.20 or newer | Yes | MIT | `onnxruntime-gpu` for GPU, `onnxruntime` for CPU. |
| Pillow | 10 or newer | Yes | HPND | Image decoding. |
| NumPy | 1.24 or newer | Yes | BSD-3-Clause | Array conversion. |
| NVIDIA driver and CUDA runtime | Compatible with ONNX Runtime | For GPU OCR | Proprietary | CPU OCR works without it. |
| LM Studio | Current release | One backend required | Proprietary | Optional. Provides an OpenAI-compatible local server. |
| llama.cpp | A build that supports your GGUF model | One backend required | MIT | Optional. Provides `llama-server.exe`. |
| Translation model | Any compatible chat model | Yes | Depends on the model | Not included. The tested model is Hy-MT3-1.8B, Apache-2.0. |

The tested Python package versions are RapidOCR 3.9.2, ONNX Runtime GPU
1.30.0, Pillow 12.3.0 and NumPy 2.5.3.

## Build (addins)

| Component | Version | Notes |
|---|---|---|
| .NET SDK | 6.0 or newer | Used by `scripts/build-addins.ps1`. |
| .NET Framework 4.8 targeting pack | 4.8 | The addins target `net48` and `x86`. |
| ZDSR SDK | From the ZDSR installation | `ZDSROCRAddin.dll` and `ZDSRTranslationAddin.dll`; not included. |
| Visual Studio | Optional | MSBuild can be used instead of `dotnet build`. |

The projects use a NuGet source configured in `addin/nuget.config`
(Huawei Cloud mirror) to fetch the .NET Framework 4.8 reference packages.

## Python packages

Install with:

```powershell
python -m pip install -r service\requirements.txt
```

The requirements install `rapidocr`, Pillow, NumPy and `onnxruntime-gpu`.
For a CPU-only installation, replace `onnxruntime-gpu` with
`onnxruntime>=1.20`.

## What is not included

- ZDSR SDK and binaries
- OCR model weights
- Translation model weights
- llama.cpp binaries
- LM Studio
- Any API keys or account credentials

## Network

The service listens on `127.0.0.1` only. The addins talk to
`127.0.0.1:26610`. There is no telemetry and no cloud call.

The model download script contacts ModelScope. If you point the `openai`
backend at a remote server, text will leave the machine; that is outside
the local-only design.
