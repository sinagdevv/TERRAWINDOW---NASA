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

## Local validation (2026-12-04)

- `docker build -t terrawindow-api:render .` passed from the repository root. A cold local build provisioned all inputs with SHA-256 checks in 553.7 seconds; the final image is 2,059,858,249 bytes. The final pip security update reused the verified data layers.
- The final image passed `/health` under `--memory=512m --memory-swap=512m --cpus=0.1` and became ready in 69.2 seconds. `/v1/datasets` reported five ready stored datasets; `/v1/rehearsal/status` reported Earth, Moon, and Mars available and all eight required kernel files present. The Vercel CORS preflight returned 204 with `Access-Control-Allow-Origin: https://terrawindow.vercel.app`.
- At 512 MiB/0.1 CPU, one-sample real calculations returned Earth `ILLUMINATED` in 157.31 seconds and Mars `SURFACE_FACING_AWAY` in 151.44 seconds. The one-sample Moon request reached the gateway's 170-second timeout (504 after 173.52 seconds). Its cgroup peak reached 536,870,912 bytes, with 1,883 memory-limit events and no OOM kill.
- In local resource benchmarks, the two-sample Moon request passed in 61.26 seconds at 512 MiB/0.2 CPU, and in 11.09 seconds at 512 MiB/1 CPU. At 1 CPU its cgroup peak was 317,554,688 bytes. These CPU benchmarks ran with host file cache already warm. The smallest successful configuration tested was 512 MiB/0.2 CPU for that two-sample Moon request; it does not establish that the full seven-day frontend default meets the gateway timeout.
- The final image uses pip 26.3. `pip-audit` found no known vulnerabilities in auditable installed Python packages. It could not query the three private, local TERRAWINDOW distributions (`terrawindow-data`, `terrawindow-gateway`, and `terrawindow-geo`) from PyPI.
- A secret-pattern scan found no matches in tracked working files or reachable Git history for AWS access keys, GitHub tokens, Slack tokens, PEM private keys, or long `sk-` keys. This is a bounded pattern scan, not a full Gitleaks scan.

**Free-tier verdict: HOLD for production.** Health, startup, discovery, and CORS fit the free instance. The 0.1 CPU allocation is too slow for real Moon requests and leaves Earth/Mars close to the gateway timeout. Keep Free only for a preview; the first resource level demonstrated to complete a two-sample Moon request was 512 MiB/0.2 CPU, which is above Free's 0.1 CPU. No paid instance has been selected or deployed.

## Competition, licensing, and security boundaries

This branch changes infrastructure only; it leaves the competition submission, scientific methods, and frontend source untouched. The repository already cites the source datasets and describes SI tool use in its README. However, there is no tracked license file and the README says no license has been added. The 2026 participant terms require original solution materials to be freely available or OSI licensed and require sources to be cited. Resolve the repository's intended license before publishing this branch or making the service public. Copernicus attribution and the NAIF unmodified-kernel redistribution terms are recorded above; PDS and LOLA provenance and checksums are retained in the source data records and `docs/SCIENTIFIC_REFERENCES.md`.

No remote push or Render deployment has been performed. Local container validation does not establish that Render can reach every upstream data host during its Docker build or that the deployed Render URL passes live checks.
