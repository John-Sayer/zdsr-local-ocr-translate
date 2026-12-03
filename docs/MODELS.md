# Models

The repository does not bundle model weights. Both OCR and translation
models are downloaded separately.

## OCR models

The service expects these files in `ocr.model_dir`
(`models/ppocrv6` by default). Both `small` and `medium` were tested; the
default is `small`.

```text
PP-OCRv6_det_small.onnx     about 9.9 MB
PP-OCRv6_rec_small.onnx     about 21.2 MB
ppocrv6_dict.txt            about 75 KB
```

For the `medium` size:

```text
PP-OCRv6_det_medium.onnx    about 62.1 MB
PP-OCRv6_rec_medium.onnx    about 76.6 MB
ppocrv6_dict.txt            about 75 KB
```

Download the `small` models into the installed service:

```powershell
scripts\download-models.ps1
```

The default destination is
`%LOCALAPPDATA%\zdsr-local-ocr\service\models\ppocrv6`. Download the
`medium` models with:

```powershell
scripts\download-models.ps1 -Size medium
```

Then set `"size": "medium"` in `config.json`.

To download manually, the files are published in the RapidOCR ModelScope
repository:

- <https://modelscope.cn/models/RapidAI/RapidOCR>
- Detection: `onnx/PP-OCRv6/det/PP-OCRv6_det_<size>.onnx`
- Recognition: `onnx/PP-OCRv6/rec/PP-OCRv6_rec_<size>.onnx`
- Dictionary: `paddle/PP-OCRv6/rec/PP-OCRv6_rec_small/ppocrv6_dict.txt`

Licence: PP-OCRv6 is published by the PaddleOCR project under Apache-2.0
and redistributed by RapidOCR. RapidOCR itself is Apache-2.0.

## Translation model

The service does not hardcode a model. It reads the backend and model from
`config.json`, so replacing the model does not require code changes.

The tested model is Tencent Hunyuan Hy-MT3-1.8B, Q8_0 quantisation:

- Model card: <https://huggingface.co/tencent/Hy-MT3-1.8B>
- GGUF files: <https://huggingface.co/tencent/Hy-MT3-1.8B-GGUF>
- ModelScope: <https://modelscope.cn/models/Tencent-Hunyuan/Hy-MT3-1.8B-GGUF>
- Licence: Apache-2.0
- Tested file: `Hy-MT3-1.8B-Q8_0.gguf` (about 1.91 GB)
- Other GGUF size: Q4_K_M about 1.35 GB, estimated to work but not tested
- Maximum context: 8192 tokens
- Languages: 102

The service uses this prompt for Chinese targets:

```text
将以下文本翻译为{target}，注意只需要输出翻译后的结果，不要额外解释：
```

It sends `temperature` (default 0.2 for stable screen-reader output),
`top_p` (0.6) and `max_tokens` (1024). A dedicated translation model usually
gives better results than a general chat model.

Memory: Q8_0 needs about 2 GB of GPU memory. Q4_K_M needs about 1.4 GB and
is estimated to work, but was not tested. CPU inference works but is slower.

## Use it with LM Studio (openai backend)

1. Download a GGUF file.
2. Put it in LM Studio's model directory and load it.
3. Enable LM Studio's local server (default `http://127.0.0.1:1234`).
4. In `service/config.json`:

   ```json
   {
     "backend": "openai",
     "base_url": "http://127.0.0.1:1234",
     "model": "the model id shown by LM Studio"
   }
   ```

5. Start the service and translate a short sentence.

LM Studio is estimated to work through its OpenAI-compatible backend but
was not tested.

## Use it with llama-server

1. Download a GGUF file and a llama.cpp build.
2. In `service/config.json`:

   ```json
   {
     "backend": "llama-server",
     "llama_server": "C:\\path\\to\\llama-server.exe",
     "model_path": "C:\\path\\to\\Hy-MT3-1.8B-Q8_0.gguf",
     "context": 2048
   }
   ```

   `context` can be raised to 8192 if the GPU has enough memory. A smaller
   context saves memory; the service splits long text anyway.

3. Start the service. It launches llama-server on demand and stops it after
   `idle_minutes` of inactivity.

The tested llama.cpp build is b11461 (CUDA 13.4). The service writes
llama-server output to `service\logs\llama-server.log`
and its PID to `service\llama-server.pid`, both under the install root.

## Use another model

No code changes are needed.

- **openai backend** - load any chat model in LM Studio or another
  OpenAI-compatible server, then set `model` to its model id.
- **llama-server backend** - point `model_path` at any compatible GGUF chat
  model and set `context` to its maximum context.

If the model has a smaller context, lower `chunk_tokens`.

After changing the model, restart the service and test:

1. A short sentence.
2. A long paragraph (to exercise chunking).
3. A sentence containing a glossary term.
