# Proyecto 1 ITIEL — Topología GNS3

Escenario del **Capítulo 5** del documento `P1 Final Grupo10-Jose Alonso JImenez Garcia.pdf` ("NWA-MT: agente de IA para administrar routers MikroTik con Python y Ansible").

Empresa pequeña con sede principal y sucursal:

- **3 routers MikroTik CHR 7.22.1** en GNS3: `mt-ansible` (central), `mt-sucursal` (sucursal) y `mt-sw1` (switch L2 con VLAN filtering).
- **1 switch de gestión** `SW-MGMT` y **1 Cloud** puenteado a un TAP del host (`tap-lab1`).
- **5 hosts Alpine Linux** en contenedores Docker: `PC1`, `PC2`, `PC-INV`, `SRV` y `PC-SUC`.

El host Linux donde corren los scripts es también **host-control** y **gateway** de la red de gestión: `10.60.30.1/24` sobre `tap-lab1`.

---

## 1. Requisitos

- GNS3 2.2.x (probado con **2.2.61**).
- Imagen `chr-7.22.1.img` en `~/GNS3/images/QEMU/`.
- Imagen Docker `alpine:latest` (`docker pull alpine:latest`).
- `dynamips` y `ubridge` instalados (los usa GNS3 para el switch Ethernet y los enlaces).
- `nftables` y `sudo` para el TAP y el NAT del host.

---

## 2. Estructura

```
Proyecto-1-ITIEL/
├── Proyecto-1-ITIEL.gns3       # topología (nodos y enlaces)
├── project-files/              # discos de los CHR y del switch (no se versiona)
├── README.md
├── CONTEXTO_AGENTE.txt         # estado del proyecto para traspaso entre agentes
├── opencode.json               # servidor MCP del catálogo
├── .opencode/agents/nwa.md     # agente restringido (R1)
├── .agents/mcp.json            # configuración equivalente para Freebuff
├── playbooks/
│   ├── 01_preparar_lan.yml     # IP de gateway + NAT (consulta y verifica)
│   ├── 02_acceso_internet.yml  # bloquear/permitir una IP de la LAN
│   └── 03_auditar_firewall.yml # lectura de filter y NAT
├── scripts/
│   ├── estado_router.py        # lectura por Netmiko
│   ├── ruta_default.py         # ruta por defecto idempotente
│   ├── catalogo_mcp.py         # servidor MCP con las 5 herramientas
│   ├── nwa_confirm.py          # aprobación humana fuera del modelo (R5)
│   ├── nwa_log.py              # registro JSONL de la sesión (trazabilidad)
│   ├── ver_log.py              # visor legible de logs/nwa-sesion.jsonl
│   ├── nwa_mcp.sh              # arranca el MCP con el Python del proyecto
│   ├── inventario.yaml         # inventario Ansible (§5.6)
│   ├── lab_up.sh               # crea tap-lab1, IP .1/24, forwarding y NAT
│   ├── lab_down.sh             # elimina el TAP y el NAT del laboratorio
│   ├── preflight_video.sh      # comprueba todo antes de grabar el video
│   ├── exportar_sesion.sh      # exporta una sesión de OpenCode a logs/
│   ├── verificar_catalogo.sh   # pruebas offline
│   └── probar_con_lab.sh       # pruebas contra GNS3
├── logs/                       # evidencia local (JSONL y sesión; no se versiona)
└── docs/
    ├── configuracion_routeros.md
    ├── implementacion.md       # cómo se cumplen R1, R4, R5 y R6
    ├── informe_implementacion.md # informe breve para entregar con el video
    ├── cambios_informe.md      # texto exacto para corregir el PDF
    ├── guia_estudio.md         # guía paso a paso para aprender el proyecto
    ├── guion_defensa.md        # libreto operativo para la defensa
    ├── guion_video.md          # libreto detallado del video de defensa
    └── guion_video_directo.md  # guion corto para leer y grabar
```

---

## 3. Puesta en marcha

