#!/usr/bin/env bash
# Verificación offline del catálogo NWA-MT. No necesita GNS3 ni los routers.
# Uso: ./scripts/verificar_catalogo.sh
set -uo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$RAIZ"
PY="$RAIZ/../.venv/bin/python"
if [[ ! -x "$PY" ]]; then
  PY="$(command -v python3)"
fi

ok=0
fail=0
pasa() { echo "  ok   $1"; ok=$((ok + 1)); }
falla() { echo "  FAIL $1"; fail=$((fail + 1)); }

echo "== 1. Archivos del catálogo =="
for archivo in \
  playbooks/01_preparar_lan.yml \
  playbooks/02_acceso_internet.yml \
  playbooks/03_auditar_firewall.yml \
  scripts/estado_router.py \
  scripts/ruta_default.py \
  scripts/catalogo_mcp.py \
  scripts/nwa_confirm.py \
  scripts/inventario.yaml \
  opencode.json \
  .opencode/agents/nwa.md; do
  if [[ -f "$archivo" ]]; then pasa "$archivo"; else falla "falta $archivo"; fi
done

echo "== 2. Sintaxis de Python =="
if "$PY" -m py_compile scripts/estado_router.py scripts/ruta_default.py \
    scripts/catalogo_mcp.py scripts/nwa_confirm.py scripts/test_parsers.py \
    scripts/test_mcp_offline.py 2>/dev/null; then
  pasa "los scripts compilan"
else
  falla "error de sintaxis en Python"
fi

echo "== 3. Parsers de RouterOS =="
if "$PY" scripts/test_parsers.py >/dev/null 2>&1; then
  pasa "pruebas de parsers"
else
  falla "pruebas de parsers"
fi

echo "== 4. Inventario =="
if ansible-inventory -i scripts/inventario.yaml --list >/dev/null 2>&1; then
  pasa "ansible-inventory parsea"
else
  falla "ansible-inventory no parsea"
fi

echo "== 5. Sintaxis de los playbooks =="
for playbook in playbooks/*.yml; do
  if ANSIBLE_HOST_KEY_CHECKING=False ansible-playbook --syntax-check \
      -i scripts/inventario.yaml "$playbook" >/dev/null 2>&1; then
    pasa "syntax-check $playbook"
  else
    falla "syntax-check $playbook"
  fi
done

echo "== 6. El playbook apunta al grupo correcto =="
if ! grep -Rqs 'hosts: mikrotik' playbooks/; then
  pasa "no queda 'hosts: mikrotik'"
else
  falla "todavía hay 'hosts: mikrotik'"
fi

echo "== 7. Sin contraseñas hardcodeadas =="
if grep -q "lookup('env', 'LAB_PASS_MT_LAB')" scripts/inventario.yaml; then
  pasa "el inventario lee LAB_PASS_MT_LAB"
else
  falla "el inventario no lee LAB_PASS_MT_LAB"
fi
if grep -RInE "(password|passwd)[[:space:]]*[:=][[:space:]]*[\"']?admin" \
    scripts/ playbooks/ opencode.json 2>/dev/null | grep -v 'ansible_user'; then
  falla "hay una contraseña hardcodeada"
else
  pasa "no hay contraseñas hardcodeadas"
fi

if grep -q '511w' scripts/inventario.yaml; then
  pasa "el inventario configura el ancho de terminal de RouterOS"
else
  falla "falta el sufijo 511w en ansible_user"
fi
if grep -q 'nwa/password' scripts/inventario.yaml; then
  pasa "el inventario tiene respaldo de credencial local"
else
  falla "el inventario no tiene respaldo de credencial local"
fi
if grep -RqsE '^[[:space:]]*[^#[:space:]].*ansible\.utils\.ipaddr' playbooks/; then
  falla "los playbooks dependen de ansible.utils.ipaddr (requiere netaddr)"
else
  pasa "los playbooks no dependen de netaddr"
fi

echo "== 8. Catálogo MCP =="
if "$PY" scripts/catalogo_mcp.py --list-tools 2>/dev/null \
    | "$PY" -c 'import json,sys; d=json.load(sys.stdin); assert len(d["tools"])==5' \
    2>/dev/null; then
  pasa "el MCP expone 5 herramientas"
else
  falla "el MCP no expone las 5 herramientas"
fi

echo "== 9. Flujo de aprobación (R5) =="
if "$PY" scripts/test_mcp_offline.py >/dev/null 2>&1; then
  pasa "vista previa, rechazo sin aprobación y consumo del token"
else
  falla "prueba offline del MCP"
fi

echo
echo "Resultado: $ok ok, $fail fallos"
if (( fail > 0 )); then
  exit 1
fi
