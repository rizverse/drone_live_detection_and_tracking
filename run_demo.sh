#!/usr/bin/env bash
set -euo pipefail

repo="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
video="${1:-${REPLAY_VIDEO:-$repo/samples/drone-field-demo.mp4}}"
if [[ "$video" != /* && ! "$video" =~ ^[[:alpha:]]: ]]; then
    video="$PWD/$video"
fi
if [[ ! -f "$video" ]]; then
    printf 'Replay video does not exist: %s\n' "$video" >&2
    exit 1
fi
port="${VESPER_PORT:-8000}"
if command -v cygpath >/dev/null; then
    # Let Windows npm use its native command runner and PATH.
    exec powershell.exe -NoProfile -File "$(cygpath -am "$repo/run_demo.ps1")" \
        -Video "$(cygpath -am "$video")" -Port "$port"
fi

cd -- "$repo"
mkdir -p .run
python="$repo/.venv/bin/python"
if [[ ! -x "$python" ]]; then
    if command -v python3.12 >/dev/null; then
        python3.12 -m venv .venv
    else
        python3 -m venv .venv
    fi
fi

export REPLAY_VIDEO="$video"
export PYTHONPATH="$repo"
export PYTHONUTF8=1
export DATABASE_URL="${DATABASE_URL:-sqlite:///$repo/.run/vesper.db}"
export YOLO_CONFIG_DIR="$repo/.run/ultralytics"
export PIP_CACHE_DIR="$repo/.run/pip-cache"
export PIP_DISABLE_PIP_VERSION_CHECK=1
export npm_config_cache="$repo/.run/npm-cache"
"$python" -m pip --timeout 30 --retries 2 install -r requirements.txt
npm --prefix frontend ci --legacy-peer-deps --prefer-offline --fetch-timeout=30000 --fetch-retries=2
npm --prefix frontend run build
printf 'Open http://127.0.0.1:%s/demo\n' "$port"
exec "$python" -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port "$port"
