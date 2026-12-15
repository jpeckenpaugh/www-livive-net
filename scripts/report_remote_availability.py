#!/usr/bin/env python3
"""Report live availability for catalog destinations from ``projects.json``.

This is a network report, not a local assertion. It is intentionally separate
from ``pytest`` and from the required CI test job: remote demos are third-party
sites whose availability changes independently of this repository. Run it
manually or in an optional scheduled job and publish its output as an artifact.

Usage::

    python3 scripts/report_remote_availability.py --output remote-report.json
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
USER_AGENT = "livive-availability-report/1.0 (+https://www.livive.net/)"


def _targets(projects: list[dict]) -> list[dict]:
    targets: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for project in projects:
        key = project.get("key")
        if not key:
            continue
        urls: list[tuple[str, str]] = []
        if project.get("live_url"):
            urls.append(("live_url", project["live_url"]))
        for demo in project.get("demos") or []:
            if isinstance(demo, dict) and demo.get("url"):
                urls.append(("demo", demo["url"]))
        for role, url in urls:
            if (key, url) in seen:
                continue
            seen.add((key, url))
            targets.append({"key": key, "title": project.get("display_title"), "role": role, "url": url})
    return targets


def _probe(target: dict, timeout: float) -> dict:
    request = urllib.request.Request(
        target["url"],
        headers={"User-Agent": USER_AGENT, "Accept": "*/*"},
    )
    started = time.monotonic()
    result = {**target, "ok": False, "status": None, "final_url": None, "error": None}
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            result["status"] = response.status
            result["final_url"] = response.geturl()
            result["ok"] = 200 <= response.status < 400
            response.read(1)
    except urllib.error.HTTPError as exc:
        result["status"] = exc.code
        result["final_url"] = exc.geturl()
        result["error"] = f"HTTP {exc.code}"
    except Exception as exc:  # noqa: BLE001 - report every network failure
        result["error"] = f"{type(exc).__name__}: {exc}"
    result["latency_ms"] = round((time.monotonic() - started) * 1000)
    return result


def build_report(manifest: dict, timeout: float = 15.0, workers: int = 8) -> dict:
    targets = _targets(manifest.get("projects") or [])
    with ThreadPoolExecutor(max_workers=max(1, workers)) as executor:
        results = list(executor.map(lambda target: _probe(target, timeout), targets))
    return {
        "checked_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "projects.json",
        "total": len(results),
        "ok": sum(1 for item in results if item["ok"]),
        "failed": [item for item in results if not item["ok"]],
        "results": results,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--manifest",
        type=Path,
        default=ROOT / "projects.json",
        help="path to projects.json (default: repository projects.json)",
    )
    parser.add_argument("--timeout", type=float, default=15.0, help="per-URL timeout in seconds")
    parser.add_argument("--workers", type=int, default=8, help="parallel probes")
    parser.add_argument("--output", type=Path, help="write JSON report here instead of stdout")
    args = parser.parse_args(argv)

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    report = build_report(manifest, timeout=args.timeout, workers=args.workers)
    text = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        args.output.write_text(text, encoding="utf-8")
        print(
            f"remote availability report: {report['ok']}/{report['total']} ok "
            f"(checked {report['checked_at']}) -> {args.output}",
            file=sys.stderr,
        )
    else:
        sys.stdout.write(text)
    # Reporting only: remote failures are not local contract failures.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