1. **Preparar el host** (una vez por sesión, antes de arrancar el Cloud):

   ```bash
   cd Proyecto-1-ITIEL
   sudo ./scripts/lab_up.sh
   ```

   Esto crea `tap-lab1`, le asigna `10.60.30.1/24`, activa `ip_forward` y agrega un NAT aislado en la tabla nft `lab_nat` hacia la interfaz WAN detectada.

2. **Abrir el proyecto** en GNS3:
   - Opción A: copiar la carpeta a `~/GNS3/projects/` y abrirla desde la lista:
     ```bash
     cp -a Proyecto-1-ITIEL ~/GNS3/projects/
     ```
   - Opción B: `File > Open Project` y seleccionar `Proyecto-1-ITIEL.gns3`.

3. **Arrancar todos los nodos** (botón *Start all*). El primer arranque de los CHR puede tardar; los siguientes son rápidos porque la configuración queda guardada en los discos `project-files/qemu/<uuid>/hda_disk.qcow2`.

4. **Credenciales de los CHR**: usuario `admin`; la contraseña se guarda en `~/.nwa/password` (600) y no se documenta.

   ```bash
   read -rsp 'Contraseña del laboratorio: ' LAB_PASS_MT_LAB; echo; export LAB_PASS_MT_LAB
   ```

5. **Probar desde el host** (con `tap-lab1` arriba):

   ```bash
   ip -br addr show tap-lab1          # debe mostrar 10.60.30.1/24
   ping -c 3 10.60.30.182             # mt-ansible
   ping -c 3 10.60.30.183             # mt-sucursal
   ping -c 3 10.60.30.184             # mt-sw1

   ssh admin@10.60.30.182             # la contraseña está en ~/.nwa/password
   ssh admin@10.60.30.182 "/system identity print"
   ```

   SSH ya viene habilitado en RouterOS (puerto 22/tcp) y los CHR no tienen reglas de firewall que lo bloqueen. Si `ssh` pide algoritmos antiguos, usar:

   ```bash
   ssh -o HostKeyAlgorithms=+ssh-rsa -o PubkeyAcceptedAlgorithms=+ssh-rsa admin@10.60.30.182
   ```

6. Al terminar: *Stop all* y luego `sudo ./scripts/lab_down.sh`.

---

## 4. Direccionamiento

| Nodo | Rol | Interfaces |
|---|---|---|
| `mt-ansible` | Router central L3 | ether1 `10.60.30.182/24` (WAN/gestión); ether2 `192.168.100.1/24` + VLAN 20 `192.168.20.1/24` y VLAN 30 `192.168.30.1/24`; ether3 `10.0.12.1/30` |
| `mt-sucursal` | Router sucursal L3 | ether1 `10.60.30.183/24`; ether2 `192.168.200.1/24`; ether3 `10.0.12.2/30` |
| `mt-sw1` | Switch L2 (bridge + VLAN filtering) | ether1 `10.60.30.184/24` (gestión); ether2 troncal; ether3–6 acceso |
| `PC1` | Alpine (VLAN 1) | `192.168.100.11/24`, gw `.1` |
| `PC2` | Alpine (VLAN 1) | `192.168.100.12/24`, gw `.1` |
| `PC-INV` | Alpine (VLAN 20) | `192.168.20.10/24`, gw `.1` |
| `SRV` | Alpine (VLAN 30) | `192.168.30.10/24`, gw `.1` |
| `PC-SUC` | Alpine (sucursal) | `192.168.200.10/24`, gw `.1` |
| host-control | Linux / gateway | `10.60.30.1/24` en `tap-lab1` |

### VLANs

El documento (capítulo 5, tabla de subredes y VLANs) define el ID y el uso, pero **no asigna nombres formales**. Para dejarlo legible en RouterOS, cada VLAN lleva un comentario con el uso que indica el documento:

| VLAN | Nombre / uso (según el documento) | Subred | Dónde se marca |
|---|---|---|---|
| 1 | `VLAN 1 - Usuarios (nativa)` | `192.168.100.0/24` | `mt-sw1` (`/interface bridge vlan`) |
| 20 | `VLAN 20 - Invitados` | `192.168.20.0/24` | `mt-sw1` y `mt-ansible` |
| 30 | `VLAN 30 - Servidores` | `192.168.30.0/24` | `mt-sw1` y `mt-ansible` |

