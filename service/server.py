#!/usr/bin/env python3
"""Local OCR and translation service for the ZDSR screen reader.

The ZDSR OCR addin sends an image to ``POST /ocr`` and the translation addin
sends text to ``POST /translate``.  Both talk to this one process on
``127.0.0.1``; no text or image leaves the machine.

OCR uses PP-OCRv6 through RapidOCR and ONNX Runtime.  Translation uses any
OpenAI-compatible chat endpoint, or a llama.cpp ``llama-server`` started on
demand by this service.
"""

from __future__ import annotations

import io
import json
import os
import re
import socket
import subprocess
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from filters import LineFilter
from stabilizer import Stabilizer

ROOT = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(ROOT, "config.json")
GLOSSARY_PATH = os.path.join(ROOT, "glossary.txt")
FILTER_PATH = os.path.join(ROOT, "filter.txt")
LOG_DIR = os.path.join(ROOT, "logs")
LOG_PATH = os.path.join(LOG_DIR, "service.log")

NOPROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))

DEFAULTS = {
    "port": 26610,
    # Translation backend: "openai" or "llama-server".
    "backend": "openai",
    "base_url": "http://127.0.0.1:1234",
    "model": "local-model",
    "api_key": "",
    "llama_server": "",
    "model_path": "",
    "internal_port": 26611,
    "context": 2048,
    "chunk_tokens": 700,
    "temperature": 0.2,
    "top_p": 0.6,
    "max_tokens": 1024,
    "request_timeout": 180,
    "idle_minutes": 10,
    "preload": False,
    "ocr": {
        "model_dir": "models/ppocrv6",
        "size": "small",
        "cpu_size": "small",
        "use_cuda": True,
        "gpu_mem_mb": 2048,
        "limit_side": 960,
        "cpu_fallback": True,
        "min_score": 0.6,
        "upscale_below": 0,
    },
    "filter": {
        "min_chars": 1,
        "big_ratio": 0,
    },
    "subtitle": {
        "enabled": True,
        "stream_gap_s": 2.0,
        "same_ratio": 0.85,
        "stable_s": 0.6,
    },
}

LANG = {
    "CHS": "中文", "CHT": "繁体中文", "CHYUE": "粤语",
    "ENG": "英语", "JPN": "日语", "KOR": "韩语",
    "FRA": "法语", "DEU": "德语", "RUS": "俄语",
    "ESN": "西班牙语", "PTG": "葡萄牙语", "ITA": "意大利语",
    "TH": "泰语", "TRK": "土耳其语", "PLK": "波兰语",
}
LANG_EN = {
    "ENG": "English", "CHS": "Chinese", "CHT": "Traditional Chinese",
    "JPN": "Japanese", "KOR": "Korean", "FRA": "French", "DEU": "German",
    "RUS": "Russian", "ESN": "Spanish", "PTG": "Portuguese",
    "ITA": "Italian", "TH": "Thai", "TRK": "Turkish", "PLK": "Polish",
}

RETRY_DELAYS = (1, 2, 4, 8, 16)


def log(message: str) -> None:
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {message}"
    print(line, flush=True)
    try:
        os.makedirs(LOG_DIR, exist_ok=True)
        if os.path.exists(LOG_PATH) and os.path.getsize(LOG_PATH) > 2 * 1024 * 1024:
            os.replace(LOG_PATH, LOG_PATH + ".old")
        with open(LOG_PATH, "a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    except OSError:
        pass


def _deep_update(base: dict, override: dict) -> None:
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            _deep_update(base[key], value)
        else:
            base[key] = value


def load_config() -> dict:
    cfg = json.loads(json.dumps(DEFAULTS))
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, encoding="utf-8") as handle:
            _deep_update(cfg, json.load(handle))
    return cfg


CFG = load_config()


