#!/usr/bin/env python3
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parent
WINDOW_LIST = ROOT / "window_list.swift"
OCR = ROOT / "ocr.swift"

DEFAULT_ENDPOINT = "https://api.openai.com/v1"
DEFAULT_MODEL = "gpt-4o-mini"
NOISE_LINES = {
    "finish recording",
    "saving recording...",
    "show translation only",
    "show original and translation",
    "copy translation",
    "export translation...",
    "clear translation",
}


def run(args, *, check=True, text=True):
    return subprocess.run(args, check=check, text=text, capture_output=True)


def defaults_read(key):
    try:
        value = run(["defaults", "read", "com.whisperasr.app", key]).stdout.strip()
        return value if value and not value.startswith("2026-") else value
    except subprocess.CalledProcessError:
        return ""


def list_windows():
    data = run(["swift", str(WINDOW_LIST)]).stdout
    return json.loads(data)


def choose_window(owner, name_contains):
    windows = list_windows()
    matches = []
    owner_lower = owner.lower()
    name_lower = name_contains.lower()

    for window in windows:
        window_owner = (window.get("owner") or "").lower()
        window_name = (window.get("name") or "").lower()
        if owner_lower not in window_owner:
            continue
        if name_lower and name_lower not in window_name:
            continue
        matches.append(window)

    if not matches:
        visible = [
            f'{w.get("id")} owner={w.get("owner")!r} name={w.get("name")!r}'
            for w in windows
            if owner_lower in (w.get("owner") or "").lower()
        ]
        detail = "\n".join(visible) if visible else "No matching owner windows are visible."
        raise RuntimeError(f"Could not find target window.\n{detail}")

    def area(window):
        bounds = window.get("bounds") or {}
        return int(bounds.get("Width", 0)) * int(bounds.get("Height", 0))

    if not name_lower:
        recording_matches = [
            window for window in matches
            if "recording" in (window.get("name") or "").lower()
        ]
        if recording_matches:
            return sorted(recording_matches, key=area, reverse=True)[0]

    return sorted(matches, key=area, reverse=True)[0]


def capture_window(window, image_path):
    bounds = window.get("bounds") or {}
    x = int(bounds.get("X", 0))
    y = int(bounds.get("Y", 0))
    width = int(bounds.get("Width", 0))
    height = int(bounds.get("Height", 0))

    if width > 0 and height > 0:
        # Rectangle capture is more reliable for SwiftUI windows than -l window-id capture.
        run(["screencapture", "-x", f"-R{x},{y},{width},{height}", str(image_path)])
        return

    run(["screencapture", "-x", "-l", str(window["id"]), str(image_path)])


def ocr_image(image_path):
    output = run(["swift", str(OCR), str(image_path)]).stdout
    return [normalize_line(line) for line in output.splitlines() if normalize_line(line)]


def normalize_line(line):
    line = re.sub(r"\s+", " ", line.strip())
    line = line.strip("•-*| ")
    return line


def has_cjk(line):
    return bool(re.search(r"[\u3400-\u9fff\uf900-\ufaff]", line))


def is_noise(line):
    if line.lower() in NOISE_LINES:
        return True
    if len(line) < 2:
        return True
    return False


def load_api_config(args):
    key = args.api_key or os.environ.get("OPENAI_API_KEY") or defaults_read("translationAPIKey")
    endpoint = (
        args.endpoint
        or os.environ.get("OPENAI_BASE_URL")
        or defaults_read("translationEndpoint")
        or DEFAULT_ENDPOINT
    ).rstrip("/")
    model = args.model or os.environ.get("OPENAI_MODEL") or defaults_read("translationModel") or DEFAULT_MODEL
    target = args.target or defaults_read("targetLanguage") or "en"

    if not key:
        raise RuntimeError("No API key found. Set OPENAI_API_KEY or configure WhisperASR translation settings.")

    return key, endpoint, model, target


def translate(lines, *, api_key, endpoint, model, target):
    numbered = "\n".join(f"{index + 1}. {line}" for index, line in enumerate(lines))
    body = {
        "model": model,
        "temperature": 0,
        "messages": [
            {
                "role": "system",
                "content": (
                    f"Translate each numbered line to {target}. "
                    "Output only the translations in the same numbered format. "
                    "Keep exactly the same number of lines."
                ),
            },
            {"role": "user", "content": numbered},
        ],
    }
    request = urllib.request.Request(
        f"{endpoint}/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"translation HTTP {error.code}: {detail}") from error

    text = payload["choices"][0]["message"]["content"].strip()
    parsed = []
    for line in text.splitlines():
        cleaned = re.sub(r"^\s*\d+\.\s*", "", line).strip()
        if cleaned:
            parsed.append(cleaned)
    return parsed or [text]


def copy_to_clipboard(text):
    subprocess.run(["pbcopy"], input=text, text=True, check=True)


def main():
    parser = argparse.ArgumentParser(description="OCR and translate visible WhisperASR live transcript lines.")
    parser.add_argument("--owner", default="WhisperASR", help="Window owner substring.")
    parser.add_argument("--window-name", default="", help="Optional window title substring.")
    parser.add_argument("--interval", type=float, default=2.0, help="Polling interval in seconds.")
    parser.add_argument("--target", default="", help="Target language, defaults to WhisperASR targetLanguage.")
    parser.add_argument("--endpoint", default="", help="OpenAI-compatible base URL.")
    parser.add_argument("--model", default="", help=f"Translation model, default {DEFAULT_MODEL}.")
    parser.add_argument("--api-key", default="", help="API key. Prefer OPENAI_API_KEY or WhisperASR settings.")
    parser.add_argument("--copy", action="store_true", help="Copy the latest translation batch to the clipboard.")
    parser.add_argument("--once", action="store_true", help="Run one OCR/translation pass and exit.")
    args = parser.parse_args()

    api_key, endpoint, model, target = load_api_config(args)
    seen = set()

    print(f"Watching {args.owner!r}; target={target}; model={model}; interval={args.interval}s", flush=True)

    while True:
        try:
            window = choose_window(args.owner, args.window_name)
            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as temp:
                image_path = Path(temp.name)
            try:
                capture_window(window, image_path)
                lines = [line for line in ocr_image(image_path) if not is_noise(line)]
            finally:
                image_path.unlink(missing_ok=True)

            new_lines = []
            for line in lines:
                key = re.sub(r"\s+", "", line)
                if key not in seen:
                    seen.add(key)
                    new_lines.append(line)

            if new_lines:
                stamp = time.strftime("%H:%M:%S")
                print(f"\n[{stamp}]")
                cjk_lines = [line for line in new_lines if has_cjk(line)]
                translated_by_source = {}
                if cjk_lines:
                    translations = translate(cjk_lines, api_key=api_key, endpoint=endpoint, model=model, target=target)
                    translated_by_source = dict(zip(cjk_lines, translations))

                output_lines = []
                for source in new_lines:
                    translated = translated_by_source.get(source)
                    if translated is None:
                        print(source)
                        output_lines.append(source)
                    else:
                        print(f"{source}\n=> {translated}")
                        output_lines.append(translated)
                    print()
                if args.copy:
                    copy_to_clipboard("\n".join(output_lines))

            if args.once:
                break
        except KeyboardInterrupt:
            print("\nStopped.")
            break
        except Exception as error:
            print(f"error: {error}", file=sys.stderr, flush=True)
            if args.once:
                return 1

        time.sleep(args.interval)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