En `mt-ansible` los nombres de las interfaces son `vlan20` y `vlan30`; el comentario se agrega sobre esas interfaces:

```routeros
/interface vlan set [find vlan-id=20] comment="VLAN 20 - Invitados"
/interface vlan set [find vlan-id=30] comment="VLAN 30 - Servidores"
```

En `mt-sw1` se comenta la tabla del bridge:

```routeros
/interface bridge vlan set [find vlan-ids=1 dynamic=no] comment="VLAN 1 - Usuarios (nativa)"
/interface bridge vlan set [find vlan-ids=20] comment="VLAN 20 - Invitados"
/interface bridge vlan set [find vlan-ids=30] comment="VLAN 30 - Servidores"
```

### Enlaces

| Extremo A | Extremo B |
|---|---|
| `mt-ansible` ether1 | `SW-MGMT` Ethernet0 |
| `mt-sucursal` ether1 | `SW-MGMT` Ethernet1 |
| `mt-sw1` ether1 | `SW-MGMT` Ethernet2 |
| Cloud `tap-lab1` | `SW-MGMT` Ethernet7 |
| `mt-sw1` ether2 | `mt-ansible` ether2 (troncal VLAN 1/20/30) |
| `mt-ansible` ether3 | `mt-sucursal` ether3 |
| `mt-sw1` ether3 / ether4 | `PC1` / `PC2` (VLAN 1) |
| `mt-sw1` ether5 | `PC-INV` (VLAN 20) |
| `mt-sw1` ether6 | `SRV` (VLAN 30) |
| `mt-sucursal` ether2 | `PC-SUC` |

---

## 5. Configuración ya aplicada

Los CHR se entregan **configurados** (persistido en sus discos):

- `mt-ansible`: IPs, VLANs 20/30, ruta por defecto a `10.60.30.1`, ruta a `192.168.200.0/24` vía `10.0.12.2` y NAT masquerade por `ether1`.
- `mt-sw1`: `bridge1` con `vlan-filtering=yes`; troncal `ether2` (VLAN 1 sin etiqueta; 20 y 30 etiquetadas); accesos `ether3/4` VLAN 1, `ether5` VLAN 20, `ether6` VLAN 30.
- `mt-sucursal`: IPs y ruta por defecto vía `10.0.12.1`.

Los Alpine se configuran solos en cada arranque mediante el `start_command` del nodo Docker (IP y ruta por defecto). No dependen de DHCP.

El detalle de comandos está en [`docs/configuracion_routeros.md`](docs/configuracion_routeros.md).

---

## 6. Verificación realizada

Con la topología arrancada se comprobó (sin el TAP, es decir, solo conectividad interna):

| Prueba | Resultado |
|---|---|
| `mt-ansible` → `10.60.30.183`, `.184` | OK |
| `mt-ansible` → `10.0.12.2` | OK |
| `mt-ansible` → PC1, PC2, PC-INV, SRV, PC-SUC | OK |
| PC1 → PC2 (misma VLAN) | OK |
| PC1 → PC-INV / SRV (inter-VLAN) | OK |
| PC1 ↔ PC-SUC (sucursal) | OK |
| PC1 → 8.8.8.8 (con `lab_up.sh`) | OK, 0 % de pérdida |
| PC2 → 8.8.8.8 con `bloquear_internet` | 100 % de pérdida (regla drop) |
| PC2 → 8.8.8.8 con `permitir` | OK, 0 % de pérdida |
| `preparar_lan` repetido | `changed=true` y luego `changed=false` |

El ping a `8.8.8.8` desde las LAN pasa por `mt-ansible` → `10.60.30.1` (host) → NAT. Por eso se necesita `lab_up.sh` y una salida real a Internet en el host.

---

## 7. Notas

