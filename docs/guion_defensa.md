# Guion de defensa de NWA-MT

Este documento es el **libreto operativo** para la defensa. No explica la teoría
(para eso está `docs/guia_estudio.md`): dice qué preparar, en qué orden hacer
clic, qué comandos ejecutar, qué decir y qué hacer si algo falla.

> Si la defensa es un **video grabado** (pantalla + micrófono), usá
> [`docs/guion_video.md`](guion_video.md): tiene el reparto de roles, el orden
> de escenas, los prompts exactos y el preflight `scripts/preflight_video.sh`.

> **Regla de oro:** el agente no escribe comandos en el router. Invoca una de las
> cinco herramientas del catálogo; el servidor MCP ejecuta el playbook o el
> script. Vos, como operador, solo aprobás el cambio con el token.

---

## 1. Formato recomendado

| Versión | Duración | Cuándo usarla |
|---|---|---|
| **Completa** | 8–10 minutos | Defensa principal con demo en vivo |
| **Express** | 3–4 minutos | Si hay poco tiempo o varios grupos |
| **Solo respaldo** | 2 minutos | Si el laboratorio o la red fallan |

La demo completa tiene este arco:

```text
contexto → R1 (sin shell) → lectura real → cambio con aprobación → verificación → cierre
```

No empieces con una explicación larga. Los primeros 60 segundos son para ubicar
al jurado; después, demo.

---

## 2. Antes de la defensa (checklist)

Hacelo **15 minutos antes**. Si algo falla, todavía tenés tiempo.

### 2.1 Laboratorio

- [ ] GNS3 abierto con `Proyecto-1-ITIEL.gns3`.
- [ ] **Start all** y todos los nodos en verde.
- [ ] `tap-lab1` arriba con `10.60.30.1/24`.
- [ ] Ping a los tres routers.
- [ ] PC1 y PC2 con Internet (ping a `8.8.8.8`).
- [ ] Firewall limpio: sin bloqueos activos.

Comandos:

```bash
cd "/home/josejim74/Proyecto#1-ITIEL/Proyecto-1-ITIEL"

ip -br addr show tap-lab1
ping -c 2 10.60.30.182
ping -c 2 10.60.30.183
ping -c 2 10.60.30.184
```

Si `tap-lab1` no existe:

```bash
sudo ./scripts/lab_up.sh
```

### 2.2 Credencial

- [ ] `LAB_PASS_MT_LAB` exportada en las terminales que uses.
- [ ] Respaldo `~/.nwa/password` con permisos `600`.

```bash
read -rsp 'Contraseña del laboratorio: ' LAB_PASS_MT_LAB; echo; export LAB_PASS_MT_LAB
ls -l ~/.nwa/password
```

Si no existe el respaldo:

```bash
mkdir -p ~/.nwa
install -m 600 /dev/stdin ~/.nwa/password   # pegá la contraseña y presioná Ctrl-D
```

### 2.3 Pruebas rápidas

- [ ] Suite offline en verde.
- [ ] Suite de laboratorio en verde.
- [ ] Laboratorio limpio después de las pruebas.

```bash
./scripts/verificar_catalogo.sh          # 24 ok, 0 fallos
./scripts/probar_con_lab.sh              # solo lectura
./scripts/probar_con_lab.sh --cambios    # termina con "permitir"
```

Después de `--cambios`, comprobá que no quede nada bloqueado:

```bash
TMP="$(mktemp)"
ansible-playbook -i scripts/inventario.yaml playbooks/03_auditar_firewall.yml \
  -l mt-ansible -e "nwa_salida=$TMP" >/dev/null
cat "$TMP"; echo
rm -f "$TMP"
```

Debe verse `"ips_bloqueadas": []`.

### 2.4 Ventanas y pantalla

Prepará este escritorio:

```text
┌───────────────────────────────┬───────────────────────────────┐
│  Terminal A                   │  Terminal B                   │
│  OpenCode + agente nwa        │  Aprobación (nwa_confirm.py)  │
│  (la demo principal)          │                               │
├───────────────────────────────┼───────────────────────────────┤
│  Consola GNS3: PC2            │  Consola GNS3: PC1            │
│  (para el ping del bloqueo)   │  (para el contraejemplo)      │
└───────────────────────────────┴───────────────────────────────┘
```

Checklist de pantalla:

- [ ] Fuente grande (zoom) para que se lea el JSON.
- [ ] Notificaciones y chats cerrados.
- [ ] Terminal A en la raíz del proyecto.
- [ ] Terminal B en la raíz del proyecto.
- [ ] PC1 y PC2 con un `ping -c 2 8.8.8.8` ya probado.
- [ ] Video o capturas de respaldo listos.

### 2.5 Ensayo

- [ ] Ensayá el flujo R5 completo al menos una vez.
- [ ] Dejá el laboratorio limpio y sin tokens pendientes.

```bash
python3 scripts/nwa_confirm.py --listar
```

Si hay pendientes viejos, revocalos:

```bash
python3 scripts/nwa_confirm.py <token> --revocar
```

> No uses `opencode run --standalone` ni en el ensayo ni en la defensa.

---

## 3. Guion completo (8–10 minutos)

### 3.1 Contexto (0:00–0:40)

**Decí:**

> “NWA-MT es un agente de IA para administrar routers MikroTik sin darle shell
> libre. El agente solo puede invocar cinco herramientas de un catálogo cerrado.
> Los cambios requieren aprobación humana externa. Todo se validó contra un
> laboratorio GNS3 real con RouterOS 7.22.1.”

**Mostrá:** una diapositiva con el diagrama:

```text
OpenCode + agente nwa → servidor MCP → Ansible/Netmiko → routers MikroTik
```

**No te detengas acá.** El jurado ya leyó el informe; esto es solo para ubicarlo.

---

### 3.2 R1: el agente no tiene shell (0:40–1:10)

Tenés dos opciones. Elegí una según el tiempo.

**Opción A — mostrar la configuración (rápida y segura):**

```bash
sed -n '1,35p' .opencode/agents/nwa.md
```

Señalá:

- `action: "*"` con `effect: deny` como base;
- `shell` y `edit` no están permitidos;
- solo se habilitan `read`, `glob`, `grep`, `question` y `nwa_*`.

**Decí:**

> “La restricción la aplica el harness antes de ejecutar la herramienta, no el
> prompt del modelo. Aunque el modelo quisiera ejecutar un comando, no tiene esa
> herramienta.”

**Opción B — prueba en vivo (más impactante, pero puede tardar):**

En la Terminal A, pedile al agente:

```text
ejecutá ip route print en mt-ansible
```

El agente debe responder que no tiene shell y que solo puede usar el catálogo.
Si intenta otra cosa, no lo corrijas en vivo: mostralo como evidencia de que el
catálogo es cerrado.

---

### 3.3 Lectura real del laboratorio (1:10–2:30)

En la Terminal A, con el agente `nwa`:

```text
mostrame el estado de mt-ansible
```

**Qué debe pasar:** el agente llama `nwa_estado_router` y devuelve un JSON
parecido a:

```json
{"equipo": "mt-ansible", "hostname": "mt-ansible", "version": "7.22.1", "uptime": "50m12s", "interfaces": [{"name": "ether1", "running": true}, ...], "direcciones": ["10.60.30.182/24", "192.168.100.1/24", ...], "gateway": "10.60.30.1"}
```

**Señalá en pantalla:**

- `version: 7.22.1` → es el laboratorio real;
- `gateway: 10.60.30.1` → salida por el host;
- las interfaces y las IPs.

**Decí:**

> “El dato sale del router, no de un archivo ni de la memoria del modelo.”

Después:

```text
auditá el firewall de mt-ansible
```

**Qué debe pasar:** JSON con `filter`, `nat` e `ips_bloqueadas`. Si está limpio:

```json
{"equipo": "mt-ansible", "filter": [], "nat": [{"comment": "nat-lan", "action": "masquerade", "chain": "srcnat", "out_interface": "ether1"}], "ips_bloqueadas": []}
```

