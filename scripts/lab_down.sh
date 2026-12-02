#!/usr/bin/env bash
# Retira el TAP y el NAT del laboratorio.
# Detené primero los nodos/proyecto en GNS3 (el Cloud usa tap-lab1).
set -uo pipefail

TAP="${TAP:-tap-lab1}"

if systemctl is-active --quiet firewalld; then
  sudo firewall-cmd --zone=trusted --remove-interface="$TAP" >/dev/null 2>&1 || true
fi

sudo nft delete table ip lab_nat 2>/dev/null || true
sudo ip link del "$TAP" 2>/dev/null || true

echo "OK: $TAP eliminado y tabla nft 'lab_nat' retirada."
