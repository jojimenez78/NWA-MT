# Implementación técnica de NWA-MT

Este documento describe la capa técnica implementada y cómo se sostienen los
requisitos R1–R6 del informe. No reemplaza al informe: lo aterriza.

## Arquitectura implementada

```
Operador
  │  lenguaje natural
  ▼
Agente OpenCode "nwa"  (.opencode/agents/nwa.md)
  │  permisos: shell=deny, edit=deny, solo herramientas nwa_*
  ▼
Servidor MCP local "nwa"  (scripts/catalogo_mcp.py, stdio)
  │  5 herramientas con JSON Schema
  ▼
Scripts Python (Netmiko) + playbooks Ansible (community.routeros)
  │
  ▼
Routers MikroTik CHR en GNS3
```

## Archivos

| Archivo | Función |
|---|---|
| `playbooks/01_preparar_lan.yml` | IP de gateway + NAT masquerade, con verificación |
| `playbooks/02_acceso_internet.yml` | Bloqueo/permiso por IP, valida LAN, verifica |
| `playbooks/03_auditar_firewall.yml` | Lectura de filtro y NAT, deriva `ips_bloqueadas` |
| `scripts/estado_router.py` | Lectura por Netmiko, JSON |
| `scripts/ruta_default.py` | Ruta por defecto, idempotente, no sobrescribe |
| `scripts/catalogo_mcp.py` | Servidor MCP con las 5 herramientas |
| `scripts/nwa_confirm.py` | Aprobación humana fuera del modelo (R5) |
| `scripts/nwa_mcp.sh` | Arranca el MCP con el Python del proyecto (Netmiko) |
| `scripts/test_parsers.py` | Pruebas de parsers RouterOS, sin laboratorio |
| `scripts/test_mcp_offline.py` | Pruebas del MCP y del flujo de aprobación |
| `scripts/verificar_catalogo.sh` | Verificación offline completa |
| `scripts/probar_con_lab.sh` | Pruebas contra el laboratorio real |
| `opencode.json` | Configuración del servidor MCP para OpenCode |
| `.opencode/agents/nwa.md` | Agente restringido (R1) |
| `.agents/mcp.json` | Equivalente para Freebuff (respaldo) |

## R1: el agente no tiene comando libre

Se cumple en el harness, no en el prompt:

- El agente `nwa` declara `permissions` con `*: deny` y solo habilita `read`,
  `glob`, `grep`, `question` y `nwa_*` (las herramientas del catálogo).
- `shell` y `edit` quedan denegados por la regla `*`.
- `external_directory` también está denegado.
- El servidor MCP expone exactamente 5 herramientas y no acepta comandos
  arbitrarios: los parámetros se validan contra el inventario.

Forma de ejecución restringida:

```bash
cd Proyecto-1-ITIEL
export LAB_PASS_MT_LAB='admin'
opencode run --agent nwa "revisá el estado de mt-ansible"
```

En la TUI se elige el agente `nwa` en el selector de agentes.

> Nota: con Freebuff esto **no** se puede garantizar, porque su agente raíz
> `base3` conserva `run_terminal_command` y la CLI no permite reemplazarlo
> (`--agent` es de Codebuff). Por eso el proyecto usa OpenCode.

## R4: consultar, ejecutar y verificar

- `01` y `02` consultan con `:put [:len [... find ...]]` antes de crear.
- Después de cambiar, vuelven a leer y fallan si el estado no es el esperado.
- La segunda ejecución devuelve `changed=false`.
- `ruta_default.py` relee la tabla de rutas y devuelve `verificado`.

## R5: aprobación fuera del modelo

Flujo real, no una promesa:

1. El agente llama una herramienta de cambio **sin** `token`.
2. El MCP crea `~/.nwa/pending/<token>.json` y devuelve vista previa + token.
   **No ejecuta nada.**
3. El operador ejecuta en su terminal:
   `python scripts/nwa_confirm.py <token>`
   Eso crea `~/.nwa/approvals/<token>.json` (vence en 180 s).
4. El agente repite la llamada con el token.
5. El MCP exige que exista la aprobación, que sea de la misma herramienta y que
   no haya vencido; después la consume (no se puede reutilizar).

El agente no tiene shell ni escritura, así que no puede crear la aprobación por
su cuenta.

## R6: credenciales y ejecución local

- La contraseña se lee de `LAB_PASS_MT_LAB`; nunca está en el inventario, el
  código ni el prompt.
- Todo corre en el host Linux; los routers solo reciben cambios por SSH.

## Contrato de salida

- Scripts Python: una línea JSON por stdout, logs por stderr.
- Playbooks: escriben el JSON en `nwa_salida` (archivo temporal que pasa el MCP)
  y además imprimen `NWA_JSON {...}` para lectura humana.
- `changed` es siempre booleano (`true`/`false`).
- Códigos: `0` ok, `2` error de parámetros/conflicto, `3` error de ejecución.

## Cómo probar

Offline (no requiere laboratorio):

```bash
cd Proyecto-1-ITIEL
./scripts/verificar_catalogo.sh
```

Con laboratorio:

```bash
sudo ./scripts/lab_up.sh          # requiere contraseña
# En GNS3: abrir Proyecto-1-ITIEL.gns3 y Start all
export LAB_PASS_MT_LAB='admin'
./scripts/probar_con_lab.sh
./scripts/probar_con_lab.sh --cambios   # incluye cambios reales
```

## Limitaciones conocidas

- Los parsers de `estado_router.py` asumen la salida `print terse` de RouterOS
  7.x. Están cubiertos por pruebas con fixtures, pero falta validarlos contra
  los CHR reales.
- `03_auditar_firewall.yml` usa scripting de RouterOS (`:foreach ... :put`) para
  producir líneas estables; conviene confirmarlo en la versión 7.22.1 del lab.
- `mt-sucursal` sale por `ether3` (10.0.12.1); `ether1` es solo gestión.
- El NAT se define solo por `out-interface`, tal como dice el informe; se quitó
  el `src-address` que tenía el playbook viejo.
- El agente `nwa` no puede leer `.env` ni salir del directorio del proyecto.
