"""Static contract checks for the generated Livive Pages artifact.

The publish pipeline lives upstream in the private ``backend-livive-net``
repository. This module does not try to run or copy that generator. Instead it
encodes the public contract its output must satisfy, so broken destinations or
missing entries fail here with the project ID and without touching the network.

Usage (exit status is non-zero when any contract error is found)::

    python3 -m tests.site_contract .
"""

from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

SITE_URL = "https://www.livive.net"
SITEMAP_NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}


@dataclass
class ContractResult:
    errors: list[str] = field(default_factory=list)
    # Projects whose p/<key>/ page links a manifest demo URL but not the
    # manifest ``live_url``. These are reported explicitly, not ignored.
    live_url_page_differences: dict[str, str] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not self.errors


class _PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.hrefs: set[str] = set()
        self.canonical: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {name: value for name, value in attrs}
        if tag == "a" and values.get("href"):
            self.hrefs.add(values["href"] or "")
        elif tag == "link":
            rel = (values.get("rel") or "").split()
            if "canonical" in rel and values.get("href"):
                self.canonical = values["href"]


def _parse_page(path: Path) -> _PageParser:
    parser = _PageParser()
    parser.feed(path.read_text(encoding="utf-8"))
    parser.close()
    return parser


def _extract_inline_json(html: str, variable: str) -> tuple[object | None, str | None]:
    """Return the JSON literal assigned to ``const <variable> = ...``."""
    marker = f"const {variable} ="
    start = html.find(marker)
    if start == -1:
        return None, f"index.html does not define {variable}"
    literal_start = html.find("{", start + len(marker))
    if literal_start == -1:
        return None, f"index.html has no JSON object after {marker!r}"
    try:
        value, _ = json.JSONDecoder().raw_decode(html, literal_start)
    except json.JSONDecodeError as exc:
        return None, f"index.html {variable} is not valid JSON: {exc}"
    return value, None


def _is_remote(ref: str) -> bool:
    parts = urlsplit(ref)
    return parts.scheme in ("http", "https") or ref.startswith("//")


def _check_page_destinations(
    key: str,
    project: dict,
    hrefs: set[str],
    result: ContractResult,
) -> None:
    live_url = project.get("live_url")
    demo_urls = [
        demo["url"]
        for demo in (project.get("demos") or [])
        if isinstance(demo, dict) and isinstance(demo.get("url"), str) and demo["url"]
    ]
    repo_url = project.get("repo_url")

    if isinstance(live_url, str) and live_url:
        if live_url in hrefs:
            return
        linked_demos = sorted(url for url in demo_urls if url in hrefs)
        if linked_demos:
            result.live_url_page_differences[key] = (
                f"live_url {live_url!r} is not linked; page links manifest demo URL(s) "
                f"{linked_demos!r} instead"
            )
            return
        result.errors.append(
            f"[{key}] destination mismatch: p/{key}/index.html does not link manifest "
            f"live_url {live_url!r} or any manifest demo URL"
        )
        return

    # No live demo: the page must link the manifest repository destination.
    acceptable = {url for url in [repo_url, *demo_urls] if isinstance(url, str) and url}
    if not acceptable or not (hrefs & acceptable):
        result.errors.append(
            f"[{key}] destination mismatch: p/{key}/index.html links none of the manifest "
            f"destinations {sorted(acceptable)!r}"
        )


def _diff_inline_projects(
    inline: object,
    disk: dict,
) -> list[str]:
    errors: list[str] = []
    if not isinstance(inline, dict):
        return ["[index.html] INITIAL_PROJECTS is not a JSON object"]
    inline_list = inline.get("projects")
    disk_list = disk.get("projects")
    if not isinstance(inline_list, list) or not isinstance(disk_list, list):
        return ["[index.html] INITIAL_PROJECTS/projects.json projects must be lists"]

    inline_by_key = {
        p.get("key"): p for p in inline_list if isinstance(p, dict) and isinstance(p.get("key"), str)
    }
    disk_by_key = {
        p.get("key"): p for p in disk_list if isinstance(p, dict) and isinstance(p.get("key"), str)
    }
    for key in sorted(set(disk_by_key) - set(inline_by_key)):
        errors.append(f"[{key}] present in projects.json but missing from inline INITIAL_PROJECTS")
    for key in sorted(set(inline_by_key) - set(disk_by_key)):
        errors.append(f"[{key}] present in inline INITIAL_PROJECTS but missing from projects.json")
    for key in sorted(set(inline_by_key) & set(disk_by_key)):
        left, right = inline_by_key[key], disk_by_key[key]
        fields = sorted(f for f in set(left) | set(right) if left.get(f) != right.get(f))
        if fields:
            errors.append(
                f"[{key}] inline INITIAL_PROJECTS differs from projects.json in fields: "
                + ", ".join(fields)
            )
    inline_top = {k: v for k, v in inline.items() if k != "projects"}
    disk_top = {k: v for k, v in disk.items() if k != "projects"}
    for name in sorted(set(inline_top) | set(disk_top)):
        if inline_top.get(name) != disk_top.get(name):
            errors.append(
                f"[index.html] inline INITIAL_PROJECTS top-level field {name!r} differs "
                "from projects.json"
            )
    return errors


