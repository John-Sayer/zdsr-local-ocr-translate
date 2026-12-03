# ZDSR addins

The repository contains two addins for ZDSR:

- `LocalOCRAddin` implements the OCR addin interface.
- `LocalTranslationAddin` implements the translation addin interface.

Both are 32-bit .NET Framework 4.8 DLLs and both talk to the same local
service.

The ZDSR SDK DLLs are proprietary and are **not** included in this
repository. You need a working ZDSR installation to build the addins. This
is an independent third-party project and is not affiliated with or
authorized by ZDSR.

## OCR addin

Reference `ZDSROCRAddin.dll` from the ZDSR installation directory and
implement `ZDSR.OCRAddin.IOCRAddin`:

- `Name` - the engine name shown in ZDSR (`本地OCR`).
- `Type` - the current subtype name.
- `Initial()` - called when the addin loads.
- `ChangeType(bool bReset)` - cycle through the subtypes.
- `OCR(Image img, bool bNeedRect)` - return the recognised lines.

The addin provides four subtypes:

1. `过滤` - filter the OCR output.
2. `不过滤` - return every recognised line.
3. `翻译成中文 过滤` - filter, then translate into Chinese.
4. `翻译成中文 不过滤` - translate into Chinese without filtering.

Images are sent as BMP. At 2560x1440, PNG encoding takes about 110 ms and
decoding about 40 ms; BMP takes about 8 ms and 6 ms. The image stays in
local memory.

The OCR request timeout is 30 seconds. Recognition normally takes a fraction
of a second; the timeout mainly covers the first request while the model
loads.

## Translation addin

Reference `ZDSRTranslationAddin.dll` and implement
`ZDSR.TranslationAddin.ITranslationAddin`:

- `Name` - the engine name shown in ZDSR (`本地翻译`).
- `Initial()` - called when the addin loads.
- `GetSupportedLanguages()` - the language codes the engine accepts.
- `Translate(src, dest, text)` - return the translated string.

The addin forwards the text to `POST /translate` on the local service. It
does not call any internal ZDSR interface beyond the documented addin
interface.

The translation request timeout is 180 seconds. Long documents are split
into chunks by the service.

## Build

Requirements: Windows, .NET SDK 10.0.401 (tested), the .NET Framework 4.8
targeting pack, and ZDSR 26.7 (tested).

```powershell
scripts\build-addins.ps1 -ZdsrDir "C:\Program Files (x86)\zdsr\zdsr"
```

Build output goes to
`%LOCALAPPDATA%\zdsr-local-ocr-build\<project>`, not into the repository.

The projects target `net48` and `x86`, matching the ZDSR process. Both
projects include `addin\Common\LocalService.cs`; there is no separate common
assembly to deploy.

## Install

Exit ZDSR first; the DLLs are locked while ZDSR is running.

```powershell
scripts\install.ps1 -ZdsrDir "C:\Program Files (x86)\zdsr\zdsr"
```

The script:

1. Builds both addins if needed.
2. Copies the runtime service to `%LOCALAPPDATA%\zdsr-local-ocr`.
3. Creates `service\config.json` from the example if it does not exist.
4. Records the Python interpreter in `python_path.txt`.
5. Copies the DLLs into `addins\OCR\LocalOCRAddin` and
   `addins\Translation\LocalTranslationAddin` under the ZDSR directory.
6. Writes `service_root.txt` next to each DLL, pointing at the installed
   runtime directory.
7. Copies `start.vbs` to the runtime directory so the addins can start the
   service.

Then install the Python dependencies into the interpreter recorded in
`python_path.txt`:

```powershell
python -m pip install -r service\requirements.txt
```

If you use a virtual environment, pass its interpreter to the installer:

```powershell
scripts\install.ps1 -ZdsrDir "C:\Program Files (x86)\zdsr\zdsr" `
    -PythonExe ".venv\Scripts\pythonw.exe"
```

## Engine names in ZDSR

After installation, ZDSR should list:

- `本地OCR` in the OCR engine list.
- `本地翻译` in the translation engine list.

Choose them in ZDSR's settings. If they do not appear, check the directory
names and the DLL bitness; see [Troubleshooting](TROUBLESHOOTING.md).
