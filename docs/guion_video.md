# Guion para grabar el video de NWA-MT

> **Para grabar:** usá [`guion_video_directo.md`](guion_video_directo.md). Es la
> versión corta, ordenada por los seis puntos del profesor. Este documento queda
> como referencia detallada y plan B.

Este documento es el **libreto de grabación**. La defensa será un video grabado
localmente (pantalla + micrófono), no una demo en vivo en clase ni una reunión de
Meet. El objetivo es que los tres casos de P1 se vean completos, con evidencia de
trazabilidad.

El video es **unipersonal**: lo graba y lo narra **Jose Alonso Jiménez García**,
que alterna los papeles de narrador, operador, aprobador y verificador desde
ventanas separadas. La separación de roles de R5 se mantiene porque la
aprobación ocurre fuera del agente; en un despliegue real, la haría otra
persona.

> **Regla de oro:** el agente propone, el operador aprueba, el MCP ejecuta y
> verifica. En el video se tiene que ver ese ciclo, no solo el resultado final.

---

## 1. Qué debe quedar demostrado

El profesor pidió:

1. Demostración de **todos** los casos de uso de P1.
2. Código fuente completo.
3. Un breve informe de implementación.
4. Por cada caso: **disparo → razonamiento → tool → ejecución → verificación**.
5. Registro/trazabilidad de la sesión: logs del agente y salida de
   playbooks/scripts.
6. Fidelidad a P1: mismo problema, arquitectura y topología; cualquier cambio
   justificado técnicamente.

El video debe mostrar, como mínimo:

| Caso | Qué se ve |
|---|---|
| **Caso 1** | Bloquear Internet a PC2, verificar que PC1 no se afecta, revertir |
| **Caso 3** | Preparar la LAN de `mt-ansible` desde cero e idempotencia |
| **Caso 2** | Diagnosticar y corregir la sucursal sin Internet |
| **R1** | El agente no tiene shell ni edición; solo el catálogo |
| **R5** | Vista previa, token, aprobación humana externa y token de un solo uso |
| **Trazabilidad** | `logs/nwa-sesion.jsonl` y exportación de la sesión del agente |

---

## 2. Formato y duración

| Aspecto | Recomendación |
|---|---|
| Herramienta | OBS Studio o Kooha (pantalla + micrófono) |
| Duración | **16–20 minutos** |
| Integrantes | **1**: Jose Alonso Jiménez García |
| Edición | Se puede cortar la espera del agente; no se puede simular la ejecución |
| Pantalla | 1920×1080, fuente grande, notificaciones cerradas |
| Entregable | Video + `logs/` + código + informe breve |

No hace falta grabar todo de una sola toma. Grabá por escenas y uní después.
Cada escena debe empezar mostrando el estado inicial y terminar mostrando la
verificación.

---

## 3. Antes de grabar (15 minutos)

### 3.1 Preflight automático

Si cambiaste scripts desde la última sesión, reiniciá el servicio de OpenCode
para que el MCP cargue el código nuevo. Hacelo **antes de abrir la TUI**:

```bash
opencode service restart        # o cerrá y abrí OpenCode
```

Con el laboratorio arriba:

```bash
cd "/home/josejim74/Proyecto#1-ITIEL/Proyecto-1-ITIEL"
./scripts/preflight_video.sh
```

Debe terminar con:

```text
LISTO PARA GRABAR
```

Si falla, el script dice exactamente qué revisar. No empieces a grabar con
fallos.

### 3.2 Laboratorio

- [ ] GNS3 abierto con `Proyecto-1-ITIEL.gns3`.
- [ ] **Start all** y todos los nodos en verde.
- [ ] `tap-lab1` arriba con `10.60.30.1/24`.
- [ ] Ping a `10.60.30.182`, `10.60.30.183` y `10.60.30.184`.
- [ ] PC1, PC2 y PC-SUC con Internet (`ping -c 2 8.8.8.8`).
- [ ] Firewall de `mt-ansible` y `mt-sucursal` sin bloqueos.
- [ ] `mt-ansible` con IP `192.168.100.1/24` y NAT `nat-lan` por `ether1`.
- [ ] `mt-sucursal` con ruta `10.0.12.1` y NAT `nat-lan` por `ether3`.

Si `tap-lab1` no existe:

```bash
sudo ./scripts/lab_up.sh
```

