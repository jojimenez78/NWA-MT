#!/usr/bin/env bash
# Preflight para grabar el video de NWA-MT.
# No modifica el laboratorio: solo comprueba que todo esté listo.
# Uso: ./scripts/preflight_video.sh
set -uo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$RAIZ"

PY="$RAIZ/../.venv/bin/python"
if [[ ! -x "$PY" ]]; then
  PY="$(command -v python3)"
fi

# El MCP y Ansible pueden leer ~/.nwa/password, pero probar_con_lab.sh y
# algunas comprobaciones necesitan la variable. No se imprime.
if [[ -z "${LAB_PASS_MT_LAB:-}" && -f "$HOME/.nwa/password" ]]; then
  LAB_PASS_MT_LAB="$(cat "$HOME/.nwa/password")"
  export LAB_PASS_MT_LAB
fi

ok=0
fail=0
aviso=0
pasa() { echo "  ok    $1"; ok=$((ok + 1)); }
falla() { echo "  FAIL  $1"; fail=$((fail + 1)); }
avisa() { echo "  aviso $1"; aviso=$((aviso + 1)); }

echo "== 1. Archivos de la demo =="
for archivo in \
  docs/guion_video.md \
  scripts/ver_log.py \
  scripts/preflight_video.sh \
  scripts/catalogo_mcp.py \
  scripts/nwa_confirm.py \
  .opencode/agents/nwa.md \
  opencode.json; do
  if [[ -f "$archivo" ]]; then pasa "$archivo"; else falla "falta $archivo"; fi
done

echo "== 2. TAP y routers =="
if ip -br addr show tap-lab1 2>/dev/null | grep -q "10.60.30.1/24"; then
  pasa "tap-lab1 con 10.60.30.1/24"
else
  falla "tap-lab1 no tiene 10.60.30.1/24 (sudo ./scripts/lab_up.sh)"
fi
for ip in 10.60.30.182 10.60.30.183 10.60.30.184; do
  if ping -c 1 -W 2 "$ip" >/dev/null 2>&1; then
    pasa "ping $ip"
  else
    falla "ping $ip (revisar GNS3 / Start all)"
  fi
done

echo "== 3. Estado de los routers =="
ESTADO_ANSIBLE="$("$PY" scripts/estado_router.py --equipo mt-ansible 2>/dev/null | tail -1)"
if echo "$ESTADO_ANSIBLE" | grep -q '"gateway": "10.60.30.1"'; then
  pasa "mt-ansible con gateway 10.60.30.1"
else
  falla "mt-ansible sin gateway 10.60.30.1"
fi
if echo "$ESTADO_ANSIBLE" | grep -q '"192.168.100.1/24"'; then
  pasa "mt-ansible con LAN 192.168.100.1/24"
else
  falla "mt-ansible sin LAN 192.168.100.1/24"
fi
ESTADO_SUC="$("$PY" scripts/estado_router.py --equipo mt-sucursal 2>/dev/null | tail -1)"
if echo "$ESTADO_SUC" | grep -q '"gateway": "10.0.12.1"'; then
  pasa "mt-sucursal con gateway 10.0.12.1"
else
  falla "mt-sucursal sin gateway 10.0.12.1"
fi

echo "== 4. PCs con Internet =="
if command -v docker >/dev/null 2>&1; then
  for pc in PC1 PC2 PC-SUC; do
    nombre="$(docker ps --format '{{.Names}}' 2>/dev/null | grep "GNS3.$pc\." | head -1)"
    if [[ -z "$nombre" ]]; then
      falla "$pc no está arriba en Docker"
    elif docker exec "$nombre" ping -c 1 -W 2 8.8.8.8 >/dev/null 2>&1; then
      pasa "$pc con Internet"
    else
      falla "$pc sin Internet"
    fi
  done
else
  avisa "Docker no está disponible; no se pudieron probar las PCs"
fi

echo "== 5. Firewall y NAT =="
for equipo in mt-ansible mt-sucursal; do
  TMP="$(mktemp)"
  if ansible-playbook -i scripts/inventario.yaml playbooks/03_auditar_firewall.yml \
      -l "$equipo" -e "nwa_salida=$TMP" >/dev/null 2>&1; then
    if "$PY" - "$TMP" <<'PY' >/dev/null 2>&1
import json, sys
datos = json.load(open(sys.argv[1], encoding="utf-8"))
raise SystemExit(0 if not datos.get("ips_bloqueadas") else 1)
PY
    then
      pasa "$equipo sin bloqueos"
    else
      falla "$equipo tiene IPs bloqueadas"
    fi
    if "$PY" - "$TMP" "$equipo" <<'PY' >/dev/null 2>&1