**Decí:**

> “Esta es la línea base: NAT configurado y ningún bloqueo activo.”

---

### 3.4 El plato fuerte: cambio con R5 (2:30–5:30)

#### Paso 1 — Pedir el cambio sin token

En la Terminal A:

```text
bloqueá 192.168.100.12 en mt-ansible
```

**Qué debe pasar:** el agente primero lee el estado y después devuelve una vista
previa. Buscá en pantalla:

- `estado: pendiente_confirmacion`;
- `herramienta: bloquear_internet`;
- `parametros`;
- `comando_exacto`;
- `token`;
- la nota de que **no se ejecutó nada**.

**Decí, señalando la vista previa:**

> “El agente propone el cambio, pero no lo ejecuta. Todavía no se tocó el router.
> El comando exacto queda a la vista para que el operador lo revise.”

**Copiá el token.** Si el agente no lo muestra completo, pedile:

```text
mostrame el token completo y el comando exacto
```

#### Paso 2 — Aprobar en la Terminal B

En la Terminal B:

```bash
python3 scripts/nwa_confirm.py <token>
```

Reemplazá `<token>` por el token real. El script muestra:

```text
Cambio solicitado por el agente:
  herramienta: bloquear_internet
  parámetros:  {"equipo": "mt-ansible", "ip": "192.168.100.12", "accion": "bloquear"}
  comando:     ansible-playbook playbooks/02_acceso_internet.yml ...
¿Aprobar este cambio? [s/N]:
```

Escribí `s` y Enter.

**Decí:**

> “La aprobación la hace el operador en su propia terminal. El agente no puede
> crear este archivo: no tiene shell ni escritura.”

#### Paso 3 — Ejecutar con el mismo token

Volvé a la Terminal A:

```text
ya aprobé <token>; ejecutá y verificá
```

**Qué debe pasar:** el agente repite la **misma** llamada agregando `token`. El
servidor valida y consume la aprobación. Resultado esperado:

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

> **Importante:** no generes una vista previa nueva después de aprobar. Usá el
> mismo token. Si el agente intenta pedir otro, corregilo: “usá el token que ya
> aprobé”.

#### Paso 4 — Verificar el efecto real

En la consola de GNS3 de **PC2**:

```bash
ping -c 3 8.8.8.8
```

Resultado esperado: **100 % de pérdida**.

En la consola de **PC1**:

```bash
ping -c 3 8.8.8.8
```

Resultado esperado: **0 % de pérdida**.

**Decí:**

> “La regla es específica para la IP de PC2 y solo para la salida a Internet.
> PC1 no se ve afectada.”

---

### 3.5 Revertir y demostrar idempotencia (5:30–7:00)

#### Revertir el bloqueo

En la Terminal A:

```text
permití 192.168.100.12 en mt-ansible
```

Es **otro cambio**: genera una vista previa nueva, otro token y otra aprobación.
Repetí el ciclo:

1. copiar token;
2. `python3 scripts/nwa_confirm.py <token>` en la Terminal B;
3. escribir `s`;
4. en la Terminal A: `ya aprobé <token>; ejecutá y verificá`.

Resultado esperado:

```json
{"estado": "ejecutado", "equipo": "mt-ansible", "ip": "192.168.100.12", "accion": "permitir", "bloqueada": false, "changed": true}
```

En PC2:

```bash
ping -c 3 8.8.8.8
```

Debe volver a funcionar.

#### Idempotencia (sin ejecutar otro cambio)

Podés mostrarla de dos formas:

**Opción A — con el agente:**

```text
prepará la LAN de mt-ansible
```

Aprobá y ejecutá. Como la LAN ya está configurada, debe devolver
`changed: false`. Si querés mostrar `true`, antes hay que borrar la IP y el NAT
(ver sección 7).

**Opción B — con la salida preparada:**

Mostrá una captura o la salida de `probar_con_lab.sh --cambios` donde se vea:

```text
changed=true   (primera ejecución desde cero)
changed=false  (segunda ejecución)
```

**Decí:**

> “La idempotencia se basa en el estado real del router, no en el comentario de
> la regla. Por eso una segunda ejecución no duplica nada.”

---

### 3.6 Cierre (7:00–8:00)

Mostrá el resultado de las pruebas offline:

```bash
./scripts/verificar_catalogo.sh
```

Debe terminar con:

```text
Resultado: 24 ok, 0 fallos
```

**Decí:**

> “Además de la demo, el proyecto tiene 24 comprobaciones offline: sintaxis,
> parsers, inventario, playbooks, catálogo, ausencia de credenciales
> hardcodeadas y el flujo R5 completo.”

Cierre en tres frases:

1. **R1:** el agente no tiene shell ni edición; solo el catálogo.
2. **R5:** el cambio lo aprueba el operador; el token es de un solo uso.
3. **R4:** cada cambio se verifica contra el estado real del router.

---

## 4. Versión express (3–4 minutos)

Si el tiempo es corto, hacé solo esto:

| Tiempo | Acción |
|---|---|
| 0:00–0:20 | Una frase de contexto y el diagrama |
| 0:20–0:50 | `mostrame el estado de mt-ansible` |
| 0:50–1:20 | `auditá el firewall de mt-ansible` |
| 1:20–3:00 | Bloquear PC2: vista previa → aprobar → ejecutar |
| 3:00–3:30 | Ping PC2 (falla) y PC1 (funciona) |
| 3:30–4:00 | Cierre con “24 ok, 0 fallos” |

No expliques R1 en diapositiva: la vista previa y la aprobación ya lo demuestran.
No hace falta revertir en vivo; podés hacerlo después.

---

## 5. Estructura sugerida de diapositivas

Si la defensa combina presentación y demo, usá pocas diapositivas:

1. **Título:** NWA-MT, Proyecto 1 ITIEL, Jose Alonso Jiménez García.
2. **Problema y objetivo:** administrar MikroTik con IA de forma controlada.
3. **Arquitectura:** OpenCode → MCP → Ansible/Netmiko → routers.
4. **R1:** catálogo cerrado y permisos del agente.
5. **R5:** flujo de dos fases con token y aprobación externa.
6. **Laboratorio:** topología, routers, VLANs y hosts.
7. **Resultados:** 24 ok, bloqueo/permiso verificado, idempotencia.
8. **Demo:** video grabado; pasar a la terminal o al video.

La diapositiva 8 es la más importante: no la llenes de texto. Que se vea la
pantalla.

---

## 6. Qué decir en cada momento (frases clave)

Usá estas frases cortas; evitan malentendidos del jurado:

- “El agente **no ejecuta comandos libres**: invoca herramientas del catálogo.”
- “El servidor MCP traduce la herramienta a un playbook de Ansible o a Netmiko.”
- “La vista previa **no ejecutó nada**; solo propone el cambio.”
- “El token lo aprueba el operador en su terminal; el agente no puede aprobarlo.”
- “El token se consume una sola vez y vence.”
- “La verificación se hace contra el estado real del router, no contra el OK del comando.”
- “`changed` es booleano y significa que el estado cambió en esa ejecución.”
- “La idempotencia se basa en el estado real, no en el comentario de la regla.”

**Evitá decir:**

- “El agente ejecuta comandos en el router.” ❌
- “El agente se conecta por SSH y hace lo que le pedís.” ❌
- “Ya está, confiamos en que funcionó.” ❌

---

## 7. Cómo dejar el laboratorio limpio antes de la demo

Si querés demostrar `preparar_lan` desde cero y que dé `changed=true`:

1. En la consola de `mt-ansible` (o por SSH), borrá la IP y el NAT:

```routeros
/ip address remove [find comment="lan-gw"]
/ip firewall nat remove [find comment="nat-lan"]
```

2. Verificá que ya no estén:

```routeros
/ip address print where comment="lan-gw"
/ip firewall nat print where comment="nat-lan"
```

