# Architecture & Operations

> **Output repository.** The publish pipeline lives upstream in the private
> `backend-livive-net` repository (`node publish.mjs`, `build_site.mjs`,
> `_bootstrap/render.mjs`, `_bootstrap/merge.py`). This checkpoint is written by
> that pipeline, but a small set of files is maintained here by hand (see the
> ownership table below). Generator fixes belong upstream, not in this repo.

## Ownership boundary

| Path | Owner | Notes |
| --- | --- | --- |
| `index.html` | Generated (`build_site.mjs`) | Interactive catalog template plus inline `INITIAL_PROJECTS`/`INITIAL_PREVIEWS` copies |
| `projects.json`, `previews.json` | Generated (`build_site.mjs` / backend catalogs) | Published manifests; monitor fields in `projects.json` refresh on publish |
| `p/` | Generated (`_bootstrap/render.mjs`) | One static SEO page per project key |
| `sitemap.xml`, `robots.txt` | Generated (`_bootstrap/render.mjs`) | Rebuilt from the catalog |
| `404.html`, `status.html`, `status.json` | Generated (backend assets / `monitor.py`) | `status.json` is a snapshot, not a live CI assertion |
| `og.png`, `favicon.ico` | Generated (backend root) | Copied by `publish.mjs` |
| `thumbnails/`, `previews/`, `audio/` | Generated (mirrored media) | Copied from the backend source by `publish.mjs` |
| `CNAME` | Maintained here | `www.livive.net`; `publish.mjs` does not overwrite it |
| `README.md`, `docs/` | Maintained here | `publish.mjs` does not overwrite them |
| `config/default.toml` | Maintained here | Site and local server configuration |
| `docker/` | Maintained here | Static nginx image and compose for local serving |
| `tests/` | Maintained here | Contract tests, synthetic fixture, and Playwright browser tests |
| `scripts/` | Maintained here | Optional remote availability report (network report, not CI assertion) |
| `.github/workflows/` | Maintained here | `ci.yml` (tests) and `deploy.yml` (Pages) |
| `pyproject.toml`, `uv.lock`, `.python-version`, `.gitignore` | Maintained here | Python and test dependency metadata |

### What `publish.mjs` does, and does not do

`publish.mjs` runs the upstream merge (`_bootstrap/merge.py`), builds the site
(`build_site.mjs`), mirrors `thumbnails/`, `previews/`, `audio/`, `favicon.ico`,
`og.png`, `404.html`, `status.html`, `status.json`, and renders `p/`,
`sitemap.xml`, and `robots.txt`. It does **not** overwrite `README.md`, `docs/`,
`CNAME`, `config/`, `docker/`, `tests/`, `scripts/`, `.github/`, `pyproject.toml`,
`uv.lock`, `.python-version`, or `.gitignore`.

**Ownership caveats (upstream generator work):**

- `publish.mjs` mirrors directories with recursive copy and does not prune
  destination files, and `render.mjs` does not delete removed `p/<key>/` pages.
  Removed or renamed projects can leave stale media or pages until the generator
  learns to prune outputs. Fix that upstream.
- `p/aom/index.html` currently links the manifest demo URL
  `https://aom.livive.net/?fb=high` rather than the manifest `live_url`
  `https://aom.livive.net/`. This is generated upstream and is reported
  explicitly by `tests/site_contract.py`; fix it in `render.mjs` upstream rather
  than hand-editing generated pages here.
- Do not copy `publish.mjs`, `build_site.mjs`, or `render.mjs` into this repo.
  Public contributors and CI cannot run the private backend; they enforce the
  generated output contract in `tests/`.

## Tests

`tests/test_site.py` keeps the original static file/CNAME/TOML/XML checks.
`tests/site_contract.py` validates the generated artifact against the manifest
contract and can run standalone (`python3 -m tests.site_contract .`):

- unique keys, counts, `has_live_demo`/`live_url` consistency, categories;
- `p/<key>/index.html` canonical URL and manifest destination (with project ID in
  every error), including `aom` reported explicitly;
- `sitemap.xml` hosts, coverage, duplicates, and stale pages;
- inline `INITIAL_PROJECTS`/`INITIAL_PREVIEWS` equal to the JSON manifests;
- preview keys and local media references exist (remote preview URLs are never
  fetched).

`tests/test_contract.py` runs the same validator against the real repository and
against a small synthetic site under `tests/fixtures/mini_site/`. Negative tests
copy the fixture to `tmp_path`, break a destination, remove an entry or media,
and assert a non-zero result naming the project ID.

`tests/browser/test_catalog.py` serves this repository locally, aborts every
third-party request, and uses Playwright/Chromium to search, click a catalog
card, open a deep link, and compare the modal's destination (and repository
fallback) with `projects.json`. It does not navigate to remote demos.

Remote demo availability is reported separately by
`scripts/report_remote_availability.py`; its JSON output is informational and is
not part of the required test job. Do not assert `status.json` freshness against
`projects.json` in CI.

## Deploy

`.github/workflows/deploy.yml` publishes the repository root to GitHub Pages on
every push to `main`. `CNAME` binds the site to `www.livive.net`; no DNS change
is needed for normal publishes. `deploy.yml` is a separate workflow and is
**not currently gated by `ci.yml`** — a red CI run does not stop Pages from
shipping. Check CI status before pushing to `main` or merge a deploy gate only
with owner approval.

## Rebuild

From the private backend:

```bash
node publish.mjs
git -C www-livive-net add -A
git -C www-livive-net commit -m "chore(publish): rebuild site"
git -C www-livive-net push origin main
```

CI publishing is optional and not currently configured (manual publish is the
chosen path). If enabled, the `publish-www` workflow does the same once
`WWW_DEPLOY_TOKEN` is set.

## Rollback

Revert to a prior commit in this repo, then bump the backend submodule pointer:

```bash
git log --oneline
git revert <bad-commit>
git push origin main
```

## Notes

- `publish.mjs` does **not** overwrite `CNAME`, `README.md`, `docs/`, `config/`,
  `docker/`, `tests/`, `scripts/`, or workflow/dependency metadata.
- `p/*` pages and `sitemap.xml` are generated from `projects.json`; adding a
  project requires a backend change, not a change here.
- If the site looks stale after a backend monitor commit, re-run `publish.mjs`
  in the backend and push.