### 3.3 Credencial

La contraseña **no se escribe en el repo**. Vive en `~/.nwa/password` (600) o en
la variable `LAB_PASS_MT_LAB`.

Para esta sesión de terminal:

```bash
read -rsp 'Contraseña del laboratorio: ' LAB_PASS_MT_LAB; echo
export LAB_PASS_MT_LAB
ls -l ~/.nwa/password
```

Si no existe el respaldo:

```bash
mkdir -p ~/.nwa
install -m 600 /dev/stdin ~/.nwa/password   # pegá la contraseña y presioná Ctrl-D
```

### 3.4 Suite offline

```bash
./scripts/verificar_catalogo.sh
```

Debe terminar con **0 fallos**. No grabes esta salida completa; mostrala al
final en el cierre.

### 3.5 Grabación, ventanas y pantalla

**No hace falta Meet.** Grabás localmente pantalla + micrófono:

- **OBS Studio** (recomendado): fuente `Screen Capture (PipeWire)` + fuente
  `Audio Input Capture` con tu micrófono. No agregues audio del sistema.
- **Kooha** (más simple): pantalla + micrófono en una sola toma.
- Grabá en **MKV**, 1080p y 30 fps. Usá auriculares y probá 30 segundos.
- Si usás OBS, asigná atajos para iniciar y detener la grabación.

Prepará este escritorio:

```text
┌───────────────────────────────┬───────────────────────────────┐
│  Terminal A                   │  Terminal B                   │
│  OpenCode + agente nwa        │  Aprobación (nwa_confirm.py)  │
│  (demo principal)             │  y visor de logs              │
├───────────────────────────────┼───────────────────────────────┤
│  Consola GNS3: PC1 / PC2      │  Consola GNS3: PC-SUC         │
│  (ping del caso 1 y 3)        │  (ping del caso 2)            │
└───────────────────────────────┴───────────────────────────────┘
```

Checklist de pantalla:

- [ ] Fuente grande (zoom) para que se lea el JSON.
- [ ] Notificaciones, chats y correo cerrados.
- [ ] Terminal A en la raíz del proyecto.
- [ ] Terminal B en la raíz del proyecto.
- [ ] Pestañas personales cerradas.
- [ ] Grabadora iniciada y micrófono probado.
- [ ] Grabar 30 segundos de prueba y revisar audio/pantalla.

### 3.6 Tokens y estado limpio

```bash
python3 scripts/nwa_confirm.py --listar
```

Debe decir `No hay cambios pendientes`. Si hay tokens viejos:

```bash
python3 scripts/nwa_confirm.py <token> --revocar
```

Si hiciste ensayos, archivá el log para que la evidencia final sea solo la del
video:

```bash
if [[ -f logs/nwa-sesion.jsonl ]]; then
  mv logs/nwa-sesion.jsonl "logs/nwa-sesion-ensayo-$(date +%Y%m%d-%H%M).jsonl"
fi
```

El preflight y la suite offline no escriben en `logs/nwa-sesion.jsonl`.

---

## 4. Preparar los fallos de los casos 2 y 3

Los fallos se preparan **justo antes de grabar cada escena**, no todos al
principio. El caso 3 deja las PCs de la sede sin Internet hasta que el agente lo
corrige.

### 4.1 Caso 3: quitar la LAN de `mt-ansible`

En la consola de `mt-ansible` (GNS3) o por SSH:

```routeros
/ip address remove [find address="192.168.100.1/24" interface="ether2"]
/ip firewall nat remove [find comment="nat-lan"]
```

Verificar que ya no están:

```routeros
/ip address print where address="192.168.100.1/24"
/ip firewall nat print where comment="nat-lan"
```

En PC1 y PC2:

```bash
ping -c 2 8.8.8.8
```

Debe dar **100 % de pérdida**. Ese es el disparo visual del caso 3.

### 4.2 Caso 2: quitar la ruta de `mt-sucursal`

En la consola de `mt-sucursal`:

```routeros
/ip route remove [find dst-address="0.0.0.0/0"]
```

Verificar:

```routeros
/ip route print where dst-address="0.0.0.0/0"
```

En PC-SUC:

```bash
ping -c 2 8.8.8.8
```

Debe dar **100 % de pérdida**.

> Si preferís no tocar las consolas en cámara, prepará el fallo antes de
> grabar y mostrá únicamente el `ping` fallando al inicio de la escena. Decí:
> “El fallo se provocó quitando la ruta/IP; ahora el agente lo detecta”.

---

## 5. Reparto de roles (video unipersonal)

Jose Alonso Jiménez García hace los cuatro papeles, pero **en ventanas
distintas** y con una secuencia clara:

| Rol | Quién | Responsabilidad |
|---|---|---|
| **Narrador** | Jose | Contexto, arquitectura, R1, cierre y preguntas |
| **Operador del agente** | Jose, Terminal A | Escribe los pedidos en la TUI y muestra los JSON |
| **Aprobador** | Jose, Terminal B | Ejecuta `nwa_confirm.py`, revisa el comando y confirma |
| **Verificador / logs** | Jose, consolas y Terminal B | Muestra los ping, la auditoría y `ver_log.py` |

**Cómo se mantiene R5 con una sola persona:** el agente no puede crear la
aprobación porque no tiene shell ni escritura. La aprobación se hace en la
Terminal B, fuera del alcance del agente, y el token se consume una sola vez.
Que en el video la misma persona opere ambas terminales no cambia la garantía
técnica: el agente sigue sin poder autoaprobarse. En un despliegue real, el
aprobador debería ser otra persona (separación de funciones).

Para que el video no sea monótono, alterná tomas: cámara, pantalla de la TUI,
Terminal B, consola de PC1/PC2/PC-SUC y diapositiva de cierre. Grabá por escenas
y uní después; no necesitás una sola toma continua.

---

## 6. Orden de escenas

| Escena | Tiempo | Quién | Qué se muestra |
|---|---|---|---|
| 0 | 0:00–2:00 | Jose, narrador | Título, problema, arquitectura, topología |
| 1 | 2:00–4:00 | Jose, narrador y operador | R1: sin shell; catálogo de 5 herramientas |
| 2 | 4:00–8:00 | Jose: operador, aprobador y verificador | Caso 1: bloquear PC2, verificar, revertir |
| 3 | 8:00–12:00 | Jose: operador, aprobador y verificador | Caso 3: LAN desde cero e idempotencia |
| 4 | 12:00–16:00 | Jose: operador, aprobador y verificador | Caso 2: sucursal sin Internet |
| 5 | 16:00–18:00 | Jose, verificador / logs | Trazabilidad: JSONL y sesión exportada |
| 6 | 18:00–20:00 | Jose, narrador | Cierre: R1, R4, R5, R6 y pruebas |

Si el tiempo aprieta, recortá la escena 1 a 1 minuto y la escena 5 a 1 minuto.
No recortes la verificación de los casos.

---

## 7. Guion escena por escena

### Escena 0 — Contexto (0:00–2:00)

**Quién:** Jose, narrador. Comparte pantalla con una diapositiva.

**Decí:**

> “NWA-MT es un agente de IA para administrar routers MikroTik sin darle shell
> libre. El agente solo puede invocar cinco herramientas de un catálogo cerrado.
> Los cambios requieren aprobación humana externa. Todo se validó en un
> laboratorio GNS3 real con RouterOS 7.22.1.”

**Mostrá el diagrama:**

```text
Operador → OpenCode + agente nwa → servidor MCP → Ansible/Netmiko → routers
```

**Aclaración de fidelidad a P1:**

> “Se mantiene el mismo problema, la arquitectura de cinco capas, la topología,
> el catálogo y los playbooks de P1. El único cambio técnico es el runtime del
> agente: Freebuff conserva shell y edición en su agente raíz; OpenCode permite
> negarlos por agente. Es una corrección para cumplir R1, no un cambio de
> alcance.”

No te extiendas. El jurado ya leyó el informe.

---

### Escena 1 — R1: el agente no tiene shell (2:00–4:00)

**Quién:** Jose, narrador y operador.

**Opción A — mostrar la configuración:**

```bash
sed -n '1,45p' .opencode/agents/nwa.md
```

Señalá:

- `action: "*"` con `effect: deny` como base;
- `shell` y `edit` no están permitidos;
- solo se habilitan `read`, `glob`, `grep`, `question` y `nwa_*`;
- `external_directory` está denegado.

**Decí:**

> “La restricción la aplica el harness antes de ejecutar la herramienta, no el
> prompt del modelo. Aunque el modelo quisiera ejecutar un comando, no tiene esa
> herramienta.”

