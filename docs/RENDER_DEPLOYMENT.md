# TERRAWINDOW on Render

This is an infrastructure-only deployment path for the existing scientific API and restricted gateway. It does not change the competition frontend, data processing, or scientific methods.

## Service settings

| Render field | Value |
|---|---|
| Name | `terrawindow-api` |
| Runtime | Docker |
| Branch | `deploy/render-production` |
| Dockerfile | `./Dockerfile` |
| Docker context | `.` (repository root) |
| Plan | Free for a measured preview only |
| Health check | `/health` |
| Start command | Dockerfile `CMD`; leave Render's Docker Command blank |
| Port | Render supplies `PORT`; gateway binds to `0.0.0.0:$PORT` |
| Internal API | `127.0.0.1:8000` only |
| Persistent disk | None; image includes read-only source datasets, cache is under `/tmp` |

`render.yaml` declares these settings. Render's Free plan has 512 MB RAM, 0.1 CPU, an ephemeral filesystem, and suspends after 15 idle minutes. It is appropriate for a preview, not a production availability promise. The free service cannot retain runtime filesystem changes. The deploy image provisions fixed input assets during its build, and all computed caches are disposable.

## Environment variables

No secrets are required. Render provides `PORT`. The deployment uses these values (already declared in `render.yaml`):

```text
TERRAWINDOW_DATA_DIR=/app/backend/data
TWGEO_DATA_DIR=/app/backend/data
TWGEO_CACHE_DIR=/tmp/terrawindow-cache
TWGEO_KERNEL_DIR=/app/solar_geometry_engine/kernels/kernels
TWGEO_MARS_MEGDR32_DIR=/app/solar_geometry_engine/data/mars/mola_megdr/source
TWGEO_CORS_ORIGINS=https://terrawindow.vercel.app
GATEWAY_ALLOWED_ORIGINS=https://terrawindow.vercel.app
GATEWAY_MAX_HEAVY=1
```

`GATEWAY_UPSTREAM` is set internally to `http://127.0.0.1:8000`. Do not expose port 8000. `scripts/start-render.sh` supervises both processes, checks both health endpoints, forwards termination, and exits if either process exits.

## Assets and provenance

`scripts/provision_render_data.py` retrieves just the current demo's stored regions at image build time. It pins SHA-256 digests for the validated GeoTIFF snapshot, checks PDS MOLA 32 ppd files against the checked-in PDS provenance record, and checks all NAIF SPICE kernels against `docs/SCIENTIFIC_REFERENCES.md`. The original datasets remain outside Git and Docker build context. NASA/PDS data are cited as public domain. Copernicus GLO-30 is distributed under the free Copernicus licence with attribution. Unmodified NAIF kernels may be redistributed under NAIF's stated terms. Source and licence citations remain in each dataset record and the repository references.

Copernicus attribution for distribution: “© DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved”. Adapted products should state: “produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved”.

The Render build therefore needs outbound access to NASA PGDA, PDS Geosciences, AWS public data, and NAIF. The full data package is roughly 550 MiB before Python libraries. A first image build may take several minutes and use substantial build disk/network, even though data are streamed into the image rather than committed to Git.

## Frontend

In Vercel, set the **build-time** variable `VITE_TERRAWINDOW_API` to the HTTPS URL Render assigns, with no trailing slash, for example `https://terrawindow-api.onrender.com`. Redeploy the frontend after saving it. This replaces the expired Cloudflare tunnel URL; the current code already reads this variable and the public gateway permits `https://terrawindow.vercel.app` via CORS.

## Local verification

With Docker Desktop running, from the repository root:

```powershell
docker build -t terrawindow-api:render .
docker run --rm --name terrawindow-api -p 8787:10000 --memory=512m --memory-swap=512m --cpus=0.1 -e PORT=10000 terrawindow-api:render
```

In another terminal, check `http://127.0.0.1:8787/health`, `http://127.0.0.1:8787/v1/datasets`, and `http://127.0.0.1:8787/v1/rehearsal/status`. Confirm `ready: true` for the stored LOLA, Copernicus, and Jezero datasets and `bodies.earth`, `bodies.moon`, `bodies.mars` are true. Exercise the real `/v1/rehearsal/evaluate` request for each body from the existing frontend/API fixtures, and check `docker stats` during each run. The local container must pass these checks before a production claim is made.

## Competition and security boundaries

The 2026 NASA Space Apps participant terms require third-party resources to be cited and original solution materials to be freely available or OSI licensed; the project already lists data and software references. The official terms also permit SI tools and require disclosure when used in preparing a solution. This infrastructure branch does not edit the competition submission page or claim a human-only implementation. Review team-specific commitments before publishing this branch.

This branch does not include a Docker or live Render verification report. Secret scanning and Python dependency auditing must be run in an environment with an available scanner and a working Python installation before the remote push/deploy approval.
