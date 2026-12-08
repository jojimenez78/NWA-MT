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
| `ansible.cfg` | Paramiko sin llaves locales + sin warnings |
| `scripts/requirements.txt` | Dependencias Python (Netmiko, PyYAML) |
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
read -rsp 'Contraseña del laboratorio: ' LAB_PASS_MT_LAB; echo; export LAB_PASS_MT_LAB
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

## Comandos largos y ancho de terminal (hallazgo del laboratorio)

RouterOS parte la línea de entrada al ancho del terminal (80 columnas por
defecto). El `:foreach` de la auditoría se veía partido en varias líneas y
RouterOS solo lo ecoaba, sin ejecutarlo. Netmiko lo evita agregando
`+ct511w4098h` al usuario SSH; el plugin de Ansible no lo hace.

La solución es declarar el sufijo en el inventario, solo para el grupo
`routers`:

```yaml
routers:
  vars:
    # c=sin color, t=sin autodetectar terminal, 511w=ancho, 4098h=alto
    ansible_user: "admin+ct511w4098h"
```

`estado_router.py` quita el sufijo antes de pasarlo a Netmiko, porque Netmiko
lo agrega por su cuenta (duplicarlo hace fallar la autenticación).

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

- La contraseña se resuelve en este orden:
  1. `LAB_PASS_MT_LAB`;
  2. `~/.nwa/password` (permisos `600`, fuera del repositorio), solo como
     respaldo para cuando el MCP lo arranca un servicio que no hereda el
     entorno del shell.
- El servidor MCP inyecta la credencial en los subprocesos (scripts Python y
  `ansible-playbook`); el inventario aplica el mismo orden de resolución.
- Nunca está en el inventario, el código ni el prompt.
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
read -rsp 'Contraseña del laboratorio: ' LAB_PASS_MT_LAB; echo; export LAB_PASS_MT_LAB
./scripts/probar_con_lab.sh
./scripts/probar_con_lab.sh --cambios   # incluye cambios reales
```

Si el MCP lo arranca un servicio que no hereda el entorno del shell, se puede
crear el respaldo local una sola vez:

```bash
install -m 600 /dev/stdin ~/.nwa/password   # pegá la contraseña y presioná Ctrl-D
```

Demostración de R5 con el agente (dos terminales o dos pasos):

```bash
# 1) el agente devuelve la vista previa y el token
opencode run --agent nwa "bloqueá 192.168.100.12 en mt-ansible"
# 2) el operador aprueba en SU terminal
python scripts/nwa_confirm.py <token>
# 3) el agente ejecuta con el token y vuelve a auditar
opencode run -c --agent nwa "ya aprobé <token>; ejecutá y verificá"
```

## Validación en el laboratorio (RouterOS 7.22.1)

Ejecutado contra los CHR reales de GNS3:

| Prueba | Resultado |
|---|---|
| `estado_router` mt-ansible | `gateway=10.60.30.1`, 7 interfaces |
| `estado_router` mt-sucursal | `gateway=10.0.12.1`, salida por `ether3` |
| `auditar_firewall` | JSON con `filter`, `nat`, `ips_bloqueadas` |
| `preparar_lan` desde cero | 1.ª `changed=true`, 2.ª `changed=false` |
| `bloquear_internet 192.168.100.12` | `bloqueada=true`; PC2 pierde ping a 8.8.8.8 |
| `permitir` | `bloqueada=false`; PC2 recupera ping |
| vista previa sin token | no ejecuta y devuelve token |
| ejecución sin aprobación | rechazada |
| token reutilizado | rechazado |
| PC1 (192.168.100.11) | ping a 8.8.8.8 sin pérdida |

## Limitaciones conocidas

- `opencode run --standalone` tiene una carrera de arranque: el MCP conecta
  después de que el agente resuelve su lista de herramientas, así que en ese
  modo el agente no ve las cinco herramientas. Para la demo usar la TUI o
  `opencode run` normal (servicio de fondo).
- `mt-sucursal` sale por `ether3` (10.0.12.1); `ether1` es solo gestión.
- El NAT se define solo por `out-interface`, tal como dice el informe; se quitó
  el `src-address` que tenía el playbook viejo.
- El agente `nwa` no puede leer `.env` ni salir del directorio del proyecto.
- `preparar_lan` y `bloquear_internet` verifican el estado real (no solo su
  propio comentario), así que no duplican reglas preexistentes equivalentes.
