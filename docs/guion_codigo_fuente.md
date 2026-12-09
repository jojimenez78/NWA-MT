# Guion — Estructura del proyecto y código fuente (NWA-MT)

**Objetivo de esta parte del video:** mostrar el código fuente completo, explicar cómo funciona cada capa y cumplir el punto 2 del profesor ("código fuente completo: playbooks Ansible / scripts Python-Netmiko-Paramiko-NAPALM / scripts de sistema").

**Formato:** tenés este archivo abierto en el **segundo monitor** y leés los comentarios en voz alta mientras ejecutás los comandos en la terminal principal.

**Duración estimada:** 6–8 minutos.

**Regla de oro:** nunca mostrar la contraseña en cámara. Usá `read -rsp` o `ls -l ~/.nwa/password`, nunca `cat ~/.nwa/password`.

---

## Escena A — Estructura general del proyecto (0:00–1:30)

**En pantalla:** terminal en la raíz del proyecto.

**Comando:**

```bash
cd "/home/josejim74/Proyecto#1-ITIEL/Proyecto-1-ITIEL"
tree -L 2 --dirsfirst
```

**Comentario para leer (segundo monitor):**

> "Este es el repositorio de NWA-MT. Está organizado en cuatro capas: playbooks de Ansible para los cambios de red, scripts Python para lectura y orquestación, el servidor MCP que expone el catálogo de herramientas, y scripts de sistema para el laboratorio y la trazabilidad. Todo vive en el mismo proyecto; no hay código suelto fuera del repo."

---

## Escena B — R1: el agente no tiene comando libre (1:30–3:00)

**En pantalla:** permisos del agente `nwa`.

**Comando:**

```bash
sed -n '1,60p' .opencode/agents/nwa.md
```

**Comentario para leer:**

> "Aquí está el cumplimiento de R1. El agente `nwa` declara permisos restrictivos: `shell` y `edit` están denegados por la regla `*`. Solo se habilitan `read`, `glob`, `grep`, `question` y las herramientas `nwa_*`. La restricción la aplica el harness de OpenCode antes de ejecutar cualquier herramienta, no el prompt del modelo. Es decir, el agente no puede correr comandos arbitrarios ni editar archivos por su cuenta."

**Por qué no Freebuff (opcional, si preguntan):**

> "El único cambio técnico frente a P1 es el runtime: Freebuff conserva shell y edición en su agente raíz; OpenCode permite negarlos por agente. Es una corrección para cumplir R1, no un cambio de alcance."

---

## Escena C — El catálogo MCP: las 5 herramientas (3:00–5:00)

**En pantalla:** definición de las herramientas del servidor MCP.

**Comando:**

```bash
grep -nE '"estado_router"|"auditar_firewall"|"ruta_default"|"bloquear_internet"|"preparar_lan"' scripts/catalogo_mcp.py
```

**Comentario para leer:**

> "El servidor MCP expone exactamente cinco herramientas, con JSON Schema y validación de parámetros. Dos son de solo lectura: `estado_router` y `auditar_firewall`. Tres son de cambio y usan flujo de dos fases: `bloquear_internet`, `permitir_internet` (dentro del mismo playbook de acceso) y `preparar_lan`. Ninguna acepta comandos arbitrarios; los parámetros se validan contra el inventario."

**Si preguntan por NAPALM:**

> "NAPALM no se usó. Los tres casos se resuelven con Netmiko para lectura y Ansible para cambios; agregar NAPALM no aportaba una ventaja concreta a esta topología."

---

## Escena D — Lectura: estado_router.py (5:00–6:30)

**En pantalla:** script de lectura por Netmiko.

**Comando:**

```bash
sed -n '1,80p' scripts/estado_router.py
```

**Comentario para leer:**

> "Este es el script de lectura. Usa Netmiko sobre SSH para conectarse al router MikroTik, consulta identidad, versión, interfaces, direcciones IP y gateway por defecto, y devuelve todo como una línea JSON en stdout. Resuelve la credencial del laboratorio desde `LAB_PASS_MT_LAB` o desde `~/.nwa/password`, nunca del código. Es la herramienta que el agente llama primero en cada caso para entender el estado actual antes de decidir qué hacer."

---

## Escena E — Cambio: bloquear/permitir Internet (6:30–8:30)

**En pantalla:** playbook de acceso a Internet.

**Comando:**

```bash
sed -n '1,70p' playbooks/02_acceso_internet.yml
```

**Comentario para leer:**

> "Este playbook gestiona el bloqueo y permiso de Internet por IP. Primero consulta si ya existe una regla de drop para esa dirección; si no existe, la crea con `action=drop` y `chain=forward`. Después ejecuta y verifica contra el estado real del router. Devuelve `changed: true` solo si realmente creó o eliminó una regla; si la regla ya estaba, devuelve `changed: false`. Es idempotente por diseño."

