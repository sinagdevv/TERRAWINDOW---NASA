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
| Plan | `0.5c-512mb` (Starter; measured minimum for the seven-day frontend default) |
| Health check | `/health` |
| Start command | Dockerfile `CMD`; leave Render's Docker Command blank |
| Port | Render supplies `PORT`; gateway binds to `0.0.0.0:$PORT` |
| Internal API | `127.0.0.1:8000` only |
| Persistent disk | None; image includes read-only source datasets, cache is under `/tmp` |

`render.yaml` declares these settings. Render's Free plan has 512 MB RAM, 0.1 CPU, an ephemeral filesystem, and suspends after 15 idle minutes. It timed out on the tested seven-day request, so select the measured Starter plan. The service has no persistent disk: the deploy image provisions fixed input assets during its build, and all computed caches are disposable.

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

**Free-tier verdict: HOLD for production.** Health, discovery, and CORS work, but the exact seven-day frontend default (84 Moon observations) returned 504 at 170 seconds under 512 MiB/0.1 CPU both before and after the cache warmup. Keep Free for endpoint previews only. The measured minimum that completed the full request is Starter (512 MiB/0.5 CPU); its cold and warm requests took 65.0 and 38.5 seconds respectively. The source now specifies the Starter plan, but no hosting has been purchased or deployed.

## Performance recovery (2026-12-04)

Profiling found first-call Numba compilation was the dominant cold-request cost: the original two-observation profile spent 15.8 of 18.1 profiled seconds compiling Numba dispatchers. Raster opens took 0.05 seconds, terrain-cache preparation 2.95 seconds including compilation, and ten SPICE furnish calls 0.14 seconds. Existing terrain preprocessing was already shared across samples; no scientific method, resolution, or sampling interval changed.

The image now runs one real, one-observation Moon evaluation against the packaged LOLA data during the Docker build so Numba's existing `cache=True` kernels are present in the image. On Standard limits (2 GiB/1 CPU), the exact 84-observation frontend request improved from 31.7 to 23.1 seconds cold, with sampled post-request resident memory of 254.6 and 200.1 MiB. Full outputs were field-for-field identical after excluding `generated_at`, and both preserved `NOT_VALIDATED`. At Free limits the request still reached the 170-second gateway timeout; `docker stats` samples were about 209 MiB and the container was not OOM-killed. At Starter limits it passed cold in 65.0 and 101.0 seconds across two runs, and warm in 38.5 seconds. A follow-up cgroup high-water reading was 281,886,720 bytes (268.9 MiB), with zero `high`, `max`, or OOM events.

**Recommended Render instance: Starter (512 MiB RAM, 0.5 CPU).** Standard completed the same workload cold in 22.5 seconds and warm in 25.1 seconds; the sampled resident-memory reading was 258.7 MiB. The sequential Moon, Earth, and Mars smoke run on Standard had a cgroup high-water mark of 445,317,120 bytes, with no memory-limit or OOM events. These are local Docker resource-limit results, not live Render deployment measurements. Keep the gateway's 170-second timeout and single-heavy-request limit.

This performance change was prepared with OpenAI Codex. It changes only build-time cache warmup and deployment documentation; no generated scientific data, scientific conclusions, frontend code, or NASA branding were added. The submitted project disclosure should be reviewed by the team before publishing this branch.

## Competition, licensing, and security boundaries

This branch adds a build-time performance warmup, a host-independent path guard, and repository-relative source paths in generated result provenance; scientific methods and outputs are unchanged. The repository cites source datasets and describes SI use in its README. Original TERRAWINDOW software is licensed under MIT; third-party data, kernels, and dependencies retain their own terms. Copernicus attribution and NAIF redistribution terms are recorded above; PDS and LOLA provenance and checksums remain in the source records and `docs/SCIENTIFIC_REFERENCES.md`. Organizer clearance for this specified infrastructure restoration was confirmed by the project owner; it does not establish permission for unrelated post-deadline product changes.

The authorized `deploy/render-production` branch is published at commit `8f551f318e6a81985bd63eb0b05a64a64d17927`; it has not been merged into `main`. A fresh local Docker build provisioned and checksum-verified the scientific datasets and SPICE kernels. Under a 512 MiB, 0.5 CPU container, the gateway and private backend passed readiness, the exact frontend-default seven-day Moon rehearsal returned HTTP 200 with 84 observations in 72.4 seconds, Earth returned 48 observations in 55.1 seconds, and Mars returned 36 observations in 56.6 seconds. Peak observed memory was about 359 MiB; CORS and route restrictions passed. These local checks do not establish Render's upstream build access or public deployment behavior. The official 2026 Project Submission Guide permits SI use, requires its use in code/data to be acknowledged in descriptive text and metadata, asks teams to cite all code and resources (including open-source materials), and forbids generated content from using NASA branding. Organizer clearance for this specified infrastructure restoration was confirmed by the project owner; unrelated product changes are not covered. [Official Project Submission Guide](https://www.spaceappschallenge.org/resources/project-submission-guide/) [Challenge terms](https://www.spaceappschallenge.org/legal/)