def _diff_inline_previews(inline: object, disk: object) -> list[str]:
    if not isinstance(inline, dict) or not isinstance(disk, dict):
        return ["[index.html] INITIAL_PREVIEWS/previews.json previews must be objects"]
    errors: list[str] = []
    for key in sorted(set(disk) - set(inline)):
        errors.append(f"[{key}] preview present in previews.json but missing from inline INITIAL_PREVIEWS")
    for key in sorted(set(inline) - set(disk)):
        errors.append(f"[{key}] preview present in inline INITIAL_PREVIEWS but missing from previews.json")
    for key in sorted(set(inline) & set(disk)):
        if inline[key] != disk[key]:
            left, right = inline[key], disk[key]
            if isinstance(left, dict) and isinstance(right, dict):
                fields = sorted(f for f in set(left) | set(right) if left.get(f) != right.get(f))
                detail = ", ".join(fields) if fields else "value"
            else:
                detail = "value"
            errors.append(f"[{key}] inline INITIAL_PREVIEWS differs from previews.json ({detail})")
    return errors


def validate_site(root: Path | str) -> ContractResult:
    """Validate the generated catalog contract under ``root``.

    Never performs network requests. Remote preview/demo URLs are recorded as
    remote and left to the separate availability report.
    """
    root = Path(root)
    result = ContractResult()

    projects_path = root / "projects.json"
    previews_path = root / "previews.json"
    index_path = root / "index.html"
    sitemap_path = root / "sitemap.xml"

    try:
        data = json.loads(projects_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        result.errors.append(f"[projects.json] cannot read manifest: {exc}")
        return result
    if not isinstance(data, dict) or not isinstance(data.get("projects"), list):
        result.errors.append("[projects.json] expected an object with a 'projects' list")
        return result

    projects = data["projects"]
    keys: list[str] = []
    seen: set[str] = set()
    used_categories: set[str] = set()
    category_order = data.get("category_order")

    if not isinstance(category_order, list) or not category_order:
        result.errors.append("[projects.json] category_order must be a non-empty list")
        category_order = []

    for index, project in enumerate(projects):
        if not isinstance(project, dict):
            result.errors.append(f"[projects[{index}]] entry is not an object")
            continue
        key = project.get("key")
        if not isinstance(key, str) or not key:
            result.errors.append(f"[projects[{index}]] missing string key")
            continue
        if key in seen:
            result.errors.append(f"[{key}] duplicate project key")
        seen.add(key)
        keys.append(key)

        has_live = project.get("has_live_demo")
        live_url = project.get("live_url")
        if not isinstance(has_live, bool):
            result.errors.append(f"[{key}] has_live_demo must be a boolean")
        elif has_live:
            if not isinstance(live_url, str) or not live_url.startswith(("http://", "https://")):
                result.errors.append(
                    f"[{key}] has_live_demo is true but live_url is missing or not an HTTP(S) URL"
                )
        elif live_url:
            result.errors.append(f"[{key}] has_live_demo is false but live_url is set ({live_url!r})")

        category = project.get("category")
        if category not in category_order:
            result.errors.append(f"[{key}] category {category!r} is not in category_order")
        else:
            used_categories.add(category)

    for category in category_order:
        if category not in used_categories:
            result.errors.append(f"[category:{category}] category_order entry has no projects")

    if data.get("count") != len(projects):
        result.errors.append(
            f"[projects.json] count={data.get('count')!r} does not match {len(projects)} projects"
        )
    actual_live = sum(1 for p in projects if isinstance(p, dict) and p.get("has_live_demo") is True)
    if data.get("live_count") != actual_live:
        result.errors.append(
            f"[projects.json] live_count={data.get('live_count')!r} does not match "
            f"{actual_live} projects with has_live_demo"
        )
    actual_featured = sum(1 for p in projects if isinstance(p, dict) and p.get("featured") is True)
    if data.get("featured_count") != actual_featured:
        result.errors.append(
            f"[projects.json] featured_count={data.get('featured_count')!r} does not match "
            f"{actual_featured} featured projects"
        )

    by_key = {
        p["key"]: p for p in projects if isinstance(p, dict) and isinstance(p.get("key"), str)
    }

    # Per-project generated pages and their canonical URLs / destinations.
    pages_dir = root / "p"
    if not pages_dir.is_dir():
        result.errors.append("[p/] project page directory is missing")
    else:
        for key in keys:
            page_path = pages_dir / key / "index.html"
            if not page_path.is_file():
                result.errors.append(f"[{key}] missing project page p/{key}/index.html")
                continue
            page = _parse_page(page_path)
            expected_canonical = f"{SITE_URL}/p/{key}/"
            if page.canonical != expected_canonical:
                result.errors.append(
                    f"[{key}] canonical mismatch in p/{key}/index.html: "
                    f"expected {expected_canonical!r}, found {page.canonical!r}"
                )
            _check_page_destinations(key, by_key[key], page.hrefs, result)
        for extra in sorted(pages_dir.iterdir()):
            if extra.is_dir() and extra.name not in by_key:
                result.errors.append(
                    f"[{extra.name}] project page p/{extra.name}/ exists but is not in projects.json"
                )

    # Sitemap must list the home page and exactly one URL per manifest project.
    try:
        sitemap_root = ET.parse(sitemap_path).getroot()
    except (OSError, ET.ParseError) as exc:
        result.errors.append(f"[sitemap.xml] cannot parse sitemap: {exc}")
        sitemap_root = None
    if sitemap_root is not None:
        if not sitemap_root.tag.endswith("urlset"):
            result.errors.append(f"[sitemap.xml] root tag is {sitemap_root.tag!r}, expected urlset")
        locs = [
            (element.text or "").strip()
            for element in sitemap_root.findall("s:url/s:loc", SITEMAP_NS)
        ]
        for loc, count in Counter(locs).items():
            if count > 1:
                result.errors.append(f"[sitemap.xml] duplicate URL {loc!r} ({count} times)")
        expected_urls = {f"{SITE_URL}/"} | {f"{SITE_URL}/p/{key}/" for key in keys}
        loc_set = set(locs)
        for key in keys:
            url = f"{SITE_URL}/p/{key}/"
            if url not in loc_set:
                result.errors.append(f"[{key}] missing sitemap URL {url}")
        for loc in sorted(loc_set - expected_urls):
            if loc.startswith(f"{SITE_URL}/p/"):
                key = loc.removeprefix(f"{SITE_URL}/p/").strip("/")
                result.errors.append(f"[{key}] sitemap URL {loc} has no manifest project")
            else:
                result.errors.append(f"[sitemap.xml] unexpected URL {loc!r}")
        for loc in sorted(loc_set):
            if urlsplit(loc).netloc != urlsplit(SITE_URL).netloc:
                result.errors.append(f"[sitemap.xml] non-canonical host in URL {loc!r}")

    # Inline catalog copies embedded in index.html must equal the JSON manifests.
    try:
        index_html = index_path.read_text(encoding="utf-8")
    except OSError as exc:
        result.errors.append(f"[index.html] cannot read index.html: {exc}")
        index_html = None
    if index_html is not None:
        inline_projects, problem = _extract_inline_json(index_html, "INITIAL_PROJECTS")
        if problem:
            result.errors.append(f"[index.html] {problem}")
        elif inline_projects != data:
            result.errors.extend(_diff_inline_projects(inline_projects, data))

    try:
        previews_doc = json.loads(previews_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        result.errors.append(f"[previews.json] cannot read preview manifest: {exc}")
        previews_doc = None
    if isinstance(previews_doc, dict) and isinstance(previews_doc.get("previews"), dict):
        previews_map = previews_doc["previews"]
    else:
        if previews_doc is not None:
            result.errors.append("[previews.json] expected an object with a 'previews' object")
        previews_map = None

    if index_html is not None and previews_map is not None:
        inline_previews, problem = _extract_inline_json(index_html, "INITIAL_PREVIEWS")
        if problem:
            result.errors.append(f"[index.html] {problem}")
        elif inline_previews != previews_map:
            result.errors.extend(_diff_inline_previews(inline_previews, previews_map))

    # Preview references: keys must exist, local media must be present. Remote
    # URLs are intentionally not fetched or checked by this local contract.
    if previews_map is not None:
        for key, entry in previews_map.items():
            if key not in by_key:
                result.errors.append(f"[{key}] previews.json entry has no project in projects.json")
            if not isinstance(entry, dict):
                result.errors.append(f"[{key}] previews.json entry must be an object")
                continue
            for field_name in ("video", "poster"):
                ref = entry.get(field_name)
                if isinstance(ref, str) and ref and not _is_remote(ref):
                    if not (root / ref.lstrip("/")).is_file():
                        result.errors.append(
                            f"[{key}] previews.json {field_name} points to missing local media {ref!r}"
                        )
            for gallery_index, gallery in enumerate(entry.get("gallery") or []):
                if not isinstance(gallery, dict):
                    continue
                ref = gallery.get("src")
                if isinstance(ref, str) and ref and not _is_remote(ref):
                    if not (root / ref.lstrip("/")).is_file():
                        result.errors.append(
                            f"[{key}] previews.json gallery[{gallery_index}] points to missing "
                            f"local media {ref!r}"
                        )

    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("root", nargs="?", default=".", help="site root containing projects.json")
    args = parser.parse_args(argv)
    result = validate_site(args.root)
    for key, detail in sorted(result.live_url_page_differences.items()):
        print(f"NOTE [{key}] {detail}", file=sys.stderr)
    if result.errors:
        for error in result.errors:
            print(f"ERROR {error}", file=sys.stderr)
        print(f"site contract failed with {len(result.errors)} error(s)", file=sys.stderr)
        return 1
    print("site contract passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
