"""Browser checks for the locally served catalog.

Scope is deliberately local: open a project from the catalog, compare its
destination with ``projects.json`` and exercise locally available interaction
(search, modal, deep link). Live demos and remote availability are reported
separately by ``scripts/report_remote_availability.py`` and are never asserted
here.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from playwright.sync_api import Page, expect

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = json.loads((ROOT / "projects.json").read_text(encoding="utf-8"))
PROJECTS = {project["key"]: project for project in MANIFEST["projects"]}


def _dismiss_cookie_banner(page: Page) -> None:
    banner = page.locator("#cookie-banner")
    if banner.count() and banner.is_visible():
        page.locator("#cookie-decline-btn").click()


def _visible_search(page: Page):
    search = page.locator("#search-input")
    if not search.is_visible():
        page.locator("#nav-toggle-btn").click()
        search = page.locator("#accordion-search-input")
    expect(search).to_be_visible()
    return search


def _expect_modal_for(page: Page, project: dict) -> None:
    backdrop = page.locator("#modal-backdrop")
    expect(backdrop).to_have_class(re.compile(r"\bopen\b"), timeout=15_000)
    expect(page.locator("#modal-title")).to_have_text(project["display_title"])

    if project.get("has_live_demo"):
        expect(page.locator("#modal-play-btn")).to_have_attribute("href", project["live_url"])
        expect(page.locator("#modal-links")).to_contain_text("Play Live App")
    else:
        expect(page.locator("#modal-play-btn")).to_have_attribute("href", project["repo_url"])
        expect(page.locator("#modal-play-label")).to_have_text("Open Repo")
    if project.get("repo_url"):
        expect(page.locator("#modal-repo-btn")).to_have_attribute("href", project["repo_url"])


def test_search_opens_project_modal_with_manifest_destination(page: Page, site_url: str):
    project = PROJECTS["lumentera"]
    page.goto(f"{site_url}/", wait_until="domcontentloaded")
    cards = page.locator("#categories-container .card-item")
    expect(cards.first).to_be_visible(timeout=15_000)
    total_before = cards.count()
    assert total_before > 1

    _dismiss_cookie_banner(page)
    search = _visible_search(page)
    search.fill("Lumentera")
    filtered = page.locator('#categories-container .card-item[data-project-key="lumentera"]')
    expect(filtered).to_have_count(1, timeout=10_000)
    assert cards.count() == 1
    assert cards.count() < total_before

    filtered.click()
    _expect_modal_for(page, project)

    page.locator("#modal-close-btn").click()
    expect(page.locator("#modal-backdrop")).not_to_have_class(re.compile(r"\bopen\b"))


def test_catalog_card_click_opens_modal_with_manifest_destination(page: Page, site_url: str):
    project = PROJECTS["bym-livive-net"]
    page.goto(f"{site_url}/", wait_until="domcontentloaded")
    card = page.locator(
        f'#categories-container .card-item[data-project-key="{project["key"]}"]'
    ).first
    expect(card).to_be_visible(timeout=15_000)
    card.scroll_into_view_if_needed()
    card.click()
    _expect_modal_for(page, project)


def test_deep_link_opens_modal_and_repo_fallback_matches_manifest(page: Page, site_url: str):
    live_project = PROJECTS["bym-livive-net"]
    page.goto(
        f"{site_url}/#project={live_project['key']}", wait_until="domcontentloaded"
    )
    _expect_modal_for(page, live_project)

    repo_only_key = "ai_chat_distil_01"
    repo_only = PROJECTS[repo_only_key]
    assert not repo_only.get("has_live_demo")
    page.goto(f"{site_url}/#project={repo_only_key}", wait_until="domcontentloaded")
    _expect_modal_for(page, repo_only)

    page.keyboard.press("Escape")
    expect(page.locator("#modal-backdrop")).not_to_have_class(re.compile(r"\bopen\b"))


def test_blocked_requests_are_third_party_only(page: Page, site_url: str, blocked_requests):
    page.goto(f"{site_url}/", wait_until="domcontentloaded")
    expect(page.locator("#categories-container .card-item").first).to_be_visible(timeout=15_000)
    assert all("127.0.0.1" not in url for url in blocked_requests)
