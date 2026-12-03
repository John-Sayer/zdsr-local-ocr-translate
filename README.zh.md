# ZDSR 本地 OCR 与翻译

[English](README.md) | 简体中文

给争渡读屏用的本地 OCR 和本地翻译。两个插件都把活交给 `127.0.0.1` 上的同一个
小服务；使用本地后端时，图片和文字都不离开本机。

- **本地 OCR**：PP-OCRv6，经 RapidOCR 和 ONNX Runtime 运行，可选显卡加速，
  显卡不可用时自动改用 CPU。
- **本地翻译**：支持任意 OpenAI 兼容的本地后端，或由服务按需启动 llama.cpp
  的 `llama-server`。
- **一个服务**：OCR 插件和翻译插件共用同一个进程、配置和日志。

这个仓库把两个插件合在一起。只需要翻译的话，仍可使用独立的
[zdsr-local-translate](https://github.com/John-Sayer/zdsr-local-translate) 项目。

文档：[docs/](docs/)（接口、插件、OCR、模型、依赖、故障排查）。

## 状态

项目还在早期，接口和配置可能变化。

## 测试环境

在 Windows 11 x64 上实测：争渡读屏 26.7、Python 3.14.7、.NET SDK 10.0.401、
RapidOCR 3.9.2、ONNX Runtime GPU 1.30.0。翻译后端用 llama.cpp b11461 和
Hy-MT3-1.8B Q8_0，显卡是 NVIDIA GPU。

NVIDIA 显卡可选；CPU 也能 OCR，但慢一些。完整依赖版本见
[docs/DEPENDENCIES.md](docs/DEPENDENCIES.md)。其他版本可能能用，但没有实测。

## 快速开始

安装前先退出争渡：争渡运行时插件 DLL 被占用，复制会失败。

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

安装脚本会构建两个插件，把运行时装到 `%LOCALAPPDATA%\zdsr-local-ocr`，再把
插件复制到争渡目录。

编辑服务配置：

```text
%LOCALAPPDATA%\zdsr-local-ocr\service\config.json
```

设置翻译后端：

- **OpenAI 兼容**（LM Studio 或其他本地服务）：

  ```json
  {
    "backend": "openai",
    "base_url": "http://127.0.0.1:1234",
    "model": "服务里显示的模型 ID"
  }
  ```

- **llama-server**（由本服务启动和停止）：

  ```json
  {
    "backend": "llama-server",
    "llama_server": "C:\\path\\to\\llama-server.exe",
    "model_path": "C:\\path\\to\\translation-model.gguf"
  }
  ```

启动争渡，然后选择：

- OCR 引擎选 `本地OCR`；
- 翻译引擎选 `本地翻译`。

OCR 插件有四种类型：过滤 / 不过滤 / 翻译成中文 过滤 / 翻译成中文 不过滤。

## OCR 模型

`scripts\download-models.ps1` 会把 PP-OCRv6 `small` 模型（约 31 MB）下载到
已安装的服务目录。要更大的模型加 `-Size medium`。手动下载链接和许可证见
[docs/MODELS.md](docs/MODELS.md)。

## 配置

已安装的服务读取
`%LOCALAPPDATA%\zdsr-local-ocr\service\config.json`。仓库里的
`service/config.example.json` 只是模板，请改已安装的那份。

常用配置：

| 键 | 默认值 | 说明 |
|---|---|---|
| `port` | `26610` | 本地服务端口，插件固定用这个端口。 |
| `backend` | `openai` | `openai` 或 `llama-server`。 |
| `chunk_tokens` | `700` | 翻译长文本时的分块大小。 |
| `ocr.size` | `small` | `small` 或 `medium` OCR 模型。 |
| `ocr.use_cuda` | `true` | 有显卡时用显卡。 |
| `ocr.limit_side` | `960` | 识别前把图片最长边缩到这个值。 |
| `ocr.gpu_mem_mb` | `2048` | OCR 显存上限。 |
| `filter.min_chars` | `1` | 过滤时丢掉少于这么多字的行。 |
| `subtitle.enabled` | `true` | 连续识别时稳定输出。 |

`glossary.txt` 和 `filter.txt` 可选，改完自动重新读取。把对应的
`.example.txt` 复制到 `config.json` 旁边并改名即可。

## 文档

- [本地服务接口](docs/API.md)
- [插件细节](docs/ADDIN.md)
- [OCR](docs/OCR.md)
- [模型说明](docs/MODELS.md)
- [依赖清单](docs/DEPENDENCIES.md)
- [故障排查](docs/TROUBLESHOOTING.md)

## 隐私

服务只监听 `127.0.0.1`，没有遥测，也不调用云端。如果把 `openai` 后端指向远程
地址，文字会离开本机；那就不属于“只在本机”的设计了。

## 参与贡献

欢迎提交 issue 和 pull request。发布前请运行 `python tools/check_repo.py`。

## 免责声明

本项目是独立的第三方开源项目，与争渡读屏及其开发者没有隶属、背书或授权关系。
争渡是其权利人的商标。

仓库不包含争渡的二进制文件、SDK 文件、图标，也不包含任何绕过争渡授权机制的
代码。发布产物里也不能加入这些内容。

## 许可证

Apache-2.0。见 [LICENSE](LICENSE) 和 [NOTICE](NOTICE)。

争渡 SDK 是专有软件，不随仓库分发；构建和使用插件需要你本机安装并授权争渡读屏。
