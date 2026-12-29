#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -x ".venv/bin/python" ]; then
  echo "[PROATI] Criando ambiente virtual Python na primeira execução..."
  python3 -m venv .venv
  .venv/bin/pip install --upgrade pip
  .venv/bin/pip install -e .
fi

echo "[PROATI] Painel disponível em http://127.0.0.1:8000"
exec .venv/bin/uvicorn proati.main:app --host 0.0.0.0 --port 8000
