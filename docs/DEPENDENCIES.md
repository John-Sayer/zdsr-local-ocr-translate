# Dependencies

## Runtime

| Component | Version | Required | License | Notes |
|---|---|---|---|---|
| Windows | 11 x64, tested 10.0.26300 | Yes | Proprietary | The addins are 32-bit .NET Framework DLLs. |
| ZDSR | 26.7 (tested; file version 1.7.3.0) | Yes | Proprietary | Not included. Install it separately. |
| Python | 3.14.7 (tested) | Yes | PSF | The service is written in Python. |
| RapidOCR | 3.9.2 (tested) | Yes | Apache-2.0 | OCR pipeline. |
| ONNX Runtime | 1.30.0, `onnxruntime-gpu` (tested) | Yes | MIT | GPU package. CPU-only installations can use `onnxruntime`; that path is not tested. |
| Pillow | 12.3.0 (tested) | Yes | HPND | Image decoding. |
| NumPy | 2.5.3 (tested) | Yes | BSD-3-Clause | Array conversion. |
| OpenCV | 5.0.0.93 (tested) | Installed by RapidOCR | Apache-2.0 | Image processing. |
| NVIDIA driver and CUDA runtime | CUDA 13.4 runtime from the `nvidia-*` pip packages (tested) | For GPU OCR | Proprietary | CPU OCR works without it. |
| LM Studio | Estimated (not tested) | One backend required | Proprietary | Optional. Provides an OpenAI-compatible local server. |
| llama.cpp | b11461, CUDA 13.4 build (tested) | One backend required | MIT | Optional. Provides `llama-server.exe`. |
| Translation model | Hy-MT3-1.8B Q8_0 (tested) | Yes | Apache-2.0 | Not included. |

The tested configuration was Windows 11 Pro for Workstations 10.0.26300,
ZDSR 26.7, Python 3.14.7, .NET SDK 10.0.401, RapidOCR 3.9.2, ONNX
Runtime GPU 1.30.0, Pillow 12.3.0, NumPy 2.5.3, OpenCV 5.0.0.93, llama.cpp
b11461 (CUDA 13.4) and Hy-MT3-1.8B Q8_0 on an NVIDIA GPU.

## Estimated compatibility

Windows 10, Python 3.10-3.13, .NET SDK 6-9, other recent ZDSR 26.x builds,
and adjacent OCR dependency versions (RapidOCR 3.9.x, ONNX Runtime GPU
1.20-1.29, Pillow 10-11, NumPy 1.24-2.4, OpenCV 4.5-4.x) are expected to
work but were not tested. LM Studio and Hy-MT3-1.8B Q4_K_M are also expected
to work but were not tested.

## Build (addins)

| Component | Version | Notes |
|---|---|---|
| .NET SDK | 10.0.401 (tested) | Used by `scripts/build-addins.ps1`. |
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

The requirements pin the tested versions:
`rapidocr==3.9.2`, `pillow==12.3.0`, `numpy==2.5.3`,
`opencv-python==5.0.0.93` and `onnxruntime-gpu==1.30.0`. The pins target
Python 3.14.7; other Python versions may need different package versions.

For a CPU-only installation, replace `onnxruntime-gpu` with `onnxruntime`.
This is estimated to work but was not tested with the standalone CPU
package.

## What is not included

- ZDSR SDK and binaries
- ZDSR icons and official assets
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
