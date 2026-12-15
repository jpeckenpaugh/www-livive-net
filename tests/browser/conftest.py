"""Fixtures for local-only browser tests.

The site is served from the repository root over loopback HTTP. Every request
to a non-local host is aborted, so these tests never depend on third-party
analytics, the INDEX widget, remote preview media, or live demo availability.
"""

from __future__ import annotations

import functools
import http.server
import threading
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Browser, Page, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
LOCAL_HOSTS = {"127.0.0.1", "localhost"}


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        pass


@pytest.fixture(scope="session")
def site_url():
    handler = functools.partial(_QuietHandler, directory=str(ROOT))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address[:2]
    try:
        yield f"http://{host}:{port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


@pytest.fixture(scope="session")
def browser() -> Browser:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            yield browser
        finally:
            browser.close()


@pytest.fixture
def blocked_requests() -> list[str]:
    return []


@pytest.fixture
def page(browser: Browser, site_url: str, blocked_requests: list[str]) -> Page:
    context = browser.new_context(viewport={"width": 1280, "height": 800}, locale="en-US")

    def route_handler(route):
        request_url = route.request.url
        host = urlsplit(request_url).hostname or ""
        if host in LOCAL_HOSTS:
            route.continue_()
        else:
            blocked_requests.append(request_url)
            route.abort()

    context.route("**/*", route_handler)
    page = context.new_page()
    try:
        yield page
    finally:
        context.close()