---

## Escena F — Cambio: preparar la LAN desde cero (8:30–10:00)

**En pantalla:** playbook de preparación de LAN.

**Comando:**

```bash
sed -n '1,60p' playbooks/01_preparar_lan.yml
```

**Comentario para leer:**

> "Este playbook prepara una LAN desde cero: asigna la IP de gateway a la interfaz LAN, crea el NAT masquerade hacia la WAN y verifica que quede activo. Como el anterior, consulta antes de crear, así que si ejecutás dos veces seguidas, la segunda devuelve `changed: false`. Esto se vio en el Caso 3 del video."

---

## Escena G — Auditoría: 03_auditar_firewall.yml (10:00–11:00)

**En pantalla:** playbook de auditoría.

**Comando:**

```bash
sed -n '1,50p' playbooks/03_auditar_firewall.yml
```

**Comentario para leer:**

> "Este playbook solo lee: consulta las reglas de filter y de nat del router, y deriva la lista de IPs bloqueadas. No modifica nada. Se usa para verificar después de cada cambio y también como paso inicial de razonamiento del agente."

---

## Escena H — Aprobación humana: nwa_confirm.py (11:00–12:30)

**En pantalla:** script de aprobación externa.

**Comando:**

```bash
sed -n '1,60p' scripts/nwa_confirm.py
```

**Comentario para leer:**

> "Este es el componente de R5: la aprobación está fuera del modelo. El agente no puede crear este archivo; solo el operador puede, desde su propia terminal. Genera un token de un solo uso que vence en 180 segundos. El MCP exige que exista la aprobación, que sea de la misma herramienta y que no haya vencido, antes de ejecutar cualquier cambio. El token se guarda truncado y con hash; nunca se guarda la contraseña."

---

## Escena I — Trazabilidad: nwa_log.py y ver_log.py (12:30–13:30)

**En pantalla:** logger y visor de logs.

**Comando:**

```bash
sed -n '1,40p' scripts/nwa_log.py
echo "---"
sed -n '1,40p' scripts/ver_log.py
```

**Comentario para leer:**

> "Cada vista previa, aprobación, ejecución y lectura queda registrada en `logs/nwa-sesion.jsonl`. El token se almacena truncado y hasheado; la contraseña nunca se escribe. Con `ver_log.py` se puede ver la línea de tiempo de la sesión para la defensa. Además, `exportar_sesion.sh` guarda la conversación de OpenCode para que el profesor tenga la evidencia completa."

---

## Escena J — Cierre y informe breve (13:30–14:30)

**En pantalla:** informe breve.

**Comando:**

```bash
sed -n '1,40p' docs/informe_implementacion.md
```

**Comentario para leer:**

> "El informe breve resume la arquitectura, los requisitos R1 a R6, el catálogo de herramientas, la idempotencia y los resultados de validación. La suite offline dio 24 ok, 0 fallos, y el preflight de video da LISTO PARA GRABAR. El código fuente completo, el informe y los logs quedan en el repositorio."

---

## Chuleta de comandos para copiar y pegar

```bash
# Estructura
tree -L 2 --dirsfirst

# R1 - permisos del agente
sed -n '1,60p' .opencode/agents/nwa.md

# Catálogo MCP
grep -nE '"estado_router"|"auditar_firewall"|"ruta_default"|"bloquear_internet"|"preparar_lan"' scripts/catalogo_mcp.py

# Lectura
sed -n '1,80p' scripts/estado_router.py

# Cambios
sed -n '1,70p' playbooks/02_acceso_internet.yml
sed -n '1,60p' playbooks/01_preparar_lan.yml
sed -n '1,50p' playbooks/03_auditar_firewall.yml

# Aprobación y trazabilidad
sed -n '1,60p' scripts/nwa_confirm.py
sed -n '1,40p' scripts/nwa_log.py
sed -n '1,40p' scripts/ver_log.py

# Informe
sed -n '1,40p' docs/informe_implementacion.md
```

---

## Consejos para la grabación

- Abrí este guion en el segundo monitor y leé los comentarios en voz alta.
- En la terminal principal, ejecutá los comandos uno a uno y esperá a que termine cada salida antes de pasar al siguiente.
- Si el texto es largo, podés pausar OBS con **Ctrl+Alt+P** mientras leés el comentario, y reanudar cuando vayas a ejecutar el próximo comando.
- No muestres `~/.nwa/password` en pantalla; solo mostrá `ls -l ~/.nwa/password` para probar que existe y tiene permisos 600.