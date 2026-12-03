# Cambios sugeridos al informe (PDF)

El código ya quedó alineado con el informe. Estas son las correcciones de texto
para que el informe y la implementación digan lo mismo.

## 1. R1 (sección 2.2) — reemplazar el texto actual

**Actual:** "Se define un agente propio de Freebuff (carpeta `.agents/`) cuya
lista `toolNames` contiene solo las herramientas del catálogo, sin terminal ni
edición de archivos, de modo que no existe una herramienta de comando libre."

**Propuesto:**

> R1: el agente solo invoca herramientas del catálogo. Se define un agente
> primario de OpenCode (`.opencode/agents/nwa.md`) cuyos permisos niegan `shell`,
> `edit` y el acceso fuera del proyecto, y habilitan únicamente las cinco
> herramientas del servidor MCP. La restricción la aplica el harness antes de
> ejecutar la herramienta, no el prompt del modelo. El servidor MCP valida los
> parámetros contra el inventario y no acepta comandos arbitrarios.

Motivo: Freebuff no permite reemplazar su agente raíz (`base3` conserva la
terminal; `--agent` es de Codebuff). OpenCode sí permite negar herramientas por
agente.

## 2. R5 (sección 2.2) — reemplazar "En el Proyecto 2 se validará..."

**Propuesto:**

> R5: las herramientas de cambio trabajan en dos fases. La primera llamada
> devuelve una vista previa (herramienta, parámetros y comando exacto) y un token,
> sin ejecutar nada. El operador debe aprobar en su propia terminal con
> `python scripts/nwa_confirm.py <token>`. El servidor MCP verifica que exista esa
> aprobación, que corresponda a la misma herramienta, que no haya vencido (180 s)
> y la consume antes de ejecutar. El agente no tiene shell ni escritura, por lo
> que no puede emitir la aprobación por su cuenta.

## 3. Tipo de `changed` (sección 2.3, herramienta 4)

**Actual:** `"changed": 1`
**Propuesto:** `"changed": true`

Todo el catálogo usa booleano.

## 4. PCs del capítulo 5 (sección 5.3)

**Actual:** "PC1, PC2 y PC-INV son nodos de GNS3 con consola, y SRV y PC-SUC son
equipos Alpine Linux."

**Propuesto:** "PC1, PC2, PC-INV, SRV y PC-SUC son contenedores Alpine Linux en
GNS3; se configuran solos en cada arranque con el `start_command` del nodo."

## 5. Ruta por defecto de `mt-sucursal` (sección 5.3)

**Actual:** "ether1: solo gestión, sin ruta por defecto propia", mientras ether3
dice "ruta por defecto vía 10.0.12.1".

**Propuesto:** "ether1 se usa solo para gestión y no es la salida a Internet. La
ruta por defecto va por ether3 vía 10.0.12.1; por eso `wan_if` de la sucursal es
`ether3`."

## 6. NAT masquerade (sección 2.3, nota final)

El informe dice que la regla se define **solo con `out-interface`**. El playbook
viejo usaba además `src-address`; ya se corrigió el playbook para que coincida
con el informe. No hay que cambiar el texto, solo confirmar que el código usa
`out-interface=ether1 action=masquerade`.

## 7. Detalles de redacción

| Ubicación | Actual | Propuesto |
|---|---|---|
| 1.2 | "el playbook que ya probada" | "el playbook que ya probamos" |
| 2.3 | "Catálogo preliminar de herramientas" | "Catálogo de herramientas" |
| 2.5 | "el que incluye el modo gratuito de Freebuff" | nombrar un modelo concreto (por ejemplo DeepSeek V4.1 Flash) y dejar el fallback |
| Caso 3 | parte de "un router sin LAN configurada" usando `mt-ansible` | aclarar que se borran IP/NAT antes de la prueba o usar un CHR nuevo |

## 8. Nombre y portada

- Unificar **NWA-MT** en el PDF y en la presentación (la PPTX dice
  "NetAgent-MT").
- Agregar los integrantes del grupo en la portada (el enunciado pide 3–4).
- Exportar la presentación a PDF como `P1_Presentacion_Grupo10.pdf`.
- Renombrar el informe a `P1_Final_Grupo10.pdf`.

## 9. Caso 3: cómo reproducir el estado inicial

El caso 3 dice que se parte de un router sin LAN. Para que sea reproducible:

```routeros
/ip address remove [find comment="lan-gw"]
/ip firewall nat remove [find comment="nat-lan"]
```

Luego ejecutar `preparar_lan` y comprobar `changed=true` la primera vez y
`changed=false` la segunda.

## 10. Detalles técnicos que conviene mencionar (opcional)

- **Ancho de terminal de RouterOS.** RouterOS parte la línea de entrada al ancho
  del terminal (~80 columnas). Sin ajustarlo, un comando largo como el
  `:foreach` de la auditoría se ecoa partido y no se ejecuta. El inventario usa
  `ansible_user: "admin+ct511w4098h"` para el grupo `routers`; Netmiko aplica el
  mismo sufijo por su cuenta.
- **Paramiko.** RouterOS cierra la conexión si Paramiko prueba primero una llave
  local. `ansible.cfg` define `[paramiko_connection] look_for_keys = False` para
  autenticar directo con la contraseña.
- **Credenciales.** Se leen de `LAB_PASS_MT_LAB`; si el MCP lo arranca un
  servicio que no hereda el entorno, se usa `~/.nwa/password` (permisos 600,
  fuera del repositorio). Nunca están en el código ni en el inventario.
- **Validación.** R4 y R5 se probaron contra RouterOS 7.22.1 en GNS3: bloqueo y
  permiso de `192.168.100.12` con pérdida/recuperación de ping a `8.8.8.8`, y
  consumo único del token de aprobación.
