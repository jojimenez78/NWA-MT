#!/usr/bin/env bash
# Prepara el host como gateway de la red de gestión 10.60.30.0/24.
# Crea/levanta tap-lab1, le asigna 10.60.30.1/24, activa forwarding
# y agrega NAT (tabla nft aislada "lab_nat") hacia la interfaz WAN.
set -euo pipefail

TAP="${TAP:-tap-lab1}"
HOST_IP="${HOST_IP:-10.60.30.1/24}"
LAB_NET="${LAB_NET:-10.60.30.0/24}"
WAN_IF="${WAN_IF:-$(ip route show default | awk '/^default/ {print $5; exit}')}"

if [[ -z "${WAN_IF}" ]]; then
  echo "ERROR: no se pudo detectar la interfaz WAN (sin ruta por defecto)." >&2
  echo "Definila manualmente: WAN_IF=wlp1s0 sudo -E ./scripts/lab_up.sh" >&2
  exit 1
fi

echo "TAP=$TAP  IP=$HOST_IP  WAN=$WAN_IF"

if ! ip link show "$TAP" >/dev/null 2>&1; then
  sudo ip tuntap add dev "$TAP" mode tap user "${SUDO_USER:-$USER}"
fi

sudo ip addr flush dev "$TAP" || true
sudo ip addr add "$HOST_IP" dev "$TAP"
sudo ip link set "$TAP" up

sudo sysctl -qw net.ipv4.ip_forward=1

# NAT en su propia tabla para poder retirarlo sin tocar el resto del firewall.
sudo nft delete table ip lab_nat 2>/dev/null || true
sudo nft add table ip lab_nat
sudo nft "add chain ip lab_nat postrouting { type nat hook postrouting priority 100; }"
sudo nft add rule ip lab_nat postrouting ip saddr "$LAB_NET" oifname "$WAN_IF" masquerade

if systemctl is-active --quiet firewalld; then
  sudo firewall-cmd --zone=trusted --add-interface="$TAP" >/dev/null 2>&1 || true
fi

echo
echo "Listo. Interfaz del laboratorio:"
ip -br addr show "$TAP"
echo "NAT:"
sudo nft list table ip lab_nat
