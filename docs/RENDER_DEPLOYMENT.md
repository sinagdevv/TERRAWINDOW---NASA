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
| Plan | `free` ($0; 512 MiB RAM, 0.1 CPU) |
| Health check | `/health` |
| Start command | Dockerfile `CMD`; leave Render's Docker Command blank |
| Port | Render supplies `PORT`; gateway binds to `0.0.0.0:$PORT` |
| Internal API | `127.0.0.1:8000` only |
| Persistent disk | None; image includes read-only source datasets, cache is under `/tmp` |

`render.yaml` declares these settings. Keep the service on Render Free ($0): it has 512 MiB RAM, 0.1 CPU, an ephemeral filesystem, and may suspend after 15 idle minutes. The service has no persistent disk: the deploy image provisions fixed input assets during its build, and all computed caches are disposable. Full scientific requests run close to the gateway timeout; see the measured limits below.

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

**Free-tier verdict: usable with a tight computation-time margin.** A prior public Render Free run of the exact seven-day Moon request returned 84 observations in 159.2 seconds (reported by the project owner). In this fresh local 512 MiB/0.1 CPU container, the same request reached the gateway's 170-second timeout. A 36-observation Mars run completed in 167.13 seconds after Mars Numba cache warmup. Timing varies with host CPU scheduling; a 504 remains possible. Do not upgrade the service or incur cost.

## Performance recovery (2026-12-04)

Profiling found first-call Numba compilation was the dominant cold-request cost: the original two-observation profile spent 15.8 of 18.1 profiled seconds compiling Numba dispatchers. Raster opens took 0.05 seconds, terrain-cache preparation 2.95 seconds including compilation, and ten SPICE furnish calls 0.14 seconds. Existing terrain preprocessing was already shared across samples; no scientific method, resolution, or sampling interval changed.

The image runs one real Earth, Moon and Mars observation against the packaged datasets during the Docker build so Numba's existing `cache=True` kernels are present in the image. This build-time warmup uses the same evaluator and preserves `NOT_VALIDATED`; it does not change user request resolution, sampling, or calculation methods. On the final Render-equivalent local container, readiness returned in 83.11 seconds after a cold start. The exact frontend-default Earth request returned 48 observations in 135.62 seconds; the exact Mars request returned 36 observations and 3 windows in 167.13 seconds. Mars Layer 5 returned HTTP 200 in 9.05 seconds with `INDETERMINATE`, retaining the Layer 4 MOLA provenance and `NOT_VALIDATED`. The cgroup high-water mark on the final Earth/Mars image run was 253,739,008 bytes (242.0 MiB), with zero memory-limit or OOM events. The exact 84-observation Moon request reached the gateway's 170-second timeout in a prior local run at the same memory/CPU limit. A prior public Free run returned 84 observations in 159.2 seconds as reported by the project owner; local-versus-public timing variance remains a risk.

Keep the gateway's existing 170-second timeout and single-heavy-request limit; do not mask a slow computation by retrying scientific POSTs. The local Moon timeout versus the previously successful public run is a remaining variance risk. The frontend's startup recovery retries only health, readiness, and dataset GETs for up to 150 seconds.

This performance change was prepared with OpenAI Codex. It changes only build-time cache warmup and deployment documentation; no generated scientific data, scientific conclusions, frontend code, or NASA branding were added. The submitted project disclosure should be reviewed by the team before publishing this branch.

## Competition, licensing, and security boundaries

This branch adds build-time performance warmups, a host-independent path guard, and repository-relative source paths in generated result provenance; scientific methods and outputs are unchanged. The repository cites source datasets and describes SI use in its README. Original TERRAWINDOW software is licensed under MIT; third-party data, kernels, and dependencies retain their own terms. Copernicus attribution and NAIF redistribution terms are recorded above; PDS and LOLA provenance and checksums remain in the source records and `docs/SCIENTIFIC_REFERENCES.md`. The project owner confirmed organizer clearance for infrastructure restoration and necessary associated fixes; this does not establish permission for unrelated post-deadline product changes.

The original competition submission remains identifiable in Git history; no Space Apps project page content was changed. The official 2026 Project Submission Guide allows SI use with disclosure and requires teams to cite code and resources, including open-source materials; it does not expressly address post-deadline software fixes. The project owner confirmed organizer clearance for this infrastructure restoration and necessary associated fixes. [Official Project Submission Guide](https://www.spaceappschallenge.org/resources/project-submission-guide/) [Challenge terms](https://www.spaceappschallenge.org/legal/)
