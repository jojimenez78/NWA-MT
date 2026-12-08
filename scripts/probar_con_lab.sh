#!/usr/bin/env bash
# Pruebas contra el laboratorio GNS3 real.
# Requisitos: GNS3 con los nodos arrancados y tap-lab1 arriba (scripts/lab_up.sh).
# Uso:
#   read -rsp 'Contraseña del laboratorio: ' LAB_PASS_MT_LAB; echo; export LAB_PASS_MT_LAB
#   ./scripts/probar_con_lab.sh             # solo lectura
#   ./scripts/probar_con_lab.sh --cambios   # incluye preparar_lan y bloqueo
set -uo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$RAIZ"
PY="$RAIZ/../.venv/bin/python"

CAMBIOS=false
[[ "${1:-}" == "--cambios" ]] && CAMBIOS=true

if [[ -z "${LAB_PASS_MT_LAB:-}" ]]; then
  echo "ERROR: exportá LAB_PASS_MT_LAB antes de correr esto." >&2
  exit 2
fi
export ANSIBLE_HOST_KEY_CHECKING=False

echo "== 1. TAP y conectividad =="
if ! ip -br addr show tap-lab1 >/dev/null 2>&1; then
  echo "ERROR: tap-lab1 no existe. Corré: sudo ./scripts/lab_up.sh" >&2
  exit 2
fi
ip -br addr show tap-lab1
for ip in 10.60.30.182 10.60.30.183 10.60.30.184; do
  if ping -c 1 -W 2 "$ip" >/dev/null 2>&1; then
    echo "  ok   ping $ip"
  else
    echo "  FAIL ping $ip"
  fi
done

echo "== 2. SSH a mt-ansible =="
if command -v sshpass >/dev/null 2>&1; then
  # OpenSSH deshabilita la autenticación por contraseña si no hay DISPLAY ni
  # terminal (protección contra MITM). sshpass la necesita igual.
  if DISPLAY="${DISPLAY:-:0}" sshpass -p "$LAB_PASS_MT_LAB" ssh \
      -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null \
      -o ConnectTimeout=5 -o PubkeyAuthentication=no \
      -o HostKeyAlgorithms=+ssh-rsa -o PubkeyAcceptedAlgorithms=+ssh-rsa \
      "admin@10.60.30.182" "/system identity print" 2>/dev/null | grep -q name; then
    echo "  ok   SSH con contraseña"
  else
    echo "  FAIL SSH con contraseña"
  fi
else
  echo "  aviso: sshpass no instalado; SSH se prueba con Netmiko en el paso 3"
fi

echo "== 3. estado_router (lectura) =="
"$PY" scripts/estado_router.py --equipo mt-ansible

echo "== 4. auditar_firewall (lectura) =="
SALIDA="$(mktemp)"
if ansible-playbook -i scripts/inventario.yaml playbooks/03_auditar_firewall.yml \
    -l mt-ansible -e "nwa_salida=$SALIDA" >/tmp/nwa-audit.log 2>&1; then
  cat "$SALIDA"
  echo
else
  echo "  FAIL auditar_firewall; ver /tmp/nwa-audit.log" >&2
  tail -20 /tmp/nwa-audit.log >&2
fi
rm -f "$SALIDA"

if [[ "$CAMBIOS" != true ]]; then
  echo
  echo "Solo lectura terminada. Para cambios: ./scripts/probar_con_lab.sh --cambios"
  exit 0
fi

echo
echo "== 5. preparar_lan (cambio, idempotente) =="
SALIDA="$(mktemp)"
ansible-playbook -i scripts/inventario.yaml playbooks/01_preparar_lan.yml \
  -l mt-ansible -e "nwa_salida=$SALIDA" >/tmp/nwa-lan.log 2>&1 || {
    echo "  FAIL preparar_lan; ver /tmp/nwa-lan.log" >&2; tail -20 /tmp/nwa-lan.log >&2; }
cat "$SALIDA" 2>/dev/null; echo; rm -f "$SALIDA"
echo "  (segunda ejecución: debería dar changed=false)"
SALIDA="$(mktemp)"
ansible-playbook -i scripts/inventario.yaml playbooks/01_preparar_lan.yml \
  -l mt-ansible -e "nwa_salida=$SALIDA" >/tmp/nwa-lan2.log 2>&1 || true
cat "$SALIDA" 2>/dev/null; echo; rm -f "$SALIDA"

echo
echo "== 6. bloquear y permitir 192.168.100.12 =="
for accion in bloquear permitir; do
  SALIDA="$(mktemp)"
  ansible-playbook -i scripts/inventario.yaml playbooks/02_acceso_internet.yml \
    -l mt-ansible -e pc=192.168.100.12 -e "accion=$accion" \
    -e "nwa_salida=$SALIDA" >/tmp/nwa-$accion.log 2>&1 || {
      echo "  FAIL $accion; ver /tmp/nwa-$accion.log" >&2; }
  cat "$SALIDA" 2>/dev/null; echo; rm -f "$SALIDA"
done

echo
echo "Pruebas de laboratorio terminadas."