class Backend:
    """OpenAI-compatible chat client with optional llama-server management."""

    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.kind = str(cfg.get("backend", "openai")).lower()
        self.base = str(cfg.get("base_url", "http://127.0.0.1:1234")).rstrip("/")
        self.model = str(cfg.get("model", "local-model"))
        self.api_key = str(cfg.get("api_key", ""))
        self.timeout = int(cfg.get("request_timeout", 180))
        self.last = 0.0
        self.proc = None
        self.lock = threading.Lock()
        self.pid_path = os.path.join(ROOT, "llama-server.pid")
        self.context = int(cfg.get("context", 2048))
        self.idle = int(cfg.get("idle_minutes", 10))
        self.exe = str(cfg.get("llama_server", ""))
        self.model_path = str(cfg.get("model_path", ""))
        if self.kind == "llama-server":
            self.port = int(cfg.get("internal_port", 26611))
            self.base = f"http://127.0.0.1:{self.port}"

    def _resolve(self, path: str) -> str:
        if path and not os.path.isabs(path):
            return os.path.join(ROOT, path)
        return path

    def ensure(self) -> None:
        if self.kind != "llama-server":
            return
        with self.lock:
            self.last = time.time()
            if self.proc and self.proc.poll() is None:
                return
            exe = self._resolve(self.exe)
            model = self._resolve(self.model_path)
            if not exe or not model:
                raise RuntimeError(
                    "llama-server backend requires llama_server and model_path in config.json"
                )
            if not os.path.exists(exe):
                raise RuntimeError(f"llama-server not found: {exe}")
            if not os.path.exists(model):
                raise RuntimeError(f"translation model not found: {model}")

            cmd = [
                exe, "--host", "127.0.0.1", "--port", str(self.port),
                "-ngl", "99", "-np", "1", "--no-webui",
                "-m", model, "-c", str(self.context),
            ]
            log("starting llama-server")
            os.makedirs(LOG_DIR, exist_ok=True)
            output = open(os.path.join(LOG_DIR, "llama-server.log"), "ab")
            try:
                self.proc = subprocess.Popen(
                    cmd,
                    stdout=output,
                    stderr=subprocess.STDOUT,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            finally:
                output.close()
            try:
                with open(self.pid_path, "w", encoding="utf-8") as handle:
                    handle.write(str(self.proc.pid))
            except OSError:
                pass

            for _ in range(240):
                try:
                    with NOPROXY.open(self.base + "/health", timeout=1) as response:
                        if response.status == 200:
                            self.last = time.time()
                            log("llama-server ready")
                            return
                except Exception:
                    pass
                if self.proc.poll() is not None:
                    raise RuntimeError(
                        "llama-server exited during startup; "
                        "see logs/llama-server.log in the service directory"
                    )
                time.sleep(0.25)
            self.proc.terminate()
            self.proc = None
            raise RuntimeError("llama-server startup timed out")

    def chat(self, messages: list, **kwargs) -> str:
        self.ensure()
        self.last = time.time()
        body = {"messages": messages, "stream": False}
        body["model"] = self.model if self.kind == "openai" else "local"
        body.update(kwargs)
        data = json.dumps(body).encode("utf-8")
        headers = {"Content-Type": "application/json", "Connection": "close"}
        if self.api_key:
            headers["Authorization"] = "Bearer " + self.api_key

        last_error = None
        for attempt, delay in enumerate(RETRY_DELAYS):
            request = urllib.request.Request(
                self.base + "/v1/chat/completions", data=data, headers=headers
            )
            try:
                with NOPROXY.open(request, timeout=self.timeout) as response:
                    payload = json.loads(response.read().decode("utf-8"))
                self.last = time.time()
                return payload["choices"][0]["message"]["content"].strip()
            except Exception as exc:
                last_error = exc
                if attempt < len(RETRY_DELAYS) - 1:
                    time.sleep(delay)
                    if self.kind == "llama-server":
                        self.ensure()
        raise RuntimeError(f"translation backend failed: {last_error}")

    def reap_if_idle(self) -> None:
        if self.kind != "llama-server" or not self.idle:
            return
        with self.lock:
            if self.proc and self.proc.poll() is None and time.time() - self.last > self.idle * 60:
                log("stopping idle llama-server")
                self.proc.terminate()
                self.proc = None
                try:
                    os.remove(self.pid_path)
                except OSError:
                    pass

    def stop(self) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        try:
            os.remove(self.pid_path)
        except OSError:
            pass


class OcrEngine:
    """Lazily loaded PP-OCRv6 engines with a CPU fallback."""

    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.lock = threading.Lock()
        self.gpu = None
        self.cpu = None

    def _build(self, use_cuda: bool):
        from ocr_engine import build

        return build(
            size=self.cfg.get("size", "small") if use_cuda else self.cfg.get("cpu_size", self.cfg.get("size", "small")),
            use_cuda=use_cuda,
            model_dir=self.cfg.get("model_dir", "models/ppocrv6"),
            gpu_mem_mb=int(self.cfg.get("gpu_mem_mb", 2048)),
            limit_side=self.cfg.get("limit_side") or None,
        )

    def _cpu_engine(self):
        with self.lock:
            if self.cpu is None:
                self.cpu = self._build(False)
                log("PP-OCRv6 loaded on CPU")
            return self.cpu

    def _primary_engine(self):
        if not self.cfg.get("use_cuda", True):
            return self._cpu_engine()
        with self.lock:
            if self.gpu is None:
                self.gpu = self._build(True)
                log("PP-OCRv6 loaded on GPU")
            return self.gpu

    def warmup(self) -> None:
        try:
            self._primary_engine()
        except Exception as exc:
            log(f"OCR warmup failed: {exc}")

    def recognize(self, image) -> list[dict]:
        from PIL import Image
        import numpy as np

        scale = 1.0
        upscale_below = int(self.cfg.get("upscale_below", 0) or 0)
        if upscale_below and image.height < upscale_below:
            scale = 2.0
            image = image.resize(
                (image.width * 2, image.height * 2), Image.LANCZOS
            )

        array = np.array(image.convert("RGB"))[:, :, ::-1]
        try:
            result = self._primary_engine()(array)
        except Exception as exc:
            log(f"GPU OCR failed, rebuilding the engine: {str(exc)[-160:]}")
            with self.lock:
                self.gpu = None
            try:
                result = self._primary_engine()(array)
            except Exception as second:
                if not self.cfg.get("cpu_fallback", True):
                    raise
                log(f"GPU OCR still failed, using CPU: {str(second)[-160:]}")
                result = self._cpu_engine()(array)

        if result is None or getattr(result, "boxes", None) is None:
            return []

        min_score = float(self.cfg.get("min_score", 0))
        scores = (
            list(result.scores)
            if getattr(result, "scores", None) is not None
            else [1.0] * len(result.boxes)
        )
        texts = (
            list(result.txts)
            if getattr(result, "txts", None) is not None
            else [""] * len(result.boxes)
        )
        keep = [index for index, score in enumerate(scores) if score >= min_score]
        from ocr_engine import merge_lines

        lines = merge_lines(
            [result.boxes[index] for index in keep],
            [texts[index] for index in keep],
            [scores[index] for index in keep],
        )
        return [
            {
                "text": text,
                "box": [
                    round(x / scale), round(y / scale),
                    round(width / scale), round(height / scale),
                ],
                "score": round(score, 3),
            }
            for text, x, y, width, height, score in lines
        ]


_cache = {}
_cache_lock = threading.Lock()
CACHE_LIMIT = 5000

_glossary = []
_glossary_mtime = 0.0
_glossary_lock = threading.Lock()


def glossary() -> list:
    global _glossary, _glossary_mtime
    try:
        mtime = os.path.getmtime(GLOSSARY_PATH)
    except OSError:
        with _glossary_lock:
            if _glossary_mtime:
                # The glossary was deleted. Drop the old terms and any
                # translations that were produced with them.
                _glossary = []
                _glossary_mtime = 0.0
                with _cache_lock:
                    _cache.clear()
        return []
    with _glossary_lock:
        if mtime != _glossary_mtime:
            _glossary_mtime = mtime
            entries = []
            with open(GLOSSARY_PATH, encoding="utf-8") as handle:
                for line in handle:
                    if line.strip() and not line.startswith("#") and "\t" in line:
                        source, target = line.rstrip("\n").split("\t", 1)
                        entries.append((source.strip(), target.strip()))
            _glossary = entries
            # A glossary change must also affect text that was already
            # translated and cached with the old terms.
            with _cache_lock:
                _cache.clear()
        return _glossary


def _estimate_tokens(text: str) -> float:
    cjk = 0
    for char in text:
        code = ord(char)
        if (
            0x4E00 <= code <= 0x9FFF
            or 0x3040 <= code <= 0x30FF
            or 0xAC00 <= code <= 0xD7AF
        ):
            cjk += 1
    return cjk + (len(text) - cjk) / 4.0


def _split_units(text: str, chunk_tokens: int):
    for line in text.splitlines(keepends=True):
        if _estimate_tokens(line) <= chunk_tokens:
            yield line
            continue
        for sentence in re.split(r"(?<=[。！？!?;；\.])\s*", line):
            if not sentence:
                continue
            if _estimate_tokens(sentence) <= chunk_tokens:
                yield sentence
                continue
            buffer = ""
            for char in sentence:
                if _estimate_tokens(buffer + char) > chunk_tokens and buffer:
                    yield buffer
                    buffer = ""
                buffer += char
            if buffer:
                yield buffer


def _split_chunks(text: str, chunk_tokens: int) -> list[str]:
    chunks, current = [], ""
    for unit in _split_units(text, chunk_tokens):
        if _estimate_tokens(current + unit) > chunk_tokens and current:
            chunks.append(current)
            current = ""
        current += unit
    if current:
        chunks.append(current)
    return chunks


def _make_prompt(chunk: str, target: str, hits: list, chinese: bool) -> str:
    if chinese:
        prompt = (
            f"将以下文本翻译为{target}，注意只需要输出翻译后的结果，不要额外解释：\n\n{chunk}"
        )
        if hits:
            prompt = (
                "参考下面的翻译：\n"
                + "\n".join(f"{source} 翻译成 {target_word}" for source, target_word in hits)
                + "\n\n"
                + prompt
            )
        return prompt
    return (
        f"Translate the following segment into {target}, "
        f"without additional explanation.\n\n{chunk}"
    )


def translate(text: str, src: str, dst: str) -> str:
    text = text.strip()
    if not text:
        return ""

    # Load the glossary before the cache lookup. A changed or deleted
    # glossary clears the cache here, so an old translation cannot be
    # returned with the previous terms.
    terms = glossary()
    key = (text, dst)
    with _cache_lock:
        if key in _cache:
            return _cache[key]

    chinese = dst in ("CHS", "CHT", "CHYUE") or src in ("CHS", "CHT", "CHYUE")
    target = LANG.get(dst, "中文") if chinese else LANG_EN.get(dst, "English")
    chunk_tokens = int(CFG.get("chunk_tokens", 700))
    chunks = _split_chunks(text, chunk_tokens)
    if len(chunks) > 1:
        log(f"long text: {len(chunks)} chunks ({len(text)} chars)")

    out = []
    for chunk in chunks:
        hits = [(a, b) for a, b in terms if a.lower() in chunk.lower()]
        prompt = _make_prompt(chunk, target, hits, chinese)
        out.append(
            BACKEND.chat(
                [{"role": "user", "content": prompt}],
                temperature=float(CFG.get("temperature", 0.2)),
                top_p=float(CFG.get("top_p", 0.6)),
                max_tokens=int(CFG.get("max_tokens", 1024)),
            )
        )
    result = "\n".join(part for part in out if part)
    with _cache_lock:
        if len(_cache) > CACHE_LIMIT:
            _cache.clear()
        _cache[key] = result
    return result


_LATIN_WORD = re.compile(r"[A-Za-z]{2,}")
_KANA_HANGUL = re.compile(r"[぀-ヿ가-힯]")
_HAN = re.compile(r"[㐀-䶿一-鿿]")


def _needs_translation(text: str, dst: str) -> bool:
    if dst in ("CHS", "CHT", "CHYUE"):
        return bool(_LATIN_WORD.search(text) or _KANA_HANGUL.search(text))
    return bool(_HAN.search(text) or _KANA_HANGUL.search(text))


def translate_lines(lines: list[dict], dst: str) -> list[dict]:
    """Translate OCR lines and keep their boxes when the line count matches.

    Translating the lines together gives the model more context than one
    request per line.  If the model changes the number of lines, the
    translated text is returned as one block covering all translated lines.
    """

    need = [line for line in lines if _needs_translation(line["text"], dst)]
    if not need:
        return lines
    translated = translate("\n".join(line["text"] for line in need), "AUTO", dst)
    parts = [part.strip() for part in translated.splitlines() if part.strip()]
    need_ids = {id(line) for line in need}
    rest = [line for line in lines if id(line) not in need_ids]

    if len(parts) == len(need):
        converted = [
            dict(line, text=part, score=1.0)
            for line, part in zip(need, parts)
        ]
    else:
        x0 = min(line["box"][0] for line in need)
        y0 = min(line["box"][1] for line in need)
        x1 = max(line["box"][0] + line["box"][2] for line in need)
        y1 = max(line["box"][1] + line["box"][3] for line in need)
        converted = [
            {
                "text": " ".join(parts) if parts else translated.replace("\n", " "),
                "box": [x0, y0, x1 - x0, y1 - y0],
                "score": 1.0,
            }
        ]
    converted = [line for line in converted if line["text"].strip()]
    return sorted(rest + converted, key=lambda line: (line["box"][1], line["box"][0]))


def _tsv_text(text: str) -> str:
    return text.replace("\t", " ").replace("\r", " ").replace("\n", " ")


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def _read_body(self) -> bytes:
        length = int(self.headers.get("Content-Length", 0))
        return self.rfile.read(length) if length else b""

    def _send(self, code: int, body: bytes, content_type: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        # Closing after each response avoids a Windows reset that appears
        # when the server reads again after the client has gone.
        self.send_header("Connection", "close")
        self.close_connection = True
        self.end_headers()
        self.wfile.write(body)

    def send_text(self, code: int, body: str) -> None:
        self._send(code, body.encode("utf-8"), "text/plain; charset=utf-8")

    def do_GET(self):
        if urlparse(self.path).path == "/health":
            self.send_text(200, "ok")
        else:
            self.send_text(404, "not found")

    def do_POST(self):
        parsed = urlparse(self.path)
        query = {key: value[0] for key, value in parse_qs(parsed.query).items()}
        body = self._read_body()
        start = time.perf_counter()
        try:
            if parsed.path == "/ocr":
                self._handle_ocr(body, query, start)
            elif parsed.path == "/translate":
                text = body.decode("utf-8", "replace")
                result = translate(text, query.get("src", "AUTO"), query.get("dst", "CHS"))
                elapsed = (time.perf_counter() - start) * 1000
                log(
                    f"translate {query.get('src', 'AUTO')}->{query.get('dst', 'CHS')} "
                    f"{len(text)} chars {elapsed:.0f} ms"
                )
                self.send_text(200, result)
            else:
                self.send_text(404, "not found")
        except Exception as exc:
            log(f"error {parsed.path}: {exc!r}")
            self.send_text(500, f"error: {exc}")

    def _handle_ocr(self, body: bytes, query: dict, start: float) -> None:
        from PIL import Image

        try:
            image = Image.open(io.BytesIO(body))
            image.load()
        except Exception as exc:
            self.send_text(400, f"cannot decode image: {exc}")
            return

        lines = OCR.recognize(image)
        before_filter = len(lines)

        if query.get("filter", "1") != "0":
            lines = FILTER.apply(lines, CFG.get("filter", {}))

        if (
            query.get("stable", "1") != "0"
            and CFG.get("subtitle", {}).get("enabled", True)
        ):
            lines = STAB.process((image.width, image.height), lines)

        if query.get("translate"):
            lines = translate_lines(lines, query["translate"])

        elapsed = (time.perf_counter() - start) * 1000
        log(
            f"ocr {image.width}x{image.height} {len(lines)} lines "
            f"(before filter {before_filter}) {elapsed:.0f} ms"
        )

        if query.get("fmt", "json") == "tsv":
            rows = [
                "\t".join(str(value) for value in line["box"]) + "\t" + _tsv_text(line["text"])
                for line in lines
            ]
            self._send(200, "\n".join(rows).encode("utf-8"), "text/plain; charset=utf-8")
        else:
            payload = json.dumps(
                {"lines": lines, "ms": round(elapsed)}, ensure_ascii=False
            ).encode("utf-8")
            self._send(200, payload, "application/json; charset=utf-8")


class Server(ThreadingHTTPServer):
    daemon_threads = True
    # On Windows, address reuse lets a second service bind the same port and
    # receive a random share of connections.  Refuse the second instance.
    allow_reuse_address = False

    def shutdown_request(self, request):
        try:
            request.shutdown(socket.SHUT_WR)
            request.settimeout(2)
            while request.recv(4096):
                pass
        except OSError:
            pass
        self.close_request(request)


BACKEND = None
OCR = None
FILTER = None
STAB = None


def reaper() -> None:
    while True:
        time.sleep(30)
        if BACKEND:
            BACKEND.reap_if_idle()


def main() -> None:
    global BACKEND, OCR, FILTER, STAB

    os.makedirs(LOG_DIR, exist_ok=True)
    BACKEND = Backend(CFG)
    OCR = OcrEngine(CFG.get("ocr", {}))
    FILTER = LineFilter(FILTER_PATH, log)
    STAB = Stabilizer(CFG.get("subtitle", {}))

    if CFG.get("preload"):
        threading.Thread(target=BACKEND.ensure, daemon=True).start()
    threading.Thread(target=OCR.warmup, daemon=True).start()
    threading.Thread(target=reaper, daemon=True).start()

    port = int(CFG.get("port", 26610))
    log(f"listening on 127.0.0.1:{port}, translation backend={BACKEND.kind}")
    try:
        Server(("127.0.0.1", port), Handler).serve_forever()
    finally:
        BACKEND.stop()


if __name__ == "__main__":
    main()
