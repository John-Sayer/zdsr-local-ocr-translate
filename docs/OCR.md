# OCR

## Engine

The service uses PP-OCRv6 through RapidOCR and ONNX Runtime. Detection and
recognition models are loaded from `ocr.model_dir` (`models/ppocrv6` by
default). Two model sizes are supported:

- `small` - about 31 MB of model files, about 1 GB of GPU memory, roughly
  0.2-0.3 seconds for a 1920x1080 screenshot on a mid-range NVIDIA GPU.
- `medium` - about 139 MB of model files, more accurate on small text, and
  uses about 2.6 GB of GPU memory at a 1280-pixel longest edge.

The default is `small` with `limit_side` 960. The longest image edge is
scaled down to this value before detection. Lower values are faster and use
less memory; raise it to 1280 when small text is missed.

## GPU and CPU

`ocr.use_cuda` enables the CUDA execution provider. The engine adds the
CUDA and cuDNN DLL directories installed by the `nvidia-*` Python packages
to the DLL search path, because ONNX Runtime otherwise falls back to CPU
silently.

If a GPU OCR call fails, the service rebuilds the engine once to clear a
fragmented memory pool. If that also fails and `ocr.cpu_fallback` is true,
the request is retried on the CPU. CPU recognition is slower (roughly one
second for a full screenshot) but does not need GPU memory.

Memory limits:

- `ocr.gpu_mem_mb` caps the ONNX Runtime GPU arena. The default is 2048.
  A value of 1024 may be too small for a full-screen image.
- `ocr.limit_side` is the main lever for memory and speed.

## Reading order

Detected boxes are first merged into visual lines:

- vertical overlap must exceed half the line height;
- horizontal gap must not exceed 1.5 line heights.

The gap limit prevents two columns from being joined into one sentence.

Lines are then sorted:

1. A two-column layout is detected when there is a full-height vertical
   gutter, both sides have at least three lines, the sides overlap
   vertically, and both sides share a left edge. The left column is read
   first, then the right column. Content above and below the columns is read
   before and after them.
2. Otherwise, lines are grouped into paragraphs. Lines with no more than one
   line height of vertical gap and horizontal overlap belong to the same
   paragraph. Paragraphs are read top to bottom, and side-by-side paragraphs
   left to right.

A right-aligned chat layout is not treated as two columns because its left
edge is ragged.

## Filtering

`filter.txt` supports four rule types:

| Rule | Effect |
|---|---|
| `text` | Drop the whole line if it contains this text (case-insensitive). |
| `re:PATTERN` | Drop the whole line if the regular expression matches. |
| `del:PATTERN` | Remove the matched part and keep the rest. |
| `rep:WRONG=>RIGHT` | Replace a recurring OCR error. |

Lines starting with `#` are comments. The file is re-read when it changes,
so no restart is needed.

The `filter` section of `config.json` adds:

- `min_chars` - drop lines with fewer word characters than this. The
  default is 1, which keeps single-character lines.
- `big_ratio` - drop lines whose characters are larger than this multiple
  of the main text. The reference is the median character size of the three
  longest lines. `0` disables this rule.

Filtering is optional. Use the `不过滤` addin subtype to compare.

## Continuous recognition

Some ZDSR OCR modes call the addin repeatedly while the screen changes.
Raw OCR output flickers: text appears one character at a time, punctuation
comes and goes, and static labels are returned on every frame.

The stabiliser in `stabilizer.py`:

1. Treats a result that is almost identical to the last committed result as
   OCR jitter and returns the previous output. The default similarity is
   `subtitle.same_ratio` (0.85), with a length difference below three
   characters.
2. Requires new text to remain unchanged for `subtitle.stable_s` (0.6
   seconds) before accepting it.
3. Treats a gap longer than `subtitle.stream_gap_s` (2 seconds) as a single
   manual OCR request and returns immediately.
4. Tracks line positions across frames. A line that stays in the same place
   across several content updates is no longer read. Lines directly next to
   new content are still read, which keeps a name attached to a new line.

Set `subtitle.enabled` to `false`, or pass `stable=0`, to disable this.

## First request

The OCR engine is loaded lazily in a background thread when the service
starts. The first OCR request after a restart may wait for the model to
load; later requests are fast. If the models are missing, the service still
starts and translation still works; the OCR request returns an error
explaining which model file is missing.
