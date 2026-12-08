# Guion directo — Video de NWA-MT

**Formato:** video grabado localmente, unipersonal, sin Meet.
**Duración objetivo:** 12–14 minutos.
**Autor:** Jose Alonso Jiménez García.
**Regla:** por cada caso se ve el ciclo completo: **disparo → razonamiento →
ejecución → verificación**.

---

## Mapa contra lo que pide el profesor

| # | Requisito | Dónde se muestra |
|---|---|---|
| 1 | Demostración de todos los casos de P1 | Escenas 3, 4 y 5: casos 1, 3 y 2 |
| 2 | Código fuente completo | Escena 2: árbol, agente, MCP, playbooks y scripts |
| 3 | Breve informe de implementación | Escena 7 y `docs/informe_implementacion.md` |
| 4 | Ciclo completo por caso | Cada caso marca disparo, razonamiento, ejecución y verificación |
| 5 | Registro/trazabilidad | Escena 6: `logs/nwa-sesion.jsonl` y sesión exportada |
| 6 | Fidelidad a P1 | Escena 1 y cierre |

---

## Antes de grabar (10 minutos)

1. Laboratorio arriba: GNS3 con *Start all*, `tap-lab1` y PCs con Internet.
2. Reiniciar OpenCode una vez para que el MCP cargue el logging:

   ```bash
   cd "/home/josejim74/Proyecto#1-ITIEL/Proyecto-1-ITIEL"
   opencode service restart
   ./scripts/preflight_video.sh        # debe decir LISTO PARA GRABAR
   ```

3. Archivar el log de ensayos:

   ```bash
   if [[ -f logs/nwa-sesion.jsonl ]]; then
     mv logs/nwa-sesion.jsonl "logs/nwa-sesion-ensayo-$(date +%Y%m%d-%H%M).jsonl"
   fi
   ```

4. Abrir OBS: `Screen Capture (PipeWire)` + `Audio Input Capture` (micrófono).
   Grabar en MKV, 1080p, 30 fps. No agregues audio del sistema.
5. Cerrar notificaciones y activar **No molestar**. Usar auriculares.
6. Preparar los fallos **justo antes de cada escena**, no todos al principio:
   - Caso 3: quitar IP `192.168.100.1/24` y NAT `nat-lan` de `mt-ansible`.
   - Caso 2: quitar la ruta `0.0.0.0/0` de `mt-sucursal`.

---

## Escena 0 — Apertura (0:00–1:00)

**En pantalla:** diapositiva con título, topología y arquitectura.

**Decí:**

> “Buenas. Soy Jose Alonso Jiménez García. Este es NWA-MT, el Proyecto 1 de
> ITIEL: un agente de IA que administra routers MikroTik sin darle shell libre.
> El agente solo puede invocar cinco herramientas de un catálogo cerrado. Cada
> cambio lo aprueba una persona fuera del modelo y después se verifica contra el
> router. En este video muestro los tres casos de uso de P1, el código fuente, el
> informe breve y la trazabilidad. La demostración es real, sobre un laboratorio
> GNS3 con RouterOS 7.22.1.”

---

## Escena 1 — Fidelidad a P1 (1:00–2:00)

**En pantalla:** topología y una tabla “P1 vs. implementación”.

**Decí:**

> “Me mantengo fiel a P1: mismo problema, misma arquitectura de cinco capas,
> misma topología, mismo catálogo y mismos playbooks. El único cambio técnico es
> el runtime del agente: Freebuff conserva shell y edición en su agente raíz;
> OpenCode permite negarlos por agente. Es una corrección para cumplir R1, no un
> cambio de alcance. La automatización es Python con Netmiko y Ansible; Paramiko
> es la capa SSH que usa Netmiko.”

**Si preguntan por NAPALM:**

> “NAPALM no se usó porque los tres casos se resuelven con Netmiko y Ansible, y
> agregarlo no aportaba una ventaja concreta a esta topología.”

---

## Escena 2 — Código fuente y R1 (2:00–3:30)

**En pantalla:** terminal en la raíz del proyecto.

**Hacé:**

```bash
tree -L 2
```

**Decí:**

> “El código completo está en el repositorio. Hay playbooks Ansible para los
> cambios, scripts Python para lectura y orquestación, el servidor MCP que expone
> el catálogo, y scripts de sistema para el laboratorio.”

**Mostrá R1:**

```bash
sed -n '1,45p' .opencode/agents/nwa.md
```

