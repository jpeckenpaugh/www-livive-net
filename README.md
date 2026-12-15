<p align="center">
  <a href="https://www.livive.net/">
    <img src="docs/assets/livive-banner.png" alt="Livive — interactive portfolio of games, AI/ML, vision, language, and dev tools" width="100%">
  </a>
</p>

# www-livive-net

The public GitHub Pages front end for **[www.livive.net](https://www.livive.net/)** — a
Netflix-style interactive portfolio of 90 projects spanning games, AI/ML, computer
vision, language tools, dev tools, education, and web prototypes.

[![CI](https://github.com/jpeckenpaugh/www-livive-net/actions/workflows/ci.yml/badge.svg)](https://github.com/jpeckenpaugh/www-livive-net/actions/workflows/ci.yml)
[![Pages](https://github.com/jpeckenpaugh/www-livive-net/actions/workflows/deploy.yml/badge.svg)](https://www.livive.net/)

**▶ [Browse the catalog](https://www.livive.net/)** — stream the featured billboard,
filter by category or tag, and launch 70 live demos without leaving the page.

<p align="center">
  <a href="https://www.livive.net/">
    <img src="docs/assets/catalog.webp" alt="Livive catalog with Recently Updated, Games, and AI/ML rails of live project cards" width="100%">
  </a>
</p>
<p align="center"><sub>Catalog rails · <a href="https://www.livive.net/">Browse live</a></sub></p>

> **Generated artifact with hand-maintained edges.** Catalogs, media, and `p/`
> pages come from the private `backend-livive-net` publish pipeline (`publish.mjs`,
> `build_site.mjs`, `_bootstrap/render.mjs`), which is not in this repository;
> generator fixes belong upstream. `README.md`, `docs/`, `CNAME`, `config/`,
> `docker/`, `tests/`, `scripts/`, `.github/workflows/`, `pyproject.toml`,
> `uv.lock`, `.python-version`, and `.gitignore` are maintained here, and
> `publish.mjs` does not overwrite them. The publish pipeline also does not
> prune stale `p/` pages or media after removals — see
> [Architecture & operations](docs/architecture.md) for the full ownership table.

## What it is

- **Streaming-style catalog.** Hero billboard, hover cards with muted video previews,
  category rails, search, tag filters, sorting, keyboard navigation, and a detail modal.
- **90 projects, 70 live.** Games, AI/ML experiments, computer vision, language tools,
  dev tools, education, and web apps, each with art, metadata, and live/repo state.
- **Generated static pages.** Every entry gets `p/<slug>/` with canonical, Open Graph,
  Twitter, and JSON-LD metadata, plus `sitemap.xml`, `robots.txt`, `404.html`, and a
  monitor-fed `status.json`.
- **No framework, no build step.** Hand-written HTML/CSS/JS over precomputed
  `projects.json` and `previews.json`; Pages publishes the repo root behind
  `CNAME` → `www.livive.net`.
- **Verified in CI.** `pytest` checks required files, CNAME, JSON manifests, sitemap
  XML, TOML config, the generated catalog contract (project pages, destinations,
  inline catalog copies, local preview media), and local Chromium browser flows
  (search, card modal, deep links) with third-party requests blocked. Remote demo
  availability is reported separately, not asserted locally; `deploy.yml` ships
  every push to `main` (independently of `ci.yml`).

## Quick start

```sh
uv sync --locked
uv run playwright install chromium   # once per machine
uv run pytest -v        # 21 tests: 5 static + 12 contract/fixture + 4 local browser
```

Optional remote availability report (network-dependent; never part of the local
test assertions):

```sh
python3 scripts/report_remote_availability.py --output remote-report.json
```

See [Architecture & operations](docs/architecture.md) for the generated vs.
hand-maintained ownership boundary, the known upstream `aom` page-link
difference, and why generator changes stay in the private backend.

Serve the exact Pages artifact locally with Docker:

```sh
docker compose -f docker/compose.yaml up --build
# http://localhost:8080
```

## Documentation

| Doc | Contents |
| --- | --- |
| [Architecture & operations](docs/architecture.md) | generated vs. hand-maintained files, deploy, rebuild, rollback |
| [Site configuration](config/default.toml) | canonical URL, CNAME, local server host and port |

## Project layout

```
index.html           single-page catalog (hero, rails, search, modal)
projects.json        90-entry catalog: categories, copy, links, status
previews.json        hover-preview media index
status.json          uptime and latency snapshot from the monitor
p/                   generated per-project SEO pages
thumbnails/          .webp card art
previews/            .webm/.webp hover clips and stills
audio/               UI and feature audio
docs/                architecture notes and README assets
config/              site and local server configuration
docker/              Dockerfile and compose for local serving
tests/               pytest suite: static checks, contract validator, fixture, browser tests
scripts/             optional remote availability report (not a CI assertion)
.github/workflows/   CI (static + contract + browser) and GitHub Pages deploy
```

## License

This repository does not include a `LICENSE` file. Projects linked from the catalog
keep their own licenses.

-----

[![Mapped by AI-Atlas](https://getaiatlas.com/api/badge/jpeckenpaugh/www-livive-net)](https://getaiatlas.com/projects/jpeckenpaugh/www-livive-net)
