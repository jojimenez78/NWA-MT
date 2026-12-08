#!/usr/bin/env bash
# Exporta una sesión de OpenCode a logs/ para adjuntarla como evidencia.
# Uso:
#   ./scripts/exportar_sesion.sh                 # la sesión más reciente
#   ./scripts/exportar_sesion.sh ses_xxxxxxxx    # una sesión concreta
set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$RAIZ"
mkdir -p logs

SESION="${1:-}"
if [[ -z "$SESION" ]]; then
  SESION="$(opencode session list 2>/dev/null | awk 'NR==1 {print $1}')"
fi
if [[ -z "$SESION" ]]; then
  echo "No se pudo detectar la sesión." >&2
  echo "Pasá el ID: ./scripts/exportar_sesion.sh ses_..." >&2
  exit 2
fi

SALIDA="logs/opencode-${SESION}.json"
opencode session export "$SESION" --sanitize > "$SALIDA"
echo "Sesión exportada: $SALIDA"
echo "Tamaño: $(wc -c < "$SALIDA") bytes"