**Decí:**

> “Acá está R1. La base es `deny`; solo se habilitan lectura, búsqueda, preguntas
> y las herramientas `nwa_*`. No hay `shell` ni `edit`. La restricción la aplica
> el harness antes de ejecutar la herramienta, no el prompt del modelo.”

**Mostrá el catálogo:**

```bash
grep -n '"estado_router"\|"auditar_firewall"\|"ruta_default"\|"bloquear_internet"\|"preparar_lan"' scripts/catalogo_mcp.py
```

**Decí:**

> “El catálogo tiene cinco herramientas: dos de lectura y tres de cambio. Las de
> cambio son de dos fases: vista previa con token y aprobación externa.”

**Mostrá un playbook y un script:**

```bash
sed -n '1,40p' playbooks/01_preparar_lan.yml
sed -n '1,30p' scripts/estado_router.py
```

**Decí:**

> “Los playbooks usan `community.routeros`; las lecturas usan Netmiko. Todo
> devuelve JSON con `changed` booleano. El informe breve está en
> `docs/informe_implementacion.md`; lo resumo al final.”

---

## Escena 3 — Caso 1: bloquear PC2 (3:30–6:30)

**En pantalla:** Terminal A con el agente, Terminal B para aprobar y consolas de
PC1/PC2.

### Línea base

**Prompt:**

```text
mostrame el estado de mt-ansible
```

**Mostrá:** versión `7.22.1`, gateway `10.60.30.1`, LAN `192.168.100.1/24`.

**Prompt:**

```text
auditá el firewall de mt-ansible
```

**Mostrá:** `ips_bloqueadas: []`.

**Decí:**

> “Estado inicial: gateway, LAN y sin bloqueos. PC1 y PC2 tienen Internet.”

### Disparo y razonamiento

**Prompt:**

```text
bloqueá 192.168.100.12 en mt-ansible
```

**Qué debe pasar:** el agente consulta el estado y devuelve una vista previa.

**Mostrá en el JSON:**

- `estado: pendiente_confirmacion`
- `herramienta: bloquear_internet`
- `parametros`
- `comando_exacto`
- `token`

**Decí:**

> “Disparo: pedí bloquear la IP de PC2. El agente razona: para bloquear necesita
> `bloquear_internet`, y primero consulta el estado. Devuelve una vista previa
> con el comando exacto y un token. Todavía no ejecutó nada.”

### Aprobación

**En Terminal B:**

```bash
python3 scripts/nwa_confirm.py --listar
python3 scripts/nwa_confirm.py <token>
```

Escribí `s` y Enter.

**Decí:**

> “La aprobación la hago en otra terminal. El agente no puede crear este archivo:
> no tiene shell ni escritura. El token vence a los 180 segundos y se consume una
> sola vez.”

### Ejecución

**Prompt:**

```text
ya aprobé el token <token>; ejecutá y verificá
```

**Mostrá:**

```json
{"estado": "ejecutado", "equipo": "mt-ansible", "ip": "192.168.100.12", "accion": "bloquear", "bloqueada": true, "changed": true}
```

**Decí:**

> “Ejecución: el MCP valida la aprobación y corre el playbook 02. `changed=true`.”

### Verificación

**Prompt:**

```text
auditá el firewall de mt-ansible
```

**Mostrá:** `ips_bloqueadas: ["192.168.100.12"]`.

**En PC2:**

```bash
ping -c 3 8.8.8.8
```

**Resultado:** 100 % de pérdida.

**En PC1:**

```bash
ping -c 3 8.8.8.8
```

**Resultado:** 0 % de pérdida.

**Decí:**

> “Verificación: la regla existe en el estado real, PC2 pierde Internet y PC1 no
> se afecta. La regla es específica por IP.”

### Reversión

**Prompt:**

```text
permití 192.168.100.12 en mt-ansible
```

Aprobá el nuevo token y ejecutá.

**Mostrá:** `bloqueada: false`, `changed: true`.

**En PC2:** el ping vuelve a 0 % de pérdida.

**Decí:**

> “Reversión: mismo ciclo, token nuevo. PC2 vuelve a salir. El caso 1 queda
> completo: disparo, razonamiento, ejecución y verificación.”

---

## Escena 4 — Caso 3: preparar la LAN desde cero (6:30–9:00)

**Antes de esta escena:** quitar la IP `192.168.100.1/24` y el NAT `nat-lan` de
`mt-ansible`. En PC1 y PC2, el ping a `8.8.8.8` debe dar 100 % de pérdida.

