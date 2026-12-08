# Architecture & Operations

> **Generated repo — do not hand-edit.** The source catalog, media, pipeline, and
> QA live in the private `backend-livive-net` repo. This checkout is written by
> `node publish.mjs` there.

## What lives here

| Path | Source |
| --- | --- |
| `index.html` | `build_site.mjs` (interactive catalogue template) |
| `projects.json`, `previews.json` | backend catalogs (generated for publication) |
| `p/` | `_bootstrap/render.mjs` static project pages |
| `sitemap.xml`, `robots.txt` | `_bootstrap/render.mjs` |
| `404.html`, `status.html`, `status.json` | backend static assets + `monitor.py` output |
| `og.png`, `favicon.ico` | backend root |
| `thumbnails/`, `previews/`, `audio/` | backend media source |
| `CNAME` | maintained here by hand (`www.livive.net`) |
| `README.md`, `docs/` | maintained here by hand |
| `config/default.toml` | site and local server configuration |
| `docker/` | `Dockerfile` and `compose.yaml` for local static serving |
| `tests/` | `pytest` validation suite for manifests, XML, and config |

## Deploy

`.github/workflows/deploy.yml` publishes the repository root to GitHub Pages on
every push to `main`. `CNAME` binds the site to `www.livive.net`; no DNS change
is needed for normal publishes.

## Rebuild

From the backend:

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

- `publish.mjs` does **not** overwrite `CNAME` or `README.md`.
- `p/*` pages and `sitemap.xml` are generated from `projects.json`; adding a
  project requires a backend change, not a change here.
- If the site looks stale after a backend monitor commit, re-run `publish.mjs`
  in the backend and push.
