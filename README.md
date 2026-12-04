# 争渡读屏本地 OCR 与翻译插件（zdsr-local-ocr-translate）

简体中文 | [English](README.en.md)

这是一套给争渡读屏用的**本地图片识字（OCR）和本地翻译**插件。

装好之后，你在争渡里识图、认字幕或者翻译外文，都会由你自己电脑上的本地模型来完成：只要用的是本地翻译模型，图片和文字都不会传到网上，也不用按次买接口额度。

> **只需要翻译、不需要识图？**  
> 如果你只需要文字翻译，不想折腾 OCR 和 Python 依赖包，可以直接用独立的翻译版：[zdsr-local-translate](https://github.com/John-Sayer/zdsr-local-translate)。

---

## 它能帮你做什么

- **离线图片识字（本地 OCR）**：基于 PP-OCRv6（通过 RapidOCR 和 ONNX Runtime 运行）。电脑有 NVIDIA 独立显卡时会自动用显卡加速，识别很快；没有显卡也能自动退回 CPU 运行。
- **识图同时直接翻译**：OCR 插件内置了四种模式，既可以只认原文，也可以认完直接翻成中文；还支持按自己写的规则过滤掉无用干扰行。
- **离线文字翻译（本地翻译）**：既可以对接 LM Studio 等本地 OpenAI 兼容服务，也可以让插件按需自动启动和关闭 llama.cpp 的 `llama-server`，平时不占显存。
- **一套服务管两个插件**：OCR 插件和翻译插件共用本机 `127.0.0.1:26610` 上的同一个后台小服务，共用一份配置文件和日志，省心好维护。
- **双栏识别**：左右分栏的文档、网页、列表加详情页，会先读完左栏再读右栏，不会把两栏的文字串成一句。
- **阅读顺序整理**：同一行的碎片会自动拼成一句，再按从上到下、从左到右的顺序输出，不会跳来跳去。
- **过滤干扰文字**：能去掉水印、版本号、帧率、固定按钮文字这类无用内容；可以按包含文字、正则、删除片段、纠正错字四种规则过滤，也能按行太短或字号太大丢掉。
- **连续识别稳定**：看视频或字幕时，等文字稳定后再读，不反复重读同一句；状态栏这类常驻文字不重复读；画面变空时不会残留上一屏。

---

## 动手前需要准备什么

这是一个早期开源项目，后续配置项和接口还可能会调整。开始安装前，请先确认电脑上具备这些条件：

- **系统与读屏**：64 位 Windows 10 或 Windows 11，以及已安装并正常授权的争渡读屏（需要支持 OCR 和翻译插件）。
- **基础开发工具**：Python 3（用于运行本地服务）、.NET SDK 与 .NET Framework 4.8 Targeting Pack（仅在编译两个插件 DLL 时用到）。
- **硬件说明**：NVIDIA 显卡不是必须的，纯 CPU 也能跑 OCR，只是速度会慢一些。
- **翻译后端（二选一）**：
  - 方案 A：使用 **LM Studio**（或其他兼容 OpenAI 接口的本地模型软件），在里面加载一个翻译模型并打开本地服务器。
  - 方案 B：下载 **llama.cpp**（内含 `llama-server.exe`）和一个 GGUF 格式的翻译模型文件，由本插件自动拉起并在闲置后自动关闭。

### 我们的实测环境

以下环境经过完整实测；其他相近版本通常也能用，但未逐一测试：

- 系统：Windows 11 x64
- 争渡读屏：26.7
- 运行与编译环境：Python 3.14.7、.NET SDK 10.0.401
- OCR 依赖：RapidOCR 3.9.2、ONNX Runtime GPU 1.30.0（NVIDIA 显卡）
- 翻译后端：llama.cpp b11461 + 腾讯混元 Hy-MT3-1.8B（Q8_0 量化）

完整的依赖清单与许可证见 [docs/DEPENDENCIES.md](docs/DEPENDENCIES.md)。

---

## 一步一步安装

> **注意**：开始前请**先完全退出争渡读屏**。争渡运行期间会占用插件 DLL 文件，不退出会导致安装复制失败。第一次识图会等模型加载，之后会快；模型没下好时，翻译功能仍然能用。

### 第一步：下载代码并安装 Python 依赖

打开 PowerShell，依次运行下面四条命令（会拉取代码、建一个独立的 `.venv` 虚拟环境并装好 OCR 需要的包）：

```powershell
git clone https://github.com/John-Sayer/zdsr-local-ocr-translate.git
cd zdsr-local-ocr-translate

py -3 -m venv .venv
.venv\Scripts\python -m pip install -r service\requirements.txt
```

### 第二步：编译并安装两个插件

继续在 PowerShell 中运行安装脚本。如果你的争渡读屏没有装在默认路径，把下面 `-ZdsrDir` 后面的路径改成你实际的争渡安装目录：

```powershell
powershell -NoProfile -File scripts\install.ps1 `
    -ZdsrDir "C:\Program Files (x86)\zdsr\zdsr" `
    -PythonExe ".venv\Scripts\pythonw.exe"
```

这条命令会自动帮你做三件事：编译两个插件、把后台服务安装到 `%LOCALAPPDATA%\zdsr-local-ocr`、把编译好的两个插件复制到争渡的插件目录里。

### 第三步：下载 OCR 模型

运行模型下载脚本，默认会把轻量版 PP-OCRv6 `small` 模型（约 31 MB）下到已安装的服务目录里：

```powershell
powershell -NoProfile -File scripts\download-models.ps1
```

如果你想要识别小字更准的大号模型，可以加上 `-Size medium` 参数重新下载，再去配置文件里把 `ocr.size` 改成 `medium`。手动下载地址和模型协议见 [docs/MODELS.md](docs/MODELS.md)。

### 第四步：配置翻译模型

用记事本打开安装好的配置文件（注意：改的是下面这份已安装的文件，不是代码仓库里的 `config.example.json` 模板）：

```text
%LOCALAPPDATA%\zdsr-local-ocr\service\config.json
```

根据你选的翻译方式，修改文件里对应的几项：

- **如果你用 LM Studio（或其它 OpenAI 兼容本地服务）**：把 `backend` 设为 `"openai"`，填上本地服务地址和你在软件里看到的模型 ID：

```json
{
  "backend": "openai",
  "base_url": "http://127.0.0.1:1234",
  "model": "这里填 LM Studio 里显示的模型 ID"
}
```

- **如果你用 llama-server（让插件自己按需启停）**：把 `backend` 设为 `"llama-server"`，填上 `llama-server.exe` 和 `.gguf` 模型文件的完整路径（注意 JSON 里反斜杠要写双斜杠 `\\`）：

```json
{
  "backend": "llama-server",
  "llama_server": "C:\\path\\to\\llama-server.exe",
  "model_path": "C:\\path\\to\\translation-model.gguf"
}
```

### 第五步：在争渡读屏里启用

重新启动争渡读屏，在争渡设置里分别切换引擎：

- **OCR 引擎**：选择 **`本地OCR`**。
- **翻译引擎**：选择 **`本地翻译`**，按需要添加语言组合并设为默认。

`本地OCR` 提供了四种识别类型，使用争渡的切换识别类型快捷键就能按需切换：

- **过滤**：识别原文，并按规则去掉杂项行。
- **不过滤**：原样输出识别到的全部文字。
- **翻译成中文 过滤**：先过滤杂项，再把外文直接翻译成中文。
- **翻译成中文 不过滤**：不过滤，直接把识别到的外文翻译成中文。

---

## 常用配置与实用小功能

配置文件路径为 `%LOCALAPPDATA%\zdsr-local-ocr\service\config.json`。最常调整的几项如下：

| 配置项 | 默认值 | 作用说明 |
|---|---|---|
| `port` | `26610` | 本地服务监听端口，两个插件固定连接这个端口 |
| `backend` | `openai` | 翻译后端类型，填 `openai` 或 `llama-server` |
| `chunk_tokens` | `700` | 翻译长文字时每段大约切多少 token，避免超长报错 |
| `ocr.size` | `small` | OCR 模型规格，可选 `small` 或 `medium` |
| `ocr.use_cuda` | `true` | 是否优先用 NVIDIA 显卡跑 OCR |
| `ocr.limit_side` | `960` | 识别前把图片最长边缩到多少像素，越小越快、越大看小字越清 |
| `ocr.gpu_mem_mb` | `2048` | 给 OCR 分配的显存上限（单位 MB） |
| `filter.min_chars` | `1` | 开启过滤时，丢掉少于这么多个字的短行 |
| `subtitle.enabled` | `true` | 连续识别字幕时稳定输出，减少反复重读 |

### 术语表与过滤规则（可选）

在 `config.json` 同目录下，已经放了两份示例文件：

- **自定义术语表**：把 `glossary.example.txt` 复制改名为 `glossary.txt`，可以固定某些专有名词的译法。
- **自定义 OCR 过滤规则**：把 `filter.example.txt` 复制改名为 `filter.txt`，可以屏蔽水印、版本号、帧率等干扰文字。

这两个文件都是改完保存就自动生效，不需要重启服务。

---

## 进阶文档

如果你想了解接口细节、换其他翻译模型，或者安装使用中遇到了报错，可以继续看 `docs` 目录下的英文详细文档：

- [本地服务 HTTP 接口（docs/API.md）](docs/API.md)
- [争渡插件说明与手动构建（docs/ADDIN.md）](docs/ADDIN.md)
- [OCR 引擎、排版排序与字幕防抖说明（docs/OCR.md）](docs/OCR.md)
- [OCR 与翻译模型下载及参数说明（docs/MODELS.md）](docs/MODELS.md)
- [依赖版本与许可证清单（docs/DEPENDENCIES.md）](docs/DEPENDENCIES.md)
- [常见问题与故障排查（docs/TROUBLESHOOTING.md）](docs/TROUBLESHOOTING.md)

---

## 隐私说明

本地服务只监听本机回环地址 `127.0.0.1`，没有任何统计上报，也不会主动把你的截图或文本发往任何云端服务器。

如果你自己把 `openai` 后端的 `base_url` 改成了远程在线接口，文字就会发到你填的那个远程服务器，这就不再属于“纯本地运行”范围，请自行注意数据安全。

## 参与贡献

欢迎提交 Issue 反馈问题或提交 Pull Request 改进代码。提交改动前，请运行一次 `python tools/check_repo.py` 做发布前检查。

## 免责声明

本项目是独立的第三方开源项目，与争渡读屏及其开发商（之多科技）没有任何隶属、背书或官方授权关系。“争渡”和“ZDSR”是其权利人的商标。

本仓库不包含任何争渡读屏的二进制文件、SDK 文件或图标，也不包含任何绕过争渡软件授权机制的代码；任何打包或发布产物中也不得加入这些内容。

## 开源许可证

本项目采用 **Apache-2.0** 协议开源，详情见 [LICENSE](LICENSE) 和 [NOTICE](NOTICE)。

争渡读屏及其插件 SDK 属于专有软件，不随本仓库分发。构建和使用本插件需要你在本机合法安装并授权使用争渡读屏。
