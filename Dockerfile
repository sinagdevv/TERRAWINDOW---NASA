FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    OMP_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1 \
    MKL_NUM_THREADS=1 \
    NUMBA_NUM_THREADS=1 \
    GDAL_CACHEMAX=32 \
    TERRAWINDOW_DATA_DIR=/app/backend/data \
    TWGEO_DATA_DIR=/app/backend/data \
    TWGEO_CACHE_DIR=/tmp/terrawindow-cache \
    TWGEO_KERNEL_DIR=/app/solar_geometry_engine/kernels/kernels \
    TWGEO_MARS_MEGDR32_DIR=/app/solar_geometry_engine/data/mars/mola_megdr/source

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends bash libexpat1 \
    && rm -rf /var/lib/apt/lists/*

COPY solar_geometry_engine ./solar_geometry_engine
COPY backend ./backend
COPY docs/SCIENTIFIC_REFERENCES.md ./docs/SCIENTIFIC_REFERENCES.md
COPY scripts/start-render.sh ./scripts/start-render.sh

RUN python -m pip install --no-cache-dir \
      ./solar_geometry_engine \
      './backend/geoprocessing[layer4]' \
      ./backend/gateway \
      ./backend/data_integration
COPY scripts/provision_render_data.py ./scripts/provision_render_data.py
RUN python ./scripts/provision_render_data.py
COPY scripts/warm_rehearsal_numba_cache.py ./scripts/warm_rehearsal_numba_cache.py
RUN python ./scripts/warm_rehearsal_numba_cache.py
RUN python -m pip install --no-cache-dir --upgrade "pip>=26.2" \
    && chmod +x ./scripts/start-render.sh \
    && mkdir -p /tmp/terrawindow-cache

EXPOSE 10000
CMD ["/app/scripts/start-render.sh"]
