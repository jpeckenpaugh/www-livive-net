import json
import tomllib
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_required_files_exist():
    required = [
        "index.html",
        "404.html",
        "status.html",
        "CNAME",
        "robots.txt",
        "sitemap.xml",
        "projects.json",
        "previews.json",
        "status.json",
        "config/default.toml",
    ]
    for rel in required:
        path = ROOT / rel
        assert path.is_file(), f"Missing required file: {rel}"


def test_cname_matches_domain():
    cname = (ROOT / "CNAME").read_text(encoding="utf-8").strip()
    assert cname == "www.livive.net"


def test_json_manifests_valid():
    for name in ("projects.json", "previews.json", "status.json"):
        data = json.loads((ROOT / name).read_text(encoding="utf-8"))
        assert data, f"{name} should not be empty"


def test_sitemap_valid_xml():
    tree = ET.parse(ROOT / "sitemap.xml")
    root = tree.getroot()
    assert root.tag.endswith("urlset")


def test_config_default_toml_valid():
    with (ROOT / "config" / "default.toml").open("rb") as f:
        cfg = tomllib.load(f)
    assert cfg["site"]["cname"] == "www.livive.net"
