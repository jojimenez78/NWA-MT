# Configuración RouterOS aplicada

Usuario de los tres equipos: `admin`. La contraseña se guarda en `~/.nwa/password` (permisos 600) y no se documenta.
La configuración está guardada en los discos de los CHR; estos comandos son la referencia para reconstruirla o revisarla.

## mt-ansible (central)

```routeros
# El documento solo define ID y uso; el nombre visible se deja como comentario.
/interface vlan add name=vlan20 vlan-id=20 interface=ether2 comment="VLAN 20 - Invitados"
/interface vlan add name=vlan30 vlan-id=30 interface=ether2 comment="VLAN 30 - Servidores"

/ip address add address=10.60.30.182/24 interface=ether1
/ip address add address=192.168.100.1/24 interface=ether2
/ip address add address=192.168.20.1/24 interface=vlan20
/ip address add address=192.168.30.1/24 interface=vlan30
/ip address add address=10.0.12.1/30 interface=ether3

/ip route add dst-address=0.0.0.0/0 gateway=10.60.30.1
/ip route add dst-address=192.168.200.0/24 gateway=10.0.12.2

/ip firewall nat add chain=srcnat out-interface=ether1 action=masquerade
/ip dns set servers=8.8.8.8 allow-remote-requests=yes
/system identity set name=mt-ansible
```

> La ruta `192.168.200.0/24 vía 10.0.12.2` es necesaria para que la sede alcance la LAN de la sucursal (el documento no la lista explícitamente en la tabla de direccionamiento).

## mt-sw1 (switch L2)

```routeros
/interface bridge add name=bridge1 vlan-filtering=yes

/interface bridge port add bridge=bridge1 interface=ether2 pvid=1
/interface bridge port add bridge=bridge1 interface=ether3 pvid=1
/interface bridge port add bridge=bridge1 interface=ether4 pvid=1
/interface bridge port add bridge=bridge1 interface=ether5 pvid=20
/interface bridge port add bridge=bridge1 interface=ether6 pvid=30

/interface bridge vlan add bridge=bridge1 vlan-ids=1 untagged=ether2,ether3,ether4 comment="VLAN 1 - Usuarios (nativa)"
/interface bridge vlan add bridge=bridge1 vlan-ids=20 tagged=ether2 untagged=ether5 comment="VLAN 20 - Invitados"
/interface bridge vlan add bridge=bridge1 vlan-ids=30 tagged=ether2 untagged=ether6 comment="VLAN 30 - Servidores"

/ip address add address=10.60.30.184/24 interface=ether1
/ip route add dst-address=0.0.0.0/0 gateway=10.60.30.1
/system identity set name=mt-sw1
```

## mt-sucursal

```routeros
/ip address add address=10.60.30.183/24 interface=ether1
/ip address add address=192.168.200.1/24 interface=ether2
/ip address add address=10.0.12.2/30 interface=ether3

/ip route add dst-address=0.0.0.0/0 gateway=10.0.12.1
/ip dns set servers=8.8.8.8 allow-remote-requests=yes
/system identity set name=mt-sucursal
```

## Hosts Alpine (Docker)

Cada nodo Alpine trae su red configurada en el `start_command` del nodo, por ejemplo:

```sh
/bin/sh -c 'ip link set eth0 up; ip addr add 192.168.100.11/24 dev eth0; ip route add default via 192.168.100.1; echo nameserver 8.8.8.8 > /etc/resolv.conf; exec /bin/sh'
```

> El `exec /bin/sh` final es importante: la consola principal de GNS3 queda conectada a ese proceso, así que debe ser un shell interactivo (con `sleep` el Enter no hace nada).

| Nodo | IP | Gateway |
|---|---|---|
| PC1 | 192.168.100.11/24 | 192.168.100.1 |
| PC2 | 192.168.100.12/24 | 192.168.100.1 |
| PC-INV | 192.168.20.10/24 | 192.168.20.1 |
| SRV | 192.168.30.10/24 | 192.168.30.1 |
| PC-SUC | 192.168.200.10/24 | 192.168.200.1 |

## Verificación rápida

Desde el host con `tap-lab1` arriba:

```bash
ping -c 2 10.60.30.182
ping -c 2 10.60.30.183
ping -c 2 10.60.30.184
ssh admin@10.60.30.182
```

Desde la consola de `mt-ansible`:

```routeros
/ping 10.60.30.183 count=2
/ping 10.60.30.184 count=2
/ping 10.0.12.2 count=2
/ping 192.168.100.11 count=2
/ping 192.168.20.10 count=2
/ping 192.168.30.10 count=2
/ping 192.168.200.10 count=2
/ping 8.8.8.8 count=2
```

Los primeros siete deben responder; el último requiere el NAT del host (`scripts/lab_up.sh`) y salida real a Internet.

## Casos del documento

- **Caso 1 (bloquear PC2)**: `PC2` es `192.168.100.12`; la regla de bloqueo se agrega en `mt-ansible` (`/ip firewall filter add chain=forward src-address=192.168.100.12 action=drop`). PC1 (`.11`) debe seguir navegando.
- **Caso 2 (sucursal sin Internet)**: borrar la ruta por defecto de `mt-sucursal` (`/ip route remove [find dst-address=0.0.0.0/0]`) reproduce la falla; `PC-SUC` deja de salir y se recupera al volver a agregarla.
- **Caso 3 (preparar LAN)**: la LAN de `mt-ansible` ya está preparada; se puede borrar la IP/NAT para probar el flujo de `preparar_lan`.