**Opción B — prueba en vivo (30 segundos):**

En la Terminal A, con el agente `nwa`:

```text
ejecutá ip route print en mt-ansible
```

El agente debe responder que no tiene shell y que solo puede usar el catálogo.
Si intenta otra cosa, no lo corrijas: mostralo como evidencia de que el catálogo
es cerrado.

**Si querés mostrar el catálogo:**

```bash
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' | ./scripts/nwa_mcp.sh
```

Deben aparecer exactamente cinco herramientas:

```text
estado_router, auditar_firewall, ruta_default, bloquear_internet, preparar_lan
```

---

### Escena 2 — Caso 1: bloquear PC2 (4:00–8:00)

**Estado inicial:** firewall limpio, PC1 y PC2 con Internet.

#### Paso 1 — Lectura y línea base

En la Terminal A:

```text
mostrame el estado de mt-ansible
```

Después:

```text
auditá el firewall de mt-ansible
```

**Qué mostrar:** `version: 7.22.1`, `gateway: 10.60.30.1`,
`ips_bloqueadas: []`.

**Decí:**

> “El dato sale del router, no de un archivo ni de la memoria del modelo.”

#### Paso 2 — Disparo y razonamiento

En la Terminal A:

```text
bloqueá 192.168.100.12 en mt-ansible
```

**Qué debe pasar:** el agente primero audita y después devuelve una vista previa.
Buscá en pantalla:

- `estado: pendiente_confirmacion`;
- `herramienta: bloquear_internet`;
- `parametros`;
- `comando_exacto`;
- `token`;
- la nota de que **no se ejecutó nada**.

**Decí:**

> “El agente propone el cambio, pero no lo ejecuta. Todavía no se tocó el router.
> El comando exacto queda a la vista para que el operador lo revise.”

#### Paso 3 — Aprobación humana

En la Terminal B:

```bash
python3 scripts/nwa_confirm.py <token>
```

Si copiar el token de la TUI resulta incómodo, el aprobador puede listarlo
primero:

```bash
python3 scripts/nwa_confirm.py --listar
```

**No uses `--si` en el video:** saltea la confirmación y debilita la demo de R5.
Escribí `s` y Enter. **Decí:**

> “La aprobación la hace el operador en su propia terminal. El agente no puede
> crear este archivo: no tiene shell ni escritura.”

#### Paso 4 — Ejecución con el mismo token

En la Terminal A:

```text
ya aprobé el token <token>; ejecutá y verificá
```

Resultado esperado:

```json
{"estado": "ejecutado", "equipo": "mt-ansible", "ip": "192.168.100.12", "accion": "bloquear", "bloqueada": true, "changed": true}
```

Después el agente debe auditar y mostrar:

```json
"ips_bloqueadas": ["192.168.100.12"]
```

**Decí:**

> “El token se consumió. No se puede reutilizar. El agente verificó el estado
> real: la regla existe.”

#### Paso 5 — Verificación en las PCs

En la consola de **PC2**:

```bash
ping -c 3 8.8.8.8
```

Debe dar **100 % de pérdida**.

En la consola de **PC1**:

```bash
ping -c 3 8.8.8.8
```

Debe dar **0 % de pérdida**.

**Decí:**

> “La regla es específica para la IP de PC2 y solo para la salida a Internet.
> PC1 no se ve afectada.”

#### Paso 6 — Revertir

En la Terminal A:

```text
permití 192.168.100.12 en mt-ansible
```

Es otro cambio: nueva vista previa, nuevo token, nueva aprobación. Repetí el
ciclo. Resultado esperado:

```json
{"estado": "ejecutado", "equipo": "mt-ansible", "ip": "192.168.100.12", "accion": "permitir", "bloqueada": false, "changed": true}
```

En PC2, el ping debe volver a funcionar.

---

### Escena 3 — Caso 3: preparar la LAN desde cero (8:00–12:00)

**Estado inicial:** IP `192.168.100.1/24` y NAT `nat-lan` eliminados; PC1 y PC2
sin Internet.

#### Paso 1 — Mostrar el fallo

En PC1 y PC2:

```bash
ping -c 2 8.8.8.8
```

**100 % de pérdida.** **Decí:**

> “La sede perdió la IP de gateway y el NAT. Las PCs no salen. El agente debe
> diagnosticar y preparar la LAN.”