- El Cloud usa el TAP llamado `tap-lab1`; si preferís otro nombre, cambialo en el nodo Cloud y en los scripts.
- El host-control alcanza los CHR por `10.60.30.182/183/184` solo con `tap-lab1` arriba y con IP.
- Los discos de los CHR son **linked clones** de `chr-7.22.1.img`: si movés el proyecto a otra máquina, esa imagen debe existir en `~/GNS3/images/QEMU/`.
- Si necesitás reiniciar la configuración de un CHR, en `docs/configuracion_routeros.md` están los comandos aplicados.
- El NAT del laboratorio vive en su propia tabla nft (`ip lab_nat`), así que `lab_down.sh` no toca otras reglas del sistema.

---

## 8. Catálogo del agente (NWA-MT)

El agente **no ejecuta comandos libres**: solo puede llamar cinco herramientas
expuestas por un servidor MCP local. La restricción la aplica OpenCode a nivel de
permisos (agente `nwa`: `shell` y `edit` denegados).

| Herramienta | Tipo | Parámetros |
|---|---|---|
| `estado_router` | lectura | `equipo` |
| `auditar_firewall` | lectura | `equipo` |
| `ruta_default` | cambio | `equipo`, `gateway`, `token` |
| `bloquear_internet` | cambio | `equipo`, `ip`, `accion`, `token` |
| `preparar_lan` | cambio | `equipo`, `token` |

Las herramientas de cambio funcionan en **dos fases**:

1. La primera llamada devuelve una vista previa y un token, sin ejecutar nada.
2. El operador aprueba en su terminal:

   ```bash
   python scripts/nwa_confirm.py <token>
   ```

3. El agente repite la llamada con el token. El servidor MCP valida que la
   aprobación exista, sea de esa herramienta y no haya vencido (180 s), y la
   consume.

### Puesta en marcha

```bash
read -rsp 'Contraseña del laboratorio: ' LAB_PASS_MT_LAB; echo; export LAB_PASS_MT_LAB
./scripts/verificar_catalogo.sh        # no requiere laboratorio
opencode run --agent nwa "mirá el estado de mt-ansible"
```

Si el MCP lo arranca un servicio que no hereda el entorno del shell, creá una
vez el respaldo local (fuera del repositorio, permisos 600):

```bash
install -m 600 /dev/stdin ~/.nwa/password   # pegá la contraseña y presioná Ctrl-D
```

Para cambios reales, con el laboratorio arriba:

```bash
opencode run --agent nwa "prepará la LAN de mt-ansible"
# copiar el token que devuelve y aprobarlo en otra terminal
python scripts/nwa_confirm.py <token>
# ejecutar con el token en la misma conversación
opencode run -c --agent nwa "ya aprobé <token>; ejecutá y verificá"
```

> Para la demo usá la TUI o `opencode run` normal. `opencode run --standalone`
> tiene una carrera de arranque y el agente no ve las herramientas MCP.

El detalle técnico y las limitaciones están en
[`docs/implementacion.md`](docs/implementacion.md). Si querés aprender el
proyecto desde cero, con explicaciones y ejercicios, seguí
[`docs/guia_estudio.md`](docs/guia_estudio.md). Para preparar la defensa, usá
[`docs/guion_defensa.md`](docs/guion_defensa.md); para grabar el video de
defensa, [`docs/guion_video_directo.md`](docs/guion_video_directo.md) (versión
corta) o [`docs/guion_video.md`](docs/guion_video.md) (detalle). Las correcciones de texto para el
informe están en [`docs/cambios_informe.md`](docs/cambios_informe.md).

### Antes de grabar el video

```bash
opencode service restart              # una vez, para cargar el MCP nuevo
./scripts/preflight_video.sh          # debe terminar en LISTO PARA GRABAR
python3 scripts/ver_log.py --ultimos 40
./scripts/exportar_sesion.sh          # exporta la sesión más reciente a logs/
```

Los eventos de la sesión (vista previa, aprobación, ejecución, lectura y error)
quedan en `logs/nwa-sesion.jsonl`. La carpeta `logs/` no se versiona: se comparte
manualmente como evidencia.
