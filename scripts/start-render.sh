#!/bin/bash
set -eu

PORT="${PORT:-10000}"
export PORT
GATEWAY_ALLOWED_ORIGINS="${GATEWAY_ALLOWED_ORIGINS:-https://terrawindow.vercel.app}"
GATEWAY_UPSTREAM="http://127.0.0.1:8000"
GATEWAY_MAX_HEAVY="${GATEWAY_MAX_HEAVY:-1}"
export GATEWAY_ALLOWED_ORIGINS GATEWAY_UPSTREAM GATEWAY_MAX_HEAVY

uvicorn terrawindow_geo.api.app:app --host 127.0.0.1 --port 8000 --workers 1 &
geo_pid=$!
uvicorn terrawindow_gateway.app:app --host 0.0.0.0 --port "$PORT" --workers 1 &
gateway_pid=$!

shutdown() {
  trap - TERM INT
  kill -TERM "$gateway_pid" "$geo_pid" 2>/dev/null || true
  wait "$gateway_pid" 2>/dev/null || true
  wait "$geo_pid" 2>/dev/null || true
}
trap shutdown TERM INT

ready=0
for _ in $(seq 1 180); do
  if ! kill -0 "$geo_pid" 2>/dev/null || ! kill -0 "$gateway_pid" 2>/dev/null; then
    echo "TERRAWINDOW process exited during startup" >&2
    exit 1
  fi
  if (echo > /dev/tcp/127.0.0.1/8000) 2>/dev/null \
    && (echo > "/dev/tcp/127.0.0.1/$PORT") 2>/dev/null; then
    if python -c 'import os,urllib.request; urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=2); urllib.request.urlopen("http://127.0.0.1:"+os.environ["PORT"]+"/health", timeout=2)' 2>/dev/null; then
      ready=1
      break
    fi
  fi
  sleep 1
done
if [ "$ready" -ne 1 ]; then
  echo "TERRAWINDOW failed its internal or public gateway readiness check" >&2
  exit 1
fi

echo "TERRAWINDOW gateway ready on 0.0.0.0:$PORT; scientific API is private on 127.0.0.1:8000"
set +e
wait -n "$geo_pid" "$gateway_pid"
status=$?
set -e
shutdown
exit "$status"