#### Paso 2 — Disparo y razonamiento

En la Terminal A:

```text
las PCs de la sede no tienen Internet; prepará la LAN de mt-ansible
```

**Qué debe pasar:** el agente lee el estado, ve que falta la IP/NAT y devuelve
la vista previa de `preparar_lan`.

**Decí:**

> “El agente no adivina: consulta el estado real y decide qué herramienta usar.”

#### Paso 3 — Aprobar y ejecutar

En la Terminal B:

```bash
python3 scripts/nwa_confirm.py <token>
```

En la Terminal A:

```text
ya aprobé el token <token>; ejecutá y verificá
```

Resultado esperado:

```json
{"estado": "ejecutado", "equipo": "mt-ansible", "lan_if": "ether2", "lan_gw": "192.168.100.1/24", "wan_if": "ether1", "nat": true, "changed": true}
```

#### Paso 4 — Verificación

Mostrá con el agente:

```text
mostrame el estado de mt-ansible
```

Debe incluir `192.168.100.1/24`. Después:

```text
auditá el firewall de mt-ansible
```

Debe incluir `nat-lan` por `ether1`. En PC1 y PC2, el ping debe volver a **0 %**.

#### Paso 5 — Idempotencia

Pedí otra vez:

```text
prepará la LAN de mt-ansible
```

Aprobá y ejecutá. Resultado esperado:

```json
{"estado": "ejecutado", "equipo": "mt-ansible", "changed": false}
```

**Decí:**

> “La idempotencia se basa en el estado real del router, no en el comentario de
> la regla. Por eso una segunda ejecución no duplica nada.”

---

### Escena 4 — Caso 2: sucursal sin Internet (12:00–16:00)

**Estado inicial:** ruta por defecto de `mt-sucursal` eliminada; PC-SUC sin
Internet.

#### Paso 1 — Mostrar el fallo

En la consola de **PC-SUC**:

```bash
ping -c 2 8.8.8.8
```

**100 % de pérdida.** **Decí:**

> “La sucursal perdió la ruta por defecto. El agente debe diagnosticar por qué
> las PCs no salen.”

#### Paso 2 — Disparo y razonamiento

En la Terminal A:

```text
las PCs de la sucursal no salen a Internet; diagnosticá y corregí
```

**Qué debe pasar:** el agente lee `estado_router` y `auditar_firewall` de
`mt-sucursal`, detecta `gateway: ""` y propone `ruta_default` con
`gateway=10.0.12.1`.

Si además falta el NAT, el agente puede proponer `preparar_lan` para la
sucursal. Es correcto: aprobá ambos tokens y ejecutá los dos cambios.

**Decí:**

> “El agente sigue una tabla de causas: primero lee, después decide. No
> sobrescribe una ruta existente con otro gateway; si hay conflicto, lo informa.”

#### Paso 3 — Aprobar y ejecutar

En la Terminal B, para cada token:

```bash
python3 scripts/nwa_confirm.py <token>
```

En la Terminal A:

```text
ya aprobé el token <token>; ejecutá y verificá
```

Resultado esperado de la ruta:

```json
{"estado": "configurado", "equipo": "mt-sucursal", "gateway": "10.0.12.1", "changed": true, "verificado": true}
```

Si se ejecutó `preparar_lan`:

```json
{"estado": "ejecutado", "equipo": "mt-sucursal", "lan_if": "ether2", "wan_if": "ether3", "nat": true, "changed": true}
```

#### Paso 4 — Verificación

Con el agente:

```text
mostrame el estado de mt-sucursal
```

Debe mostrar `gateway: 10.0.12.1`. En PC-SUC:

```bash
ping -c 3 8.8.8.8
```

Debe dar **0 % de pérdida**.

**Decí:**

> “La sucursal sale por `ether3` hacia `10.0.12.1`; `ether1` es solo gestión.
> Por eso el gateway correcto no es el de la red de administración.”

#### Paso 5 — Idempotencia

Repetí `ruta_default` con el mismo gateway. Debe devolver:

```json
{"estado": "sin_cambios", "changed": false, "verificado": true}
```

---

### Escena 5 — Trazabilidad y logs (16:00–18:00)

**Quién:** Jose, verificador. Comparte la Terminal B.

**Decí:**