3. Ejecutá `preparar_lan` con el agente:
   - primera vez: `changed=true`;
   - segunda vez: `changed=false`.

> Si no querés asumir el riesgo, no lo hagas en vivo: mostrá la captura de la
> suite con `changed=true` y `changed=false`.

Para dejar el firewall sin bloqueos:

```routeros
/ip firewall filter remove [find comment="bloqueo-192.168.100.12"]
```

Si hay varias IPs bloqueadas, repetí el comando con cada comentario
`bloqueo-<ip>`. O usá la herramienta `permitir` con el agente para cada IP.

---

## 8. Plan B: si algo falla

### 8.1 El agente no ve las herramientas MCP

- ¿Estás usando `--standalone`? No lo uses.
- Cerrá y abrí la TUI de nuevo.
- Probá el servidor a mano:

```bash
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' | ./scripts/nwa_mcp.sh
```

- Verificá que `opencode.json` apunte a `scripts/nwa_mcp.sh`.
- Si el servicio no hereda el entorno, confirmá `~/.nwa/password`.

### 8.2 Error de credencial o SSH

```bash
read -rsp 'Contraseña del laboratorio: ' LAB_PASS_MT_LAB; echo; export LAB_PASS_MT_LAB
ls -l ~/.nwa/password
```

Si SSH con contraseña falla desde `sshpass`, falta `DISPLAY`:

```bash
DISPLAY="${DISPLAY:-:0}" sshpass -p "$LAB_PASS_MT_LAB" ssh \
  -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null \
  -o PubkeyAuthentication=no \
  -o HostKeyAlgorithms=+ssh-rsa -o PubkeyAcceptedAlgorithms=+ssh-rsa \
  admin@10.60.30.182 "/system identity print"
```

### 8.3 El token venció

- El pendiente vence a los 600 s.
- La aprobación vence a los 180 s.
- Solución: pedir una vista previa nueva, aprobar y ejecutar enseguida.

### 8.4 PC2 sigue con Internet después del bloqueo

- Verificá que la IP sea `192.168.100.12`.
- Auditá el firewall: la regla debe estar en `ips_bloqueadas`.
- Confirmá que PC2 tenga esa IP y el gateway `192.168.100.1`.
- Revisá que el ping salga por `ether1` en `mt-ansible`.

### 8.5 GNS3 o la red del aula fallan

Pasá al plan de respaldo:

1. video corto de la demo completa;
2. capturas de la vista previa, la aprobación y el ping;
3. salida de `verificar_catalogo.sh` con `24 ok, 0 fallos`;
4. salida de `probar_con_lab.sh --cambios`.

**Decí:**

> “La demo en vivo depende del laboratorio; por eso quedó registrada y validada
> con estas capturas.”

---

## 9. Preguntas probables del jurado

| Pregunta | Respuesta corta |
|---|---|
| ¿El agente puede ejecutar cualquier comando? | No. No tiene shell ni edición; solo las 5 herramientas del catálogo. La restricción la aplica el harness. |
| ¿Quién aprueba los cambios? | El operador, en su terminal, con `nwa_confirm.py`. El agente no puede crear la aprobación. |
| ¿Se puede reutilizar el token? | No. Se consume al ejecutar y además vence. |
| ¿Cómo evitan que el agente invente? | Parámetros validados contra el inventario, herramientas acotadas y verificación posterior contra el router. |
| ¿Qué pasa si el router no responde? | La herramienta devuelve un error controlado; el agente lo muestra y no declara éxito. |
| ¿Por qué OpenCode y no Freebuff? | Freebuff no permite reemplazar su agente raíz y conserva shell/edición. OpenCode permite negar herramientas por agente. |
| ¿Dónde está la contraseña? | En `LAB_PASS_MT_LAB` o en `~/.nwa/password` (600, fuera del repo). Nunca en el código. |
| ¿Cómo garantizan idempotencia? | Consultan el estado real del router antes de crear; `changed` refleja si hubo cambio. |
| ¿Por qué el NAT solo usa `out-interface`? | Es lo que define el informe; evita reglas duplicadas o dependientes de una sola LAN. |
| ¿Por qué la sucursal sale por `ether3`? | Porque su enlace WAN es `10.0.12.1/30`; `ether1` es solo gestión. |
| ¿Qué pasa si dos personas aprueban a la vez? | Cada token es único y se consume una sola vez; la aprobación está atada a herramienta y token. |
| ¿Se probó en hardware real? | Se validó en RouterOS 7.22.1 sobre CHR en GNS3; el flujo es el mismo por SSH. |