### Disparo y razonamiento

**Prompt:**

```text
las PCs de la sede no tienen Internet; prepará la LAN de mt-ansible
```

**Qué debe pasar:** el agente lee el estado, detecta que faltan la IP y el NAT, y
devuelve la vista previa de `preparar_lan`.

**Decí:**

> “Disparo: la sede perdió la IP de gateway y el NAT. El agente razona: la
> herramienta que prepara la LAN es `preparar_lan`; primero consulta el estado
> para no duplicar nada.”

### Aprobación y ejecución

Aprobá el token en Terminal B y ejecutá:

```text
ya aprobé el token <token>; ejecutá y verificá
```

**Mostrá:**

```json
{"estado": "ejecutado", "equipo": "mt-ansible", "lan_if": "ether2", "lan_gw": "192.168.100.1/24", "wan_if": "ether1", "nat": true, "changed": true}
```

**Decí:**

> “Ejecución: IP de gateway y NAT masquerade por `ether1`. `changed=true`.”

### Verificación

**Prompt:**

```text
mostrame el estado de mt-ansible
```

**Mostrá:** `192.168.100.1/24`.

**Prompt:**

```text
auditá el firewall de mt-ansible
```

**Mostrá:** `nat-lan` por `ether1`.

**En PC1 y PC2:**

```bash
ping -c 3 8.8.8.8
```

**Resultado:** 0 % de pérdida.

**Decí:**

> “Verificación: la IP y el NAT están; las PCs vuelven a salir.”

### Idempotencia

**Prompt:**

```text
prepará la LAN de mt-ansible
```

Aprobá y ejecutá otra vez.

**Mostrá:** `changed: false`.

**Decí:**

> “Idempotencia: la segunda ejecución no cambia nada porque el estado real ya
> coincide. `changed=false`.”

---

## Escena 5 — Caso 2: sucursal sin Internet (9:00–11:30)

**Antes de esta escena:** quitar la ruta `0.0.0.0/0` de `mt-sucursal`. En PC-SUC,
el ping a `8.8.8.8` debe dar 100 % de pérdida.

### Disparo y razonamiento

**Prompt:**

```text
las PCs de la sucursal no salen a Internet; diagnosticá y corregí
```

**Qué debe pasar:** el agente lee `estado_router` y `auditar_firewall` de
`mt-sucursal`, detecta `gateway: ""` y propone `ruta_default` con
`gateway=10.0.12.1`.

**Decí:**

> “Disparo: la sucursal no sale. El agente razona: primero lee el estado; si el
> gateway está vacío, la causa es la ruta por defecto. No inventa: usa
> `ruta_default` con `10.0.12.1`, que es la WAN de la sucursal. `ether1` es solo
> gestión.”

### Aprobación y ejecución

Aprobá el token y ejecutá:

```text
ya aprobé el token <token>; ejecutá y verificá
```

**Mostrá:**

```json
{"estado": "configurado", "equipo": "mt-sucursal", "gateway": "10.0.12.1", "changed": true, "verificado": true}
```

**Si además falta el NAT:** el agente propone `preparar_lan`. Aprobá ese segundo
token y ejecutalo. Debe devolver `changed: true` y `nat: true`.

### Verificación

**Prompt:**

```text
mostrame el estado de mt-sucursal
```

**Mostrá:** `gateway: 10.0.12.1`.

**En PC-SUC:**

```bash
ping -c 3 8.8.8.8
```

**Resultado:** 0 % de pérdida.

**Prompt:**

```text
auditá el firewall de mt-sucursal
```

**Mostrá:** NAT `nat-lan` por `ether3`.

**Decí:**

> “Verificación: la sucursal sale por `ether3` hacia `10.0.12.1`; PC-SUC vuelve a
> tener Internet.”

### Idempotencia

**Prompt:**

```text
configurá la ruta por defecto de mt-sucursal hacia 10.0.12.1
```

Aprobá y ejecutá.

**Mostrá:** `estado: sin_cambios`, `changed: false`, `verificado: true`.

**Decí:**

> “Idempotencia: si la ruta ya existe con el mismo gateway, no la duplica.
> `changed=false`.”

---

## Escena 6 — Trazabilidad (11:30–12:30)

**En pantalla:** Terminal B.

**Decí:**