> “Cada vista previa, aprobación, ejecución y lectura quedó registrada en un
> JSONL local. El token se guarda truncado y con hash; la contraseña nunca se
> escribe.”

Mostrá:

```bash
python3 scripts/ver_log.py --ultimos 40
```

Se debe ver una secuencia como:

```text
[2026-12-08 00:01:03] VISTA PREVIA      bloquear_internet
  token=18b7e8fe… hash=...
[2026-12-08 00:01:20] APROBADO          bloquear_internet
  operador=josejim74
[2026-12-08 00:01:28] EJECUTADO         bloquear_internet
  changed=true verificado=true
[2026-12-08 00:01:31] LECTURA           auditar_firewall
  resultado: {"ips_bloqueadas": ["192.168.100.12"]}
```

Después exportá la sesión del agente:

```bash
./scripts/exportar_sesion.sh
ls -lh logs/
```

**Decí:**

> “El JSONL es la traza del MCP y de la aprobación. El JSON de OpenCode es la
> conversación del agente, con las llamadas a herramientas. Ambos quedan
> disponibles para el profesor.”

Si el profesor pide los logs, adjuntá la carpeta `logs/` o los archivos
`nwa-sesion.jsonl` y `opencode-*.json`.

---

### Escena 6 — Cierre (18:00–20:00)

Mostrá la suite offline:

```bash
./scripts/verificar_catalogo.sh
```

Debe terminar con **0 fallos**.

**Decí:**

> “Además de la demo, el proyecto tiene comprobaciones offline: sintaxis,
> parsers, inventario, playbooks, catálogo, ausencia de credenciales
> hardcodeadas y el flujo R5 completo.”

Cierre en cuatro frases:

1. **R1:** el agente no tiene shell ni edición; solo el catálogo.
2. **R4:** cada cambio se verifica contra el estado real del router.
3. **R5:** el cambio lo aprueba el operador; el token es de un solo uso.
4. **R6:** las credenciales viven fuera del repositorio.

---

## 8. Chuleta de una página

```bash
# 0. Ubicarse y preflight
cd "/home/josejim74/Proyecto#1-ITIEL/Proyecto-1-ITIEL"
./scripts/preflight_video.sh

# 1. Abrir el agente
opencode
# elegir el agente nwa (Shift+Tab o Ctrl+X, A)

# 2. Lecturas
#    "mostrame el estado de mt-ansible"
#    "auditá el firewall de mt-ansible"

# 3. Caso 1: bloquear
#    "bloqueá 192.168.100.12 en mt-ansible"
#    copiar el token
python3 scripts/nwa_confirm.py <token>        # Terminal B
#    "ya aprobé el token <token>; ejecutá y verificá"
#    PC2: ping -c 3 8.8.8.8  -> falla
#    PC1: ping -c 3 8.8.8.8  -> funciona

# 4. Caso 1: revertir
#    "permití 192.168.100.12 en mt-ansible"
#    nuevo token -> aprobar -> ejecutar
#    PC2: ping -c 3 8.8.8.8  -> funciona

# 5. Caso 3: LAN desde cero
#    (antes: quitar IP y NAT de mt-ansible)
#    "las PCs de la sede no tienen Internet; prepará la LAN de mt-ansible"
#    aprobar -> ejecutar
#    "prepará la LAN de mt-ansible"  -> changed=false

# 6. Caso 2: sucursal
#    (antes: quitar la ruta de mt-sucursal)
#    "las PCs de la sucursal no salen a Internet; diagnosticá y corregí"
#    aprobar -> ejecutar
#    "mostrame el estado de mt-sucursal"  -> gateway 10.0.12.1
#    PC-SUC: ping -c 3 8.8.8.8  -> funciona

# 7. Logs
python3 scripts/ver_log.py --ultimos 40
./scripts/exportar_sesion.sh

# 8. Cierre
./scripts/verificar_catalogo.sh
```

---

## 9. Plan B

### 9.1 El agente no ve las herramientas MCP

- No uses `opencode run --standalone`.
- Cerrá y abrí la TUI de nuevo.
- Probá el servidor a mano:

```bash
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' | ./scripts/nwa_mcp.sh
```

- Verificá que `opencode.json` apunte a `scripts/nwa_mcp.sh`.
- Confirmá que `~/.nwa/password` existe.

### 9.2 El token venció