import json, sys
datos = json.load(open(sys.argv[1], encoding="utf-8"))
nat = datos.get("nat") or []
esperado = {
    "mt-ansible": "ether1",
    "mt-sucursal": "ether3",
}.get(sys.argv[2], "")
raise SystemExit(0 if any(
    r.get("action") == "masquerade" and r.get("out_interface") == esperado
    for r in nat
) else 1)
PY
    then
      pasa "$equipo con NAT masquerade por su WAN"
    else
      avisa "$equipo sin NAT por su WAN (el agente lo puede crear en el caso 2)"
    fi
  else
    falla "no se pudo auditar $equipo"
  fi
  rm -f "$TMP"
done

echo "== 6. Tokens y credenciales =="
if python3 scripts/nwa_confirm.py --listar 2>/dev/null | grep -q "No hay cambios pendientes"; then
  pasa "sin tokens pendientes"
else
  falla "hay tokens pendientes (python3 scripts/nwa_confirm.py --listar)"
fi
if grep -RInE "LAB_PASS_MT_LAB='admin'|admin/admin" \
    README.md CONTEXTO_AGENTE.txt docs/ 2>/dev/null | head -5; then
  falla "hay credenciales literales en la documentación"
else
  pasa "documentación sin credenciales literales"
fi
if [[ -f "$HOME/.nwa/password" ]]; then
  pasa "respaldo ~/.nwa/password presente"
else
  falla "falta ~/.nwa/password"
fi

echo "== 7. Suite offline y catálogo =="
if ./scripts/verificar_catalogo.sh >/tmp/nwa-preflight-offline.log 2>&1; then
  pasa "verificar_catalogo.sh"
else
  falla "verificar_catalogo.sh (ver /tmp/nwa-preflight-offline.log)"
  tail -5 /tmp/nwa-preflight-offline.log
fi
HERRAMIENTAS="$(
  printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' \
    | ./scripts/nwa_mcp.sh 2>/dev/null \
    | "$PY" -c 'import json,sys; print(len(json.load(sys.stdin)["result"]["tools"]))' \
      2>/dev/null
)"
if [[ "$HERRAMIENTAS" == "5" ]]; then
  pasa "el MCP expone 5 herramientas"
else
  falla "el MCP no expone 5 herramientas"
fi

echo "== 8. Agente y logs =="
if grep -q 'effect: deny' .opencode/agents/nwa.md \
    && ! grep -qE 'action: (shell|edit)' .opencode/agents/nwa.md; then
  pasa "agente nwa sin shell ni edición"
else
  falla "revisar permisos de .opencode/agents/nwa.md"
fi
if mkdir -p logs 2>/dev/null && [[ -w logs ]]; then
  pasa "carpeta logs/ escribible"
else
  falla "no se puede escribir logs/"
fi

echo "== 9. Proceso MCP con el código actual =="
MTIME=0
for archivo in scripts/catalogo_mcp.py scripts/nwa_log.py scripts/estado_router.py; do
  T="$(stat -c %Y "$archivo" 2>/dev/null || echo 0)"
  if (( T > MTIME )); then MTIME="$T"; fi
done
EDAD_CODIGO=$(( $(date +%s) - MTIME ))
if (( EDAD_CODIGO < 0 )); then EDAD_CODIGO=0; fi
PIDS_MCP="$(pgrep -f 'scripts/catalogo_mcp.py' 2>/dev/null || true)"
if [[ -z "$PIDS_MCP" ]]; then
  pasa "no hay MCP en ejecución; se iniciará al abrir el agente"
else
  OBSOLETO=0
  for pid in $PIDS_MCP; do
    ET="$(ps -o etimes= -p "$pid" 2>/dev/null | tr -d ' ')"
    [[ -z "$ET" ]] && continue
    if (( ET > EDAD_CODIGO + 5 )); then
      OBSOLETO=1
    fi
  done
  if (( OBSOLETO == 0 )); then
    pasa "el MCP en ejecución cargó el código actual"
  else
    falla "hay un MCP viejo; ejecutá 'opencode service restart' (o cerrá y abrí OpenCode)"
  fi
fi

echo
echo "Resultado preflight: $ok ok, $fail fallos, $aviso avisos"
if (( fail == 0 )); then
  echo "LISTO PARA GRABAR"
  exit 0
fi
echo "REVISAR ANTES DE GRABAR"
exit 1