> “Cada vista previa, aprobación, ejecución y lectura quedó en
> `logs/nwa-sesion.jsonl`. El token se guarda truncado y con hash; la contraseña
> nunca se escribe.”

**Hacé:**

```bash
python3 scripts/ver_log.py --ultimos 40
```

**Señalá la secuencia:**

```text
VISTA PREVIA → APROBADO → TOKEN CONSUMIDO → EJECUTADO changed=true → LECTURA
```

**Después:**

```bash
./scripts/exportar_sesion.sh
ls -lh logs/
```

**Decí:**

> “El JSONL es la traza del MCP y de la aprobación. El JSON de OpenCode es la
> conversación del agente con las llamadas a herramientas. Ambos quedan
> disponibles para el profesor.”

---

## Escena 7 — Informe y cierre (12:30–13:30)

**En pantalla:** `docs/informe_implementacion.md` o una diapositiva con los
resultados.

**Decí:**

> “El informe breve está en `docs/informe_implementacion.md`. Resume la
> arquitectura, R1 a R6, el catálogo, la idempotencia y las pruebas. La suite
> offline dio 24 ok, 0 fallos; el preflight dio 28 ok. Los tres casos quedaron
> verificados contra el router.”

**Cierre en cuatro frases:**

1. **R1:** el agente no tiene shell ni edición; solo el catálogo.
2. **R4:** cada cambio se verifica contra el estado real del router.
3. **R5:** la aprobación es externa y el token es de un solo uso.
4. **R6:** las credenciales viven fuera del repositorio.

**Decí:**

> “La topología y el alcance son los de P1. El único cambio es el runtime del
> agente para cumplir R1. El código fuente completo, el informe y los logs quedan
> en el repositorio. Gracias.”

---

## Chuleta de prompts y comandos

```bash
# 0. Preparación
cd "/home/josejim74/Proyecto#1-ITIEL/Proyecto-1-ITIEL"
opencode service restart
./scripts/preflight_video.sh
opencode

# 1. Caso 1
#    "mostrame el estado de mt-ansible"
#    "auditá el firewall de mt-ansible"
#    "bloqueá 192.168.100.12 en mt-ansible"
python3 scripts/nwa_confirm.py --listar
python3 scripts/nwa_confirm.py <token>
#    "ya aprobé el token <token>; ejecutá y verificá"
#    PC2: ping -c 3 8.8.8.8  -> falla
#    PC1: ping -c 3 8.8.8.8  -> funciona
#    "permití 192.168.100.12 en mt-ansible"
#    aprobar -> ejecutar -> PC2 vuelve a salir

# 2. Caso 3 (antes: quitar IP y NAT de mt-ansible)
#    "las PCs de la sede no tienen Internet; prepará la LAN de mt-ansible"
#    aprobar -> ejecutar -> verificar IP/NAT y ping
#    "prepará la LAN de mt-ansible" -> changed=false

# 3. Caso 2 (antes: quitar la ruta de mt-sucursal)
#    "las PCs de la sucursal no salen a Internet; diagnosticá y corregí"
#    aprobar -> ejecutar -> verificar gateway y ping
#    "configurá la ruta por defecto de mt-sucursal hacia 10.0.12.1"
#    -> changed=false

# 4. Trazabilidad
python3 scripts/ver_log.py --ultimos 40
./scripts/exportar_sesion.sh
```

---

## Plan B (30 segundos cada punto)

- **El agente no ve las herramientas:** reiniciar OpenCode; probar
  `printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' | ./scripts/nwa_mcp.sh`.
- **El token venció:** pedir una vista previa nueva y aprobar enseguida.
- **El agente hace lecturas extra:** cortar la espera en edición; usar el prompt
  exacto del guion.
- **Falla el laboratorio:** usar las capturas y los logs de una ejecución
  anterior; explicar que la demo ya quedó validada.
- **PC2 sigue con Internet:** verificar IP, gateway y que la regla esté en
  `ips_bloqueadas`.

---

## Después de grabar

- [ ] Detener OBS y guardar el archivo.
- [ ] Revertir cualquier bloqueo: `ips_bloqueadas: []` en ambos routers.
- [ ] Verificar PC1, PC2 y PC-SUC con Internet.
- [ ] Revocar tokens pendientes.
- [ ] Exportar la sesión con `./scripts/exportar_sesion.sh`.
- [ ] Guardar `logs/nwa-sesion.jsonl`.
- [ ] Revisar que el video muestre los tres casos y las cuatro fases de cada uno.
