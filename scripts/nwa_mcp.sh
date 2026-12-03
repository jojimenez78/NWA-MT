#!/usr/bin/env bash
# Arranca el servidor MCP del catálogo NWA-MT usando el intérprete del proyecto
# (el que tiene Netmiko). Resuelve rutas absolutas para evitar advertencias.
set -euo pipefail

AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RAIZ="$(cd "$AQUI/.." && pwd)"
VENV_BIN="$(cd "$RAIZ/../.venv/bin" && pwd)"

exec "$VENV_BIN/python" "$AQUI/catalogo_mcp.py" "$@"
