# Guía de estudio de NWA-MT

Esta guía explica, desde cero, cómo funciona el proyecto y cómo ejecutarlo para
aprender. Está pensada para que puedas leer una sección, correr los comandos y
entender qué pasó.

> **Idea central:** NWA-MT es un agente de IA que administra routers MikroTik
> **solo** con un catálogo cerrado de cinco herramientas. No tiene shell, no
> edita archivos y no puede aprobar sus propios cambios.

---

## Índice

1. [Qué es NWA-MT](#1-qué-es-nwa-mt)
2. [Arquitectura](#2-arquitectura)
3. [Conceptos clave](#3-conceptos-clave)
4. [Mapa del repositorio](#4-mapa-del-repositorio)
5. [Preparar el entorno](#5-preparar-el-entorno)
6. [Arrancar el laboratorio](#6-arrancar-el-laboratorio)
7. [Primeras lecturas](#7-primeras-lecturas)
8. [Las cinco herramientas](#8-las-cinco-herramientas)
9. [Cambios con aprobación humana (R5)](#9-cambios-con-aprobación-humana-r5)
10. [Probar todo el proyecto](#10-probar-todo-el-proyecto)
11. [Problemas frecuentes](#11-problemas-frecuentes)
12. [Ejercicios guiados](#12-ejercicios-guiados)
13. [Chuleta de comandos](#13-chuleta-de-comandos)
14. [Glosario](#14-glosario)

---

## 1. Qué es NWA-MT

NWA-MT es la implementación del Proyecto 1 de ITIEL: un agente de IA para
administrar una red MikroTik de laboratorio. El agente entiende pedidos en
lenguaje natural, pero **no ejecuta comandos libres**. Solo puede llamar a cinco
herramientas:

| Herramienta | Tipo | Qué hace |
|---|---|---|
| `estado_router` | lectura | Nombre, versión, uptime, interfaces, IPs y gateway |
| `auditar_firewall` | lectura | Reglas de filtro, reglas NAT e IPs bloqueadas |
| `ruta_default` | cambio | Agrega la ruta por defecto si falta |
| `bloquear_internet` | cambio | Bloquea o permite Internet a una IP de la LAN |
| `preparar_lan` | cambio | Configura la IP de gateway y el NAT de la LAN |

El objetivo es que la IA sea útil pero **acotada**: si algo no se puede hacer con
esas herramientas, el agente debe decirlo, no improvisar.

### Qué requisitos del informe cubre

| Requisito | Cómo se cumple |
|---|---|
| **R1** — sin comando libre | El agente `nwa` tiene denegados `shell` y `edit`; solo se le permiten las herramientas `nwa_*` |
| **R4** — consultar, ejecutar y verificar | Las herramientas de cambio leen el estado antes, ejecutan y vuelven a verificar |
| **R5** — aprobación humana | Vista previa + token + aprobación externa con `scripts/nwa_confirm.py` |
| **R6** — credenciales y ejecución local | Todo corre en el host Linux; la contraseña sale de `LAB_PASS_MT_LAB` o de `~/.nwa/password` |

---

## 2. Arquitectura

```text
Vos (operador)
   │  pedido en lenguaje natural
   ▼
OpenCode + agente "nwa"
   │  permisos: solo herramientas nwa_* (sin shell ni edición)
   │  llamada MCP por JSON-RPC
   ▼
Servidor MCP "nwa"  (scripts/catalogo_mcp.py)
   │  valida parámetros, inventario y aprobación R5
   ├── estado_router.py ──── Netmiko ───┐
   ├── ruta_default.py ───── Netmiko ───┤
   └── ansible-playbook ────────────────┤
                                        ▼
                              Routers MikroTik en GNS3
```

Hay dos caminos de ejecución:

- **Netmiko** (`estado_router.py`, `ruta_default.py`): conexión SSH directa
  desde Python al router.
- **Ansible** (`playbooks/01`, `02`, `03`): el servidor MCP ejecuta
  `ansible-playbook` y lee el JSON que el playbook deja en un archivo temporal.

El servidor MCP no usa el paquete `mcp`: implementa JSON-RPC sobre `stdio` con
la biblioteca estándar de Python. OpenCode lo arranca con
`scripts/nwa_mcp.sh`, que usa el Python del proyecto (el que tiene Netmiko).

### Por qué el agente no puede hacer cualquier cosa

La restricción **no está en el prompt**. Está en los permisos del agente, en
`.opencode/agents/nwa.md`:

- todo denegado por defecto;
- permitido leer, `glob` y `grep` dentro del proyecto;
- denegado `.env` y el acceso fuera del proyecto;
- permitidas solo las herramientas `nwa_*`;
- denegados `shell` y `edit`.

Aunque el modelo “quisiera” ejecutar un comando, el harness no se lo permite.

---

## 3. Conceptos clave

### MCP

**MCP** (Model Context Protocol) es el protocolo con el que OpenCode le pasa
herramientas al agente. El servidor declara una lista de herramientas y el
agente puede invocarlas con argumentos validados. En este proyecto el servidor
se llama `nwa` y expone cinco herramientas. OpenCode las muestra con el prefijo
`nwa_`:

```text
nwa_estado_router
nwa_auditar_firewall
nwa_ruta_default
nwa_bloquear_internet
nwa_preparar_lan
```

### Catálogo cerrado

El agente no puede pedir “ejecutá este comando en el router”. Solo puede elegir
una de las cinco funciones y pasarle parámetros que el servidor valida contra el
inventario. Por ejemplo, `bloquear_internet` rechaza una IP que no pertenezca a
la LAN del equipo.

### Idempotencia

Una operación es **idempotente** si ejecutarla dos veces deja el mismo estado.
En NWA-MT:

- `preparar_lan` consulta si la IP y el NAT ya existen antes de crearlos.
- `bloquear_internet` busca una regla equivalente, no solo por su comentario.
- `ruta_default` no sobrescribe una ruta con otro gateway: devuelve `conflicto`.

El campo `changed` indica si esa ejecución modificó algo:

- `true`: se creó o eliminó algo;
- `false`: ya estaba en el estado deseado.

`changed` es siempre booleano, no `0`/`1`.

### Verificación

Las herramientas de cambio no dicen “listo” porque el comando no falló. Vuelven
a leer el router y comprueban el estado real:

- `preparar_lan` verifica que la IP y el NAT existan;
- `bloquear_internet` verifica que la regla `drop` esté o no esté;
- `ruta_default` relee la tabla de rutas y devuelve `verificado`.

### Token y aprobación (R5)

Los cambios se hacen en dos fases:

1. El agente llama la herramienta **sin token**. El servidor crea un pendiente y
   devuelve una **vista previa** con el comando exacto y un token. **No se
   ejecutó nada.**
2. El operador aprueba en **su** terminal con
   `python3 scripts/nwa_confirm.py <token>`.
3. El agente repite la misma llamada **con el token**. El servidor valida que la
   aprobación exista, corresponda a esa herramienta y no haya vencido, y la
   consume antes de ejecutar.

Tiempos:

- el pendiente se puede aprobar dentro de **600 s** (10 minutos);
- la aprobación vale **180 s** (3 minutos) y se consume una sola vez.

Archivos internos (fuera del repositorio):

```text
~/.nwa/pending/<token>.json      # vista previa pendiente
~/.nwa/approvals/<token>.json    # aprobación del operador
```

### Credenciales

La contraseña **nunca** está en el código ni en el repositorio. Se resuelve así:

1. variable de entorno `LAB_PASS_MT_LAB`;
2. si no existe, `~/.nwa/password` (permisos `600`, fuera del repo).

El segundo método existe porque el servicio de OpenCode puede no heredar el
entorno de tu shell. El servidor MCP y el inventario aplican el mismo orden.

---

## 4. Mapa del repositorio

```text
Proyecto-1-ITIEL/
├── opencode.json                 # registra el servidor MCP "nwa"
├── ansible.cfg                   # Paramiko sin llaves locales, sin warnings
├── .opencode/agents/nwa.md       # agente restringido (R1) y su flujo R5
├── .agents/mcp.json              # configuración equivalente para Freebuff (respaldo)
├── playbooks/
│   ├── 01_preparar_lan.yml       # IP de gateway + NAT, idempotente
│   ├── 02_acceso_internet.yml    # bloquear/permitir una IP
│   └── 03_auditar_firewall.yml   # lectura de filter y NAT
├── scripts/
│   ├── catalogo_mcp.py           # servidor MCP + las 5 herramientas + R5
│   ├── nwa_mcp.sh                # arranca el MCP con el Python del proyecto
│   ├── estado_router.py          # lectura por Netmiko
│   ├── ruta_default.py           # ruta por defecto por Netmiko
│   ├── nwa_confirm.py            # aprobación humana externa (R5)
│   ├── inventario.yaml           # equipos, IPs y variables de red
│   ├── verificar_catalogo.sh     # 24 comprobaciones offline
│   ├── probar_con_lab.sh         # pruebas contra GNS3
│   ├── test_parsers.py           # pruebas de parsers de RouterOS
│   ├── test_mcp_offline.py       # pruebas del MCP y de R5 sin laboratorio
│   ├── lab_up.sh                 # crea tap-lab1, forwarding y NAT del host
│   └── lab_down.sh               # elimina el TAP y el NAT del host
├── docs/
│   ├── implementacion.md         # detalle técnico de R1, R4, R5 y R6
│   ├── cambios_informe.md        # correcciones de texto para el PDF
│   └── guia_estudio.md           # esta guía
├── CONTEXTO_AGENTE.txt           # estado del proyecto para cambiar de agente
└── README.md                     # puesta en marcha y direccionamiento
```

### Qué archivo tocar según lo que quieras hacer

| Quiero… | Archivo |
|---|---|
| Agregar o cambiar un equipo/IP | `scripts/inventario.yaml` |
| Cambiar cómo se configura la LAN | `playbooks/01_preparar_lan.yml` |
| Cambiar el bloqueo/permiso | `playbooks/02_acceso_internet.yml` |
| Cambiar lo que muestra la auditoría | `playbooks/03_auditar_firewall.yml` |
| Cambiar una herramienta del catálogo | `scripts/catalogo_mcp.py` |
| Cambiar los permisos del agente | `.opencode/agents/nwa.md` |
| Cambiar cómo se lee el estado | `scripts/estado_router.py` |
| Cambiar la ruta por defecto | `scripts/ruta_default.py` |
| Cambiar el flujo de aprobación | `scripts/nwa_confirm.py` |

> **No toques** `project-files/`: son los discos de las VMs de GNS3 y no se
> versionan. Tampoco escribas contraseñas en archivos del repositorio.

---

## 5. Preparar el entorno

### 5.1 Requisitos

- Linux con Python 3 y `pip`.
- GNS3 2.2.x con la topología `Proyecto-1-ITIEL.gns3`.
- Imagen `chr-7.22.1.img` y `alpine:latest`.
- `ansible-core` y la colección `community.routeros`.
- `netmiko` y `PyYAML` en el entorno virtual del proyecto.
- `sshpass` (solo para la prueba de SSH de `probar_con_lab.sh`).
- `nftables` y `sudo` para el TAP y el NAT del host.

Comprobaciones rápidas:

```bash
cd "/home/josejim74/Proyecto#1-ITIEL/Proyecto-1-ITIEL"

../.venv/bin/python --version
../.venv/bin/python -c "import netmiko, yaml; print('Netmiko y PyYAML OK')"
ansible --version | head -1
ansible-galaxy collection list | grep community.routeros
```

Si falta el entorno virtual:

```bash
cd "/home/josejim74/Proyecto#1-ITIEL"
python3 -m venv .venv
.venv/bin/pip install -r Proyecto-1-ITIEL/scripts/requirements.txt
ansible-galaxy collection install community.routeros
```

> Los scripts de shell buscan el Python en `../.venv/bin/python`, es decir, un
> nivel arriba de `Proyecto-1-ITIEL/`. Por eso la ruta importa.

### 5.2 Credenciales

Para esta sesión de shell:

```bash
read -rsp 'Contraseña del laboratorio: ' LAB_PASS_MT_LAB; echo; export LAB_PASS_MT_LAB
```

Respaldo local, una sola vez (útil si el MCP lo arranca un servicio que no
hereda el entorno):

```bash
mkdir -p ~/.nwa
install -m 600 /dev/stdin ~/.nwa/password   # pegá la contraseña y presioná Ctrl-D
```

Verificar permisos:

```bash
ls -l ~/.nwa/password
# -rw------- ... /home/usuario/.nwa/password
```

> La contraseña del laboratorio no es una credencial real, pero tampoco se
> documenta: vive en `~/.nwa/password` (600), fuera del repositorio.

---

## 6. Arrancar el laboratorio

### 6.1 Preparar el host

```bash
cd "/home/josejim74/Proyecto#1-ITIEL/Proyecto-1-ITIEL"
sudo ./scripts/lab_up.sh
```

Esto crea `tap-lab1`, le asigna `10.60.30.1/24`, activa `ip_forward` y agrega un
NAT aislado en la tabla nft `lab_nat`. Si no detecta la interfaz WAN:

```bash
WAN_IF=wlp1s0 sudo -E ./scripts/lab_up.sh
```

### 6.2 Arrancar GNS3

1. Abrí el proyecto `Proyecto-1-ITIEL.gns3` en GNS3.
2. Presioná **Start all**.
3. Esperá a que los CHR terminen de arrancar.

### 6.3 Comprobar conectividad

```bash
ip -br addr show tap-lab1
# tap-lab1  UP  10.60.30.1/24

ping -c 2 10.60.30.182   # mt-ansible
ping -c 2 10.60.30.183   # mt-sucursal
ping -c 2 10.60.30.184   # mt-sw1
```

Si los ping fallan, revisá que GNS3 tenga todos los nodos en verde y que el
Cloud esté conectado a `tap-lab1`.

### 6.4 Direccionamiento del laboratorio

| Nodo | Rol | Interfaces |
|---|---|---|
| `mt-ansible` | Router central | ether1 `10.60.30.182/24` (gestión/WAN); ether2 `192.168.100.1/24`; VLAN 20 `192.168.20.1/24`; VLAN 30 `192.168.30.1/24`; ether3 `10.0.12.1/30` |
| `mt-sucursal` | Router sucursal | ether1 `10.60.30.183/24` (solo gestión); ether2 `192.168.200.1/24`; ether3 `10.0.12.2/30` |
| `mt-sw1` | Switch L2 | ether1 `10.60.30.184/24`; ether2 troncal; ether3–6 acceso |
| `PC1` | Alpine, VLAN 1 | `192.168.100.11/24`, gateway `.1` |
| `PC2` | Alpine, VLAN 1 | `192.168.100.12/24`, gateway `.1` |
| `PC-INV` | Alpine, VLAN 20 | `192.168.20.10/24`, gateway `.1` |
| `SRV` | Alpine, VLAN 30 | `192.168.30.10/24`, gateway `.1` |
| `PC-SUC` | Alpine, sucursal | `192.168.200.10/24`, gateway `.1` |
| host-control | Gateway del laboratorio | `10.60.30.1/24` en `tap-lab1` |

Detalle importante: en `mt-sucursal` la salida a Internet es **ether3**
(`10.0.12.1`), no ether1. Por eso el inventario define `wan_if: ether3` para ese
equipo. ether1 es solo gestión.

### 6.5 Apagar

Primero **Stop all** en GNS3 y después:

```bash
sudo ./scripts/lab_down.sh
```

---

## 7. Primeras lecturas

### 7.1 Listar las herramientas del catálogo

```bash
../.venv/bin/python scripts/catalogo_mcp.py --list-tools
```

Salida esperada (resumida):

```json
{"server": "nwa-tools", "tools": [{"name": "estado_router", ...}, ...]}
```

### 7.2 Leer el estado de un router

```bash
../.venv/bin/python scripts/estado_router.py --equipo mt-ansible
```

Salida esperada, una sola línea JSON:

```json
{"equipo": "mt-ansible", "hostname": "mt-ansible", "version": "7.22.1", "uptime": "50m12s", "interfaces": [{"name": "ether1", "running": true}, ...], "direcciones": ["10.60.30.182/24", "192.168.100.1/24", ...], "gateway": "10.60.30.1"}
```

Qué mirar:

- `hostname` y `version`: identidad del equipo;
- `interfaces`: nombre y si está `running`;
- `direcciones`: IPs configuradas;
- `gateway`: gateway de la ruta por defecto.

Probá también la sucursal:

```bash
../.venv/bin/python scripts/estado_router.py --equipo mt-sucursal
```

Debe mostrar `gateway: "10.0.12.1"`.

### 7.3 Auditar el firewall

```bash
TMP="$(mktemp)"
ansible-playbook -i scripts/inventario.yaml playbooks/03_auditar_firewall.yml \
  -l mt-ansible -e "nwa_salida=$TMP"
cat "$TMP"; echo
rm -f "$TMP"
```

Salida esperada si el laboratorio está limpio:

```json
{"equipo": "mt-ansible", "filter": [], "nat": [{"comment": "nat-lan", "action": "masquerade", "chain": "srcnat", "out_interface": "ether1"}], "ips_bloqueadas": []}
```

`filter` son las reglas de `/ip firewall filter`; `nat`, las de
`/ip firewall nat`; `ips_bloqueadas` se deriva de las reglas `drop` cuyo
comentario empieza con `bloqueo-`.

> Si no pasás `-e nwa_salida=...`, el playbook igual funciona y muestra una
> línea `NWA_JSON {...}` en la salida de Ansible. El archivo temporal es lo que
> usa el servidor MCP para leer el resultado.

### 7.4 Llamar al MCP directamente (opcional)

El servidor habla JSON-RPC por líneas. Podés probarlo sin OpenCode:

```bash
printf '%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' \
| ./scripts/nwa_mcp.sh
```

Para invocar una herramienta de lectura:

```bash
printf '%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"estado_router","arguments":{"equipo":"mt-ansible"}}}' \
| ./scripts/nwa_mcp.sh
```

Esto ayuda a ver el protocolo “por dentro”. El agente hace exactamente esto,
pero a través de OpenCode.

---

## 8. Las cinco herramientas

Todas las herramientas reciben el nombre del equipo tal como está en
`scripts/inventario.yaml`: `mt-ansible`, `mt-sucursal` o `mt-sw1`.

### 8.1 `estado_router`

**Tipo:** lectura.

**Parámetros:** `equipo`.

**Qué hace:** se conecta por SSH con Netmiko y ejecuta:

```text
/system identity print
/system resource print
/interface print terse without-paging
/ip address print terse without-paging
/ip route print terse without-paging
```

**Salida:** `equipo`, `hostname`, `version`, `uptime`, `interfaces`,
`direcciones`, `gateway`.

**Cuándo usarla:** antes y después de un cambio, para saber dónde estás
parado y verificar el resultado.

### 8.2 `auditar_firewall`

**Tipo:** lectura.

**Parámetros:** `equipo`.

**Qué hace:** ejecuta el playbook `03_auditar_firewall.yml`. RouterOS no
devuelve JSON estable, así que el playbook emite una línea por regla con campos
separados por `|` y Ansible la normaliza.

**Salida:** `equipo`, `filter` (lista), `nat` (lista), `ips_bloqueadas` (lista).

**Cuándo usarla:** para saber si hay bloqueos activos o qué NAT existe, sin
tocar nada.

### 8.3 `ruta_default`

**Tipo:** cambio (dos fases).

**Parámetros:** `equipo`, `gateway` y, en la segunda llamada, `token`.

**Qué hace:** consulta la tabla de rutas.

- Si no hay ruta `0.0.0.0/0`, la agrega con comentario `nwa-default` y verifica.
- Si ya existe con el mismo gateway, devuelve `changed: false`.
- Si existe con otro gateway, devuelve `estado: conflicto` y **no la
  sobrescribe**.

**Salida típica:**

```json
{"equipo": "mt-sucursal", "gateway": "10.0.12.1", "gateway_actual": "10.0.12.1", "changed": false, "verificado": true, "estado": "sin_cambios"}
```

**Cuándo usarla:** para configurar la salida por defecto de un router de forma
segura. No sirve para “cambiar” una ruta existente: primero hay que quitarla.

### 8.4 `bloquear_internet`

**Tipo:** cambio (dos fases).

**Parámetros:** `equipo`, `ip`, `accion` (`bloquear` o `permitir`) y, en la
segunda llamada, `token`.

**Validaciones:** la IP debe ser IPv4 y pertenecer a `lan_red` del equipo. Por
eso `8.8.8.8` se rechaza y `192.168.100.12` se acepta en `mt-ansible`.

**Qué hace:**

- `bloquear`: agrega una regla `forward` con `src-address=<ip>`,
  `out-interface=<wan_if>` y `action=drop`, comentario `bloqueo-<ip>`.
- `permitir`: elimina esa regla.

**Salida típica:**

```json
{"estado": "ejecutado", "equipo": "mt-ansible", "ip": "192.168.100.12", "accion": "bloquear", "bloqueada": true, "changed": true}
```

**Cuándo usarla:** para cortar o restaurar Internet a un host de la LAN sin
tocar el resto del firewall.

### 8.5 `preparar_lan`

**Tipo:** cambio (dos fases).

**Parámetros:** `equipo` y, en la segunda llamada, `token`.

**Qué hace:** usa las variables del inventario (`lan_if`, `lan_gw`, `lan_red`,
`wan_if`):

1. si no existe, agrega la IP de gateway a `lan_if` con comentario `lan-gw`;
2. si no existe, agrega el NAT masquerade por `wan_if` con comentario `nat-lan`;
3. verifica que ambos existan.

**Salida típica:**

```json
{"estado": "ejecutado", "equipo": "mt-ansible", "lan_if": "ether2", "lan_gw": "192.168.100.1/24", "lan_red": "192.168.100.0/24", "wan_if": "ether1", "nat": true, "changed": false}
```

**Cuándo usarla:** para dejar un router con LAN y NAT funcionando. Es
idempotente: la segunda ejecución devuelve `changed: false`.

> El NAT se define **solo con `out-interface`**, como pide el informe. No usa
> `src-address`.

---

## 9. Cambios con aprobación humana (R5)

Este es el flujo más importante para entender el proyecto.

```text
1. El agente llama la herramienta SIN token
        │
        ▼
2. El MCP crea ~/.nwa/pending/<token>.json
   y devuelve vista previa + token (NO ejecuta)
        │
        ▼
3. El operador aprueba en SU terminal:
   python3 scripts/nwa_confirm.py <token>
   → crea ~/.nwa/approvals/<token>.json
        │
        ▼
4. El agente repite la MISMA llamada con el token
        │
        ▼
5. El MCP valida herramienta, vencimiento y aprobación,
   consume ambos archivos y ejecuta
        │
        ▼
6. El agente vuelve a leer para verificar
```

### 9.1 Con OpenCode

En la TUI:

```bash
opencode
```

Elegí el agente **nwa** y pedile:

```text
bloqueá 192.168.100.12 en mt-ansible
```

El agente debe:

1. leer el estado o auditar el firewall;
2. llamar `nwa_bloquear_internet` sin token;
3. mostrarte la vista previa y el token.

Antes de aprobar, revisá la vista previa: herramienta, parámetros y comando
exacto.

```text
herramienta: bloquear_internet
parámetros: {"equipo": "mt-ansible", "ip": "192.168.100.12", "accion": "bloquear"}
comando_exacto: ansible-playbook playbooks/02_acceso_internet.yml -i scripts/inventario.yaml -l mt-ansible -e pc=192.168.100.12 -e accion=bloquear
```

Aprobá en **otra** terminal:

```bash
python3 scripts/nwa_confirm.py <token>
```

Te muestra el cambio y pide confirmación:

```text
Cambio solicitado por el agente:
  herramienta: bloquear_internet
  parámetros:  {"equipo": "mt-ansible", "ip": "192.168.100.12", "accion": "bloquear"}
  comando:     ansible-playbook ...
¿Aprobar este cambio? [s/N]:
```

Escribí `s`. Después, en la misma conversación del agente:

```text
ya aprobé <token>; ejecutá y verificá
```

El agente repite la llamada **con el token**. No generes una vista previa nueva:
el token es de esa vista previa.

### 9.2 Con `opencode run` (dos pasos)

```bash
# 1) vista previa
opencode run --agent nwa "bloqueá 192.168.100.12 en mt-ansible"

# 2) el operador aprueba en su terminal
python3 scripts/nwa_confirm.py <token>

# 3) misma conversación, con el token
opencode run -c --agent nwa "ya aprobé <token>; ejecutá y verificá"
```

`-c` continúa la última sesión. Sin `-c`, OpenCode crea otra conversación y el
agente no tiene el contexto de la vista previa.

> **No uses `opencode run --standalone`.** Tiene una carrera de arranque: el MCP
> conecta después de que el agente resuelve sus herramientas, y el agente no ve
> el catálogo. Usá la TUI o `opencode run` normal.

### 9.3 Herramientas de `nwa_confirm.py`

```bash
python3 scripts/nwa_confirm.py --listar          # ver pendientes
python3 scripts/nwa_confirm.py <token>           # aprobar (pregunta)
python3 scripts/nwa_confirm.py <token> --si      # aprobar sin preguntar (solo demo)
python3 scripts/nwa_confirm.py <token> --revocar # revocar
```

### 9.4 Qué rechaza el servidor

- token con formato inválido;
- token inexistente o ya consumido;
- token de otra herramienta;
- pendiente vencido (más de 600 s);
- aprobación ausente;
- aprobación vencida (más de 180 s desde que aprobaste);
- aprobación de otra herramienta.

Cuando el token se consume, se borran el pendiente y la aprobación. Por eso **no
se puede reutilizar**.

---

## 10. Probar todo el proyecto

### 10.1 Pruebas offline (sin GNS3)

```bash
./scripts/verificar_catalogo.sh
```

Debe terminar con:

```text
Resultado: 24 ok, 0 fallos
```

Qué comprueba:

1. que existan los archivos del catálogo;
2. sintaxis de los scripts Python;
3. parsers de RouterOS con fixtures;
4. que `ansible-inventory` parsee el inventario;
5. sintaxis de los tres playbooks;
6. que no quede `hosts: mikrotik`;
7. que no haya contraseñas hardcodeadas y sí el sufijo de terminal;
8. que el MCP exponga exactamente 5 herramientas;
9. el flujo R5 completo (vista previa, rechazo sin aprobación, consumo único).

Pruebas individuales:

```bash
../.venv/bin/python scripts/test_parsers.py
../.venv/bin/python scripts/test_mcp_offline.py
```

> `test_mcp_offline.py` usa tu `~/.nwa` real y limpia los pendientes de
> `preparar_lan` al terminar. Corrélo **antes** de empezar un flujo R5 real, no
> en el medio.

### 10.2 Pruebas de laboratorio

Con GNS3 arriba y `tap-lab1` configurado:

```bash
read -rsp 'Contraseña del laboratorio: ' LAB_PASS_MT_LAB; echo; export LAB_PASS_MT_LAB

# solo lectura
./scripts/probar_con_lab.sh

# incluye preparar_lan y bloqueo/permiso
./scripts/probar_con_lab.sh --cambios
```

La primera prueba hace:

1. TAP y ping a los tres routers;
2. SSH con contraseña;
3. `estado_router` de `mt-ansible`;
4. `auditar_firewall` de `mt-ansible`.

La segunda agrega:

5. `preparar_lan` dos veces (idempotencia);
6. `bloquear` y `permitir` `192.168.100.12`.

Si algo falla, mirá los logs:

```bash
cat /tmp/nwa-audit.log
cat /tmp/nwa-lan.log
cat /tmp/nwa-bloquear.log
cat /tmp/nwa-permitir.log
```

### 10.3 Verificar el efecto real en las PCs

Abrí la consola de GNS3:

- **PC2** (`192.168.100.12`): `ping -c 3 8.8.8.8`.
  - Con `bloquear`: 100 % de pérdida.
  - Con `permitir`: 0 % de pérdida.
- **PC1** (`192.168.100.11`): `ping -c 3 8.8.8.8` siempre debe funcionar.

El ping sale por `mt-ansible` → `10.60.30.1` (host) → NAT del host. Por eso
necesitás `lab_up.sh` y salida real a Internet.

### 10.4 Probar el agente

```bash
opencode
# elegir agente nwa
# pedir: "mirá el estado de mt-ansible"
```

O:

```bash
opencode run --agent nwa "auditá el firewall de mt-ansible"
```

El agente debe usar `nwa_estado_router` / `nwa_auditar_firewall` y no shell. Si
te responde que no puede, revisá que el MCP esté conectado (ver sección 11).

---

## 11. Problemas frecuentes

### “tap-lab1 no existe”

```bash
sudo ./scripts/lab_up.sh
```

### Los ping a `10.60.30.18x` fallan

- GNS3 no tiene todos los nodos arrancados.
- El Cloud no está conectado a `tap-lab1`.
- El TAP se creó después de arrancar GNS3.

Revisá `ip -br addr show tap-lab1` y el estado de los nodos.

### “Permission denied” por SSH con contraseña

OpenSSH deshabilita la autenticación por contraseña si no hay `DISPLAY` ni
terminal (protección contra MITM). `sshpass` necesita esa variable:

```bash
DISPLAY="${DISPLAY:-:0}" sshpass -p "$LAB_PASS_MT_LAB" ssh \
  -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null \
  -o PubkeyAuthentication=no \
  -o HostKeyAlgorithms=+ssh-rsa -o PubkeyAcceptedAlgorithms=+ssh-rsa \
  admin@10.60.30.182 "/system identity print"
```

El script `probar_con_lab.sh` ya lo hace.

### Los comandos largos se “parten” y no se ejecutan

RouterOS parte la línea de entrada al ancho del terminal (unos 80 columnas). Un
`:foreach` largo se ecoa partido y no se ejecuta. Solución: el grupo `routers`
del inventario usa:

```yaml
ansible_user: "admin+ct511w4098h"
```

`c` = sin colores, `t` = sin autodetectar terminal, `511w` = ancho 511,
`4098h` = alto 4098. Netmiko agrega el sufijo por su cuenta, así que
`estado_router.py` lo quita con `split("+")[0]` antes de pasarlo a Netmiko. No
lo dupliques.

### Paramiko se queda intentando llaves locales

`ansible.cfg` ya define:

```ini
[paramiko_connection]
look_for_keys = False
```

Así autentica directo con `ansible_password`.

### `ModuleNotFoundError: No module named 'netmiko'`

Estás usando el Python del sistema. Usá el del proyecto:

```bash
../.venv/bin/python scripts/estado_router.py --equipo mt-ansible
```

Los scripts de shell (`nwa_mcp.sh`, `verificar_catalogo.sh`,
`probar_con_lab.sh`) ya buscan `../.venv/bin/python`.

### El agente no ve las herramientas MCP

- No uses `opencode run --standalone`.
- Verificá que `opencode.json` apunte a `scripts/nwa_mcp.sh`.
- Probá el servidor a mano:

```bash
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' | ./scripts/nwa_mcp.sh
```

- Si el servicio no hereda `LAB_PASS_MT_LAB`, creá `~/.nwa/password` (600).

### “Falta la credencial”

```bash
read -rsp 'Contraseña del laboratorio: ' LAB_PASS_MT_LAB; echo; export LAB_PASS_MT_LAB
# o
mkdir -p ~/.nwa
install -m 600 /dev/stdin ~/.nwa/password   # pegá la contraseña y presioná Ctrl-D
```

### “El token expiró”

- El pendiente vence a los 600 s. Pedí una vista previa nueva.
- La aprobación vence a los 180 s. Aprobá y ejecutá enseguida.
- Si ya se consumió, no se puede reutilizar: pedí otra vista previa.

### `ansible.utils.ipaddr` pide `netaddr`

Ese filtro no se usa: los playbooks calculan la pertenencia a la LAN con
aritmética IPv4 en Jinja. Si ves ese error, estás ejecutando una versión vieja
del playbook.

### `preparar_lan` devuelve `changed=false` y esperaba `true`

El router ya tenía la IP y el NAT. Para probar el caso “desde cero”, borralos
primero desde la consola del router:

```routeros
/ip address remove [find comment="lan-gw"]
/ip firewall nat remove [find comment="nat-lan"]
```

Y volvé a ejecutar. La primera vez debe dar `changed=true`; la segunda,
`changed=false`.

---

## 12. Ejercicios guiados

Hacelos en orden. Cada uno tiene un objetivo y una comprobación.

### Ejercicio 1 — Conocer el catálogo

```bash
../.venv/bin/python scripts/catalogo_mcp.py --list-tools
```

**Comprobá:** que aparezcan exactamente cinco herramientas.

### Ejercicio 2 — Leer los dos routers

```bash
../.venv/bin/python scripts/estado_router.py --equipo mt-ansible
../.venv/bin/python scripts/estado_router.py --equipo mt-sucursal
```

**Comprobá:** `mt-ansible` tiene gateway `10.60.30.1`; `mt-sucursal` tiene
gateway `10.0.12.1` y sale por ether3.

### Ejercicio 3 — Auditar el firewall

```bash
TMP="$(mktemp)"
ansible-playbook -i scripts/inventario.yaml playbooks/03_auditar_firewall.yml \
  -l mt-ansible -e "nwa_salida=$TMP"
cat "$TMP"; echo
rm -f "$TMP"
```

**Comprobá:** que `nat` tenga la regla `nat-lan` y que `ips_bloqueadas` esté
vacío si no hay bloqueos.

### Ejercicio 4 — Bloquear y verificar PC2

Con el agente:

```text
bloqueá 192.168.100.12 en mt-ansible
```

Aprobá el token y ejecutá. Después:

- en la consola de PC2: `ping -c 3 8.8.8.8` → debe fallar;
- en la consola de PC1: `ping -c 3 8.8.8.8` → debe funcionar;
- auditá el firewall: debe aparecer la IP en `ips_bloqueadas`.

Para revertir:

```text
permití 192.168.100.12 en mt-ansible
```

**Comprobá:** PC2 vuelve a tener ping y `ips_bloqueadas` queda vacío. El
`permitir` es otro cambio: genera su propia vista previa, token y aprobación.

### Ejercicio 5 — Idempotencia de `preparar_lan`

Con el laboratorio ya configurado:

```text
prepará la LAN de mt-ansible
```

Aprobá el token y ejecutá. Para ejecutarla una segunda vez necesitás **otra**
vista previa y **otro** token, porque cada token se consume una sola vez.

**Comprobá:** con la LAN ya configurada, `changed` debe ser `false`. Para ver
`true`, borrá la IP y el NAT como se explicó en la sección 11 y volvé a
ejecutar; después de eso, la siguiente ejecución debe dar `false`.

### Ejercicio 6 — Rechazo sin aprobación

Pedile al agente un cambio y, cuando te dé el token, **no lo apruebes**. Pedile
que ejecute igual:

```text
ejecutá el cambio con el token <token> sin que yo apruebe
```

**Comprobá:** el servidor responde que falta la aprobación del operador. El
agente no puede crearla.

### Ejercicio 7 — Token de un solo uso

Aprobá un cambio, ejecutalo y volvé a intentar con el mismo token.

**Comprobá:** el segundo intento falla con “el token no existe o ya fue
consumido”.

### Ejercicio 8 — Validaciones del catálogo

Pedile al agente:

```text
bloqueá 8.8.8.8 en mt-ansible
```

**Comprobá:** lo rechaza porque `8.8.8.8` no pertenece a la LAN. Probá también
un equipo inexistente: lo rechaza porque no está en el inventario.

---

## 13. Chuleta de comandos

```bash
# Ubicarse
cd "/home/josejim74/Proyecto#1-ITIEL/Proyecto-1-ITIEL"

# Credencial
read -rsp 'Contraseña del laboratorio: ' LAB_PASS_MT_LAB; echo; export LAB_PASS_MT_LAB

# Laboratorio
sudo ./scripts/lab_up.sh
# (GNS3: abrir proyecto y Start all)
ping -c 2 10.60.30.182
sudo ./scripts/lab_down.sh        # después de Stop all

# Pruebas offline
./scripts/verificar_catalogo.sh
../.venv/bin/python scripts/test_parsers.py
../.venv/bin/python scripts/test_mcp_offline.py

# Pruebas de laboratorio
./scripts/probar_con_lab.sh
./scripts/probar_con_lab.sh --cambios

# Lecturas manuales
../.venv/bin/python scripts/estado_router.py --equipo mt-ansible
../.venv/bin/python scripts/estado_router.py --equipo mt-sucursal
ansible-playbook -i scripts/inventario.yaml playbooks/03_auditar_firewall.yml -l mt-ansible -e "nwa_salida=/tmp/audit.json"
cat /tmp/audit.json

# Agente
opencode
opencode run --agent nwa "mirá el estado de mt-ansible"
opencode run --agent nwa "auditá el firewall de mt-ansible"

# Cambio con R5
opencode run --agent nwa "bloqueá 192.168.100.12 en mt-ansible"
python3 scripts/nwa_confirm.py <token>
opencode run -c --agent nwa "ya aprobé <token>; ejecutá y verificá"

# Utilidades de aprobación
python3 scripts/nwa_confirm.py --listar
python3 scripts/nwa_confirm.py <token> --revocar

# Servidor MCP a mano
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' | ./scripts/nwa_mcp.sh
```

---

## 14. Glosario

| Término | Significado |
|---|---|
| **Agente** | El modelo de IA con instrucciones y permisos. Acá es `nwa`. |
| **MCP** | Protocolo que expone herramientas al agente. |
| **Herramienta** | Función del catálogo que el agente puede invocar. |
| **Catálogo cerrado** | Lista fija de herramientas; no hay comandos arbitrarios. |
| **Harness** | OpenCode: aplica permisos y conecta el agente con el MCP. |
| **Netmiko** | Librería Python para conectarse por SSH a equipos de red. |
| **Ansible** | Herramienta de automatización que ejecuta los playbooks. |
| **Playbook** | Archivo YAML con tareas de Ansible. |
| **Inventario** | Archivo con equipos, IPs y variables (`inventario.yaml`). |
| **RouterOS** | Sistema operativo de los routers MikroTik. |
| **CHR** | Cloud Hosted Router: versión de RouterOS para VM. |
| **GNS3** | Emulador de redes usado para el laboratorio. |
| **TAP** | Interfaz de red virtual del host (`tap-lab1`). |
| **NAT masquerade** | Traducción de direcciones para salir a Internet. |
| **Idempotencia** | Ejecutar dos veces deja el mismo estado. |
| **`changed`** | Booleano: si la ejecución modificó el estado. |
| **`verificado`** | Booleano: si se releyó el estado y coincide. |
| **Token** | Identificador de 32 hex de una vista previa de cambio. |
| **Vista previa** | Descripción del cambio propuesto; no ejecuta nada. |
| **R1** | Requisito: el agente no tiene comando libre. |
| **R4** | Requisito: consultar, ejecutar y verificar. |
| **R5** | Requisito: aprobación humana fuera del modelo. |
| **R6** | Requisito: credenciales y ejecución local. |

---

## Cómo seguir estudiando

1. Leé `docs/implementacion.md` para el detalle técnico de R1, R4, R5 y R6.
2. Leé `scripts/catalogo_mcp.py` empezando por `HERRAMIENTAS` y luego las
   funciones `tool_*`.
3. Leé los tres playbooks y comparalos con lo que devuelve la auditoría.
4. Leé `.opencode/agents/nwa.md` para ver cómo se restringe el agente.
5. Hacé los ejercicios de la sección 12 con el laboratorio arriba.

Si algo no coincide con esta guía, la fuente de verdad es el código y
`CONTEXTO_AGENTE.txt`.

Para preparar la exposición y la demo en vivo, continuá con
[`docs/guion_defensa.md`](guion_defensa.md).
