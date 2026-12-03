# Local service API

The service listens on `127.0.0.1:26610` by default. It accepts and returns
UTF-8 text. It never contacts a remote server unless you configure a remote
OpenAI-compatible translation backend.

## GET /health

Returns `ok` with HTTP 200 when the service is running.

## POST /ocr

Recognise text in an image.

Query parameters:

| Name | Values | Default | Meaning |
|---|---|---|---|
| `fmt` | `tsv`, `json` | `json` | Response format |
| `filter` | `1`, `0` | `1` | Apply `filter.txt` and the `filter` config section |
| `stable` | `1`, `0` | `1` | Stabilise continuous recognition output |
| `translate` | a language code | none | Translate the recognised lines into this language |

Request body: the image bytes (PNG, JPEG or BMP), with any image content
type. The ZDSR addin sends BMP because it is faster to encode and decode
locally.

### TSV response

One line per text line:

```text
x<TAB>y<TAB>width<TAB>height<TAB>text
```

Tabs and newlines inside the text are replaced with spaces. Coordinates are
in pixels relative to the submitted image.

### JSON response

```json
{
  "lines": [
    {"text": "Example", "box": [10, 20, 300, 40], "score": 0.98}
  ],
  "ms": 231
}
```

`box` is `[x, y, width, height]`. `score` is the minimum OCR confidence of
the boxes merged into that line.

### Filtering

When `filter=1`, rules in `filter.txt` are applied. See
[OCR](OCR.md#filtering) for the rule syntax.

### Stabilisation

When `stable=1` and `subtitle.enabled` is true, output from repeated calls
is stabilised. See [OCR](OCR.md#continuous-recognition).

### Translation

When `translate` is set, lines that contain text in another script are
translated together. All-Chinese lines are kept unchanged when translating
into Chinese. If the translated text has the same number of lines as the
input, each line keeps its box; otherwise the translated text is returned as
one block covering the translated lines.

## POST /translate

Query parameters:

| Name | Values | Default | Meaning |
|---|---|---|---|
| `src` | `AUTO`, `CHS`, `CHT`, `CHYUE`, `ENG`, `JPN`, `KOR`, `FRA`, `DEU`, `RUS`, `ESN`, `PTG`, `ITA`, `TH`, `TRK`, `PLK` | `AUTO` | Source language |
| `dst` | same list, without `AUTO` | `CHS` | Target language |

Request body: the text to translate, UTF-8,
`Content-Type: text/plain; charset=utf-8`.

Response: the translated text, UTF-8, HTTP 200. On failure the service
returns HTTP 500 and a short error message.

Example:

```text
POST /translate?src=ENG&dst=CHS
Content-Type: text/plain; charset=utf-8

The weather will improve tomorrow.
```

## Long text

Text longer than `chunk_tokens` (default 700 estimated tokens) is split at
line and sentence boundaries, translated chunk by chunk, and joined with
newlines. This keeps every request inside the model context and avoids
context-overflow errors. The chunk size is set in `config.json`.

## Glossary

If `glossary.txt` exists next to `config.json`, lines in the form
`source<TAB>target` are used as hints. An entry is only sent when its source
text appears in the chunk being translated. The file is re-read when its
modification time changes.

## Language codes

`AUTO` is accepted for `src` only. The service maps the remaining codes to
language names for the prompt; unknown targets fall back to Chinese for
Chinese-target requests and English otherwise.

## Errors

HTTP 400 means the image could not be decoded. HTTP 500 means OCR or
translation failed; the response body contains the error message. The
service also writes a line to the `logs` folder inside the service
directory (`service\logs\service.log` under the install root) for every
request and error.

## Privacy

The service binds to `127.0.0.1` only. Images and text are not sent anywhere
by the service itself. If you set the `openai` backend to a remote URL, text
leaves the machine; that is outside the local-only design.
