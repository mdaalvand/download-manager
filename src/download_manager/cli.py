from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from dataclasses import dataclass, asdict
from pathlib import Path


@dataclass
class DownloadResult:
    url: str
    path: str | None
    ok: bool
    error: str | None = None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Download direct file URLs into a folder.")
    parser.add_argument("--url", action="append", default=[], help="Direct download URL. Can be repeated.")
    parser.add_argument("--urls-file", help="File with one URL per line.")
    parser.add_argument("--output-dir", default="downloads", help="Output directory.")
    parser.add_argument("--timeout", type=int, default=120, help="HTTP timeout in seconds.")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON summary.")
    return parser


def read_urls(args: argparse.Namespace) -> list[str]:
    urls: list[str] = []
    urls.extend([u.strip() for u in args.url if u.strip()])
    if args.urls_file:
        for line in Path(args.urls_file).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                urls.append(line)
    deduped: list[str] = []
    seen: set[str] = set()
    for url in urls:
        if url not in seen:
            seen.add(url)
            deduped.append(url)
    return deduped


def guess_filename(url: str, response: urllib.response.addinfourl | None = None, fallback_index: int = 1) -> str:
    if response is not None:
        content_disposition = response.headers.get("Content-Disposition", "")
        match = re.search(r"filename\*=UTF-8''([^;]+)", content_disposition)
        if match:
            return urllib.parse.unquote(match.group(1))
        match = re.search(r'filename="?([^\";]+)"?', content_disposition)
        if match:
            return match.group(1)

    parsed = urllib.parse.urlparse(url)
    candidate = Path(parsed.path).name
    if candidate:
        return candidate
    return f"download-{fallback_index}"


def download_url(url: str, output_dir: Path, timeout: int, fallback_index: int) -> DownloadResult:
    request = urllib.request.Request(url, headers={"User-Agent": "download-manager/0.1"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            filename = guess_filename(url, response, fallback_index)
            output_dir.mkdir(parents=True, exist_ok=True)
            target = output_dir / filename
            counter = 1
            while target.exists():
                stem = target.stem
                suffix = target.suffix
                target = output_dir / f"{stem}-{counter}{suffix}"
                counter += 1
            data = response.read()
            target.write_bytes(data)
            return DownloadResult(url=url, path=str(target), ok=True)
    except Exception as exc:  # pragma: no cover - surfaced in workflow output
        return DownloadResult(url=url, path=None, ok=False, error=str(exc))


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    urls = read_urls(args)
    output_dir = Path(args.output_dir)

    results = [download_url(url, output_dir, args.timeout, idx + 1) for idx, url in enumerate(urls)]
    summary = {
        "succeeded": [r.url for r in results if r.ok],
        "failed": [r.url for r in results if not r.ok],
        "failure_reasons": {r.url: r.error for r in results if not r.ok and r.error},
        "download_context": {
            "output_dir": str(output_dir),
            "timeout": args.timeout,
        },
        "files": [asdict(r) for r in results],
    }

    Path("download_result.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if args.json:
        sys.stdout.write(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    else:
        for item in results:
            status = "ok" if item.ok else "failed"
            sys.stdout.write(f"{status}: {item.url}\n")

    return 0 if all(r.ok for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