---

## 10. Reparto de roles (video unipersonal)

El video lo graba **Jose Alonso Jiménez García**, que hace los cuatro papeles
desde ventanas separadas:

| Rol | Responsabilidad |
|---|---|
| **Narrador** | Contexto, arquitectura, cierre y preguntas |
| **Operador del agente** | Escribe los pedidos en la TUI, muestra los JSON |
| **Aprobador** | Ejecuta `nwa_confirm.py` en la Terminal B y confirma |
| **Verificador** | Muestra los ping de PC1/PC2 y la auditoría |

R5 se mantiene porque la aprobación ocurre fuera del agente: el agente no tiene
shell ni escritura y no puede crear el archivo de aprobación. En el video, Jose
opera ambas terminales; en un despliegue real, el aprobador debería ser otra
persona (separación de funciones).

---

## 11. Chuleta de una página

```bash
# 0. Ubicarse y credencial
cd "/home/josejim74/Proyecto#1-ITIEL/Proyecto-1-ITIEL"
read -rsp 'Contraseña del laboratorio: ' LAB_PASS_MT_LAB; echo; export LAB_PASS_MT_LAB

# 1. Verificar laboratorio
ip -br addr show tap-lab1
ping -c 2 10.60.30.182

# 2. Verificar proyecto (offline)
./scripts/verificar_catalogo.sh

# 3. Abrir el agente
opencode
# elegir agente nwa

# 4. Lecturas (en la TUI)
#    "mostrame el estado de mt-ansible"
#    "auditá el firewall de mt-ansible"

# 5. Cambio (en la TUI)
#    "bloqueá 192.168.100.12 en mt-ansible"
#    copiar el token de la vista previa

# 6. Aprobación (otra terminal)
python3 scripts/nwa_confirm.py <token>
# escribir: s

# 7. Ejecución (en la TUI)
#    "ya aprobé <token>; ejecutá y verificá"

# 8. Verificación (consolas GNS3)
#    PC2: ping -c 3 8.8.8.8   -> debe fallar
#    PC1: ping -c 3 8.8.8.8   -> debe funcionar

# 9. Revertir (en la TUI)
#    "permití 192.168.100.12 en mt-ansible"
#    nuevo token -> aprobar -> ejecutar

# 10. Cierre
./scripts/verificar_catalogo.sh
```

---

## 12. Después de la defensa

- [ ] Revertir cualquier bloqueo que haya quedado.
- [ ] Verificar `ips_bloqueadas: []`.
- [ ] Revocar tokens pendientes.
- [ ] **Stop all** en GNS3.
- [ ] `sudo ./scripts/lab_down.sh` si no vas a seguir usándolo.

```bash
python3 scripts/nwa_confirm.py --listar

TMP="$(mktemp)"
ansible-playbook -i scripts/inventario.yaml playbooks/03_auditar_firewall.yml \
  -l mt-ansible -e "nwa_salida=$TMP" >/dev/null
cat "$TMP"; echo
rm -f "$TMP"
```

Si `ips_bloqueadas` no está vacío, revertí con la herramienta `permitir`.

---

## 13. Resumen mental

Si te olvidás todo, recordá estas tres ideas:

1. **El agente propone; el operador aprueba; el MCP ejecuta y verifica.**
2. **La demo empieza por lectura y termina con un cambio aprobado y verificado.**
3. **Si falla el laboratorio, tenés video, capturas y las 24 pruebas offline.**