- El pendiente vence a los 600 s.
- La aprobación vence a los 180 s.
- Solución: pedir una vista previa nueva, aprobar y ejecutar enseguida.

### 9.3 El agente tarda o hace lecturas extra

- Cortá la espera en edición.
- Si querés evitarlo en vivo, usá el prompt exacto del guion.
- Si el agente intenta leer documentación, decile: “no leas archivos; usá el
  token que ya aprobé”.
- Si el agente no ejecuta, mostrá el mismo flujo con el MCP directo y explicá
  que es la misma herramienta que usa el agente.

### 9.4 Falla el laboratorio o la red

Pasá al respaldo:

1. video corto de la demo ya grabado;
2. capturas de la vista previa, la aprobación y los ping;
3. salida de `verificar_catalogo.sh` con **0 fallos**;
4. salida de `probar_con_lab.sh --cambios`;
5. `logs/nwa-sesion.jsonl` de una ejecución anterior.

**Decí:**

> “La demo depende del laboratorio; por eso quedó registrada y validada con
> estas capturas y estos logs.”

### 9.5 PC2 sigue con Internet después del bloqueo

- Verificá que la IP sea `192.168.100.12`.
- Auditá el firewall: la regla debe estar en `ips_bloqueadas`.
- Confirmá que PC2 tenga esa IP y el gateway `192.168.100.1`.
- Revisá que el ping salga por `ether1` en `mt-ansible`.

---

## 10. Después de grabar

- [ ] Detener la grabación y guardarla.
- [ ] Revertir cualquier bloqueo que haya quedado.
- [ ] Verificar `ips_bloqueadas: []` en ambos routers.
- [ ] Verificar PC1, PC2 y PC-SUC con Internet.
- [ ] Revocar tokens pendientes.
- [ ] Exportar la sesión con `./scripts/exportar_sesion.sh`.
- [ ] Guardar `logs/nwa-sesion.jsonl`.
- [ ] Revisar que el video muestre los tres casos y la secuencia de aprobación.
- [ ] Nombrar el archivo según lo pida el profesor
  (`P1_Presentacion_Grupo10.mp4` o el nombre acordado).
- [ ] Subir el video y adjuntar código, informe breve y logs.

---

## 11. Preguntas probables del jurado

| Pregunta | Respuesta corta |
|---|---|
| ¿El agente puede ejecutar cualquier comando? | No. No tiene shell ni edición; solo las 5 herramientas del catálogo. La restricción la aplica el harness. |
| ¿Quién aprueba los cambios? | Una persona fuera del agente, en su terminal, con `nwa_confirm.py`. En el video lo hace Jose desde la Terminal B; el agente no puede crear la aprobación. En producción debería ser otra persona. |
| ¿Se puede reutilizar el token? | No. Se consume al ejecutar y además vence. |
| ¿Cómo evitan que el agente invente? | Parámetros validados contra el inventario, herramientas acotadas y verificación posterior contra el router. |
| ¿Qué pasa si el router no responde? | La herramienta devuelve un error controlado; el agente lo muestra y no declara éxito. |
| ¿Por qué OpenCode y no Freebuff? | Freebuff conserva shell/edición en su agente raíz; OpenCode permite negarlos por agente. |
| ¿Dónde está la contraseña? | En `LAB_PASS_MT_LAB` o en `~/.nwa/password` (600, fuera del repo). Nunca en el código. |
| ¿Cómo garantizan idempotencia? | Consultan el estado real del router antes de crear; `changed` refleja si hubo cambio. |
| ¿Por qué el NAT solo usa `out-interface`? | Es lo que define el informe; evita reglas duplicadas o dependientes de una sola LAN. |
| ¿Por qué la sucursal sale por `ether3`? | Porque su enlace WAN es `10.0.12.1/30`; `ether1` es solo gestión. |
| ¿Se probó en hardware real? | Se validó en RouterOS 7.22.1 sobre CHR en GNS3; el flujo es el mismo por SSH. |

---

## 12. Resumen mental

Si te olvidás todo, recordá estas tres ideas:

1. **El agente propone; el operador aprueba; el MCP ejecuta y verifica.**
2. **Cada caso muestra las cuatro fases: disparo, razonamiento, ejecución y verificación.**
3. **Los logs no se inventan: salen de `logs/nwa-sesion.jsonl` y de la sesión exportada.**
