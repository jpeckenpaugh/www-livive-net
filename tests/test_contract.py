"""Contract tests for the generated site and the small synthetic fixture.

The real artifact is checked without network access. The fixture under
``tests/fixtures/mini_site`` mirrors the generator's output shape so negative
tests can break one destination or remove one entry and prove that the failure
names the affected project ID. Generator fixes themselves belong upstream in
the private ``backend-livive-net`` repository.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tests.site_contract import validate_site

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = Path(__file__).parent / "fixtures" / "mini_site"


def _copy_fixture(tmp_path: Path) -> Path:
    site = tmp_path / "mini_site"
    shutil.copytree(FIXTURE, site)
    return site


def _run_cli(site: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "tests.site_contract", str(site)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def test_repository_site_satisfies_contract():
    result = validate_site(ROOT)
    assert result.errors == []


def test_known_live_url_page_differences_are_reported_with_project_id():
    """aom's generated page links its manifest demo URL (?fb=high), not live_url.

    ``p/aom/index.html`` is generated upstream by ``_bootstrap/render.mjs``; this
    public repo must not hand-edit or hide the gap. Keep the known set explicit
    and fail if another project differs or if upstream fixes aom.
    """
    result = validate_site(ROOT)
    assert set(result.live_url_page_differences) == {"aom"}
    detail = result.live_url_page_differences["aom"]
    assert "https://aom.livive.net/" in detail
    assert "https://aom.livive.net/?fb=high" in detail


def test_fixture_unmodified_passes_and_skips_remote_refs():
    result = validate_site(FIXTURE)
    assert result.errors == []
    # The fixture has one remote gallery image; it is skipped, not fetched.
    assert result.live_url_page_differences == {}
    proc = _run_cli(FIXTURE)
    assert proc.returncode == 0, proc.stderr
    assert "site contract passed" in proc.stdout


def test_fixture_broken_destination_fails_with_project_id(tmp_path):
    site = _copy_fixture(tmp_path)
    projects_path = site / "projects.json"
    data = _load_json(projects_path)
    project = next(p for p in data["projects"] if p["key"] == "alpha-live")
    project["live_url"] = "https://broken.example/nowhere/"
    for demo in project["demos"]:
        demo["url"] = "https://broken.example/nowhere/"
    _write_json(projects_path, data)

    result = validate_site(site)
    assert any("alpha-live" in e and "destination mismatch" in e for e in result.errors)

    proc = _run_cli(site)
    assert proc.returncode != 0
    assert "alpha-live" in proc.stderr


def test_fixture_changed_page_link_fails_with_project_id(tmp_path):
    site = _copy_fixture(tmp_path)
    page = site / "p" / "alpha-live" / "index.html"
    page.write_text(
        page.read_text(encoding="utf-8").replace(
            'href="https://alpha.example/"', 'href="https://wrong.example/"'
        ),
        encoding="utf-8",
    )

    result = validate_site(site)
    assert any("alpha-live" in e and "destination mismatch" in e for e in result.errors)
    proc = _run_cli(site)
    assert proc.returncode != 0
    assert "alpha-live" in proc.stderr


def test_fixture_missing_project_page_fails_with_project_id(tmp_path):
    site = _copy_fixture(tmp_path)
    (site / "p" / "beta-repo" / "index.html").unlink()

    result = validate_site(site)
    assert any("beta-repo" in e and "missing project page" in e for e in result.errors)
    proc = _run_cli(site)
    assert proc.returncode != 0
    assert "beta-repo" in proc.stderr


def test_fixture_removed_manifest_entry_fails_with_project_id(tmp_path):
    site = _copy_fixture(tmp_path)
    projects_path = site / "projects.json"
    data = _load_json(projects_path)
    data["projects"] = [p for p in data["projects"] if p["key"] != "beta-repo"]
    _write_json(projects_path, data)

    result = validate_site(site)
    assert any("beta-repo" in e for e in result.errors)
    proc = _run_cli(site)
    assert proc.returncode != 0
    assert "beta-repo" in proc.stderr


def test_fixture_inline_manifest_drift_fails_with_project_id(tmp_path):
    site = _copy_fixture(tmp_path)
    index_path = site / "index.html"
    html = index_path.read_text(encoding="utf-8")
    html = html.replace('"display_title":"Alpha Live"', '"display_title":"Alpha Drifted"')
    index_path.write_text(html, encoding="utf-8")

    result = validate_site(site)
    assert any("alpha-live" in e and "inline INITIAL_PROJECTS" in e for e in result.errors)


def test_fixture_missing_local_preview_media_fails_with_project_id(tmp_path):
    site = _copy_fixture(tmp_path)
    (site / "previews" / "alpha-live.webm").unlink()

    result = validate_site(site)
    assert any("alpha-live" in e and "missing local media" in e for e in result.errors)


@pytest.mark.parametrize(
    ("mutate", "expected_key"),
    [
        ("canonical", "beta-repo"),
        ("sitemap", "alpha-live"),
        ("duplicate", "alpha-live"),
    ],
)
def test_fixture_structural_breaks_name_project_id(tmp_path, mutate, expected_key):
    site = _copy_fixture(tmp_path)
    if mutate == "canonical":
        page = site / "p" / "beta-repo" / "index.html"
        page.write_text(
            page.read_text(encoding="utf-8").replace(
                'href="https://www.livive.net/p/beta-repo/"',
                'href="https://example.com/wrong/"',
            ),
            encoding="utf-8",
        )
    elif mutate == "sitemap":
        sitemap = site / "sitemap.xml"
        sitemap.write_text(
            sitemap.read_text(encoding="utf-8").replace(
                "https://www.livive.net/p/alpha-live/", "https://www.livive.net/p/renamed/"
            ),
            encoding="utf-8",
        )
    else:
        projects_path = site / "projects.json"
        data = _load_json(projects_path)
        data["projects"].append(dict(data["projects"][0]))
        _write_json(projects_path, data)

    result = validate_site(site)
    assert any(expected_key in e for e in result.errors)
