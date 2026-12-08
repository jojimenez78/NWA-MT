# Informe breve de implementación — NWA-MT

**Proyecto 1 de ITIEL** — Redes programables, UTN Sede San Carlos, Grupo 10.
**Autor:** Jose Alonso Jiménez García.

## 1. Resumen

NWA-MT es un agente de IA que administra routers MikroTik **sin recibir shell ni
permisos de edición**. El agente solo puede invocar cinco herramientas de un
catálogo cerrado; cada cambio se propone como vista previa, lo aprueba una
persona fuera del modelo y recién entonces el servidor MCP ejecuta el playbook o
script y verifica el estado real del router.

La implementación se validó en un laboratorio GNS3 con tres routers CHR
RouterOS 7.22.1, cinco contenedores Alpine y un enlace TAP del host. Se
reprodujeron los tres casos de uso de P1.

## 2. Arquitectura

```text
Operador
  │  lenguaje natural
  ▼
Agente OpenCode "nwa"  (.opencode/agents/nwa.md)
  │  permisos: shell=deny, edit=deny, solo herramientas nwa_*
  ▼
Servidor MCP local "nwa"  (scripts/catalogo_mcp.py, stdio)
  │  5 herramientas con JSON Schema y validación
  ▼
Scripts Python (Netmiko) + playbooks Ansible (community.routeros)
  │
  ▼
Routers MikroTik CHR en GNS3
```

La restricción de R1 la aplica el **harness**, no el prompt: aunque el modelo
quisiera ejecutar un comando, no tiene la herramienta `shell`. El agente tampoco
puede crear la aprobación porque no tiene escritura ni shell.

## 3. Requisitos y cómo se cumplen

| Requisito | Implementación |
|---|---|
| **R1** — sin comando libre | `.opencode/agents/nwa.md` parte de `deny` total y solo habilita `read`, `glob`, `grep`, `question` y `nwa_*`. `shell` y `edit` no existen para el agente. |
| **R2/R3** — catálogo cerrado | Cinco herramientas MCP con esquema JSON, validación de equipo, IPv4 y pertenencia a la LAN. |
| **R4** — verificación | Cada playbook y script vuelve a consultar el router después de cambiar y devuelve `changed` booleano y el estado observado. |
| **R5** — aprobación humana | Vista previa con token → `scripts/nwa_confirm.py` en otra terminal → ejecución con el mismo token. El token vence a los 180 s y se consume una sola vez. |
| **R6** — credenciales | Se leen de `LAB_PASS_MT_LAB` o de `~/.nwa/password` (permisos 600, fuera del repositorio). Nunca se escriben en el código ni en los logs. |

## 4. Catálogo de herramientas

| Herramienta | Tipo | Parámetros | Acción |
|---|---|---|---|
| `estado_router` | lectura | `equipo` | hostname, versión, uptime, interfaces, direcciones y gateway |
| `auditar_firewall` | lectura | `equipo` | reglas de filtro, NAT e `ips_bloqueadas` |
| `ruta_default` | cambio | `equipo`, `gateway`, `token` | ruta `0.0.0.0/0` idempotente; no sobrescribe otro gateway |
| `bloquear_internet` | cambio | `equipo`, `ip`, `accion`, `token` | bloquea o permite una IP de la LAN |
| `preparar_lan` | cambio | `equipo`, `token` | IP de gateway y NAT masquerade por la WAN |

Los cambios se ejecutan con Ansible (`community.routeros`) y las lecturas con
Netmiko. El NAT se define solo con `out-interface`, como indica el informe.

## 5. Flujo de un cambio (R5)

1. El operador pide un cambio en lenguaje natural.
2. El agente consulta el estado real y llama a la herramienta **sin token**.
3. El servidor MCP valida los parámetros, genera un token y devuelve una vista
   previa con el comando exacto. **No ejecuta nada.**
4. El operador revisa y aprueba en su propia terminal:

   ```bash
   python scripts/nwa_confirm.py <token>
   ```

5. El agente repite la llamada con el token. El MCP comprueba que la aprobación
   exista, sea de esa herramienta y no haya vencido; la consume y ejecuta.
6. El resultado incluye `changed` y `verificado`. El agente no declara éxito si
   la verificación falla.

## 6. Idempotencia

La idempotencia se basa en el **estado real del router**, no en el comentario de
la regla:

- `preparar_lan` busca cualquier `masquerade` de `srcnat` por la interfaz WAN.
- `bloquear_internet` busca cualquier `drop` de `forward` para la IP y la WAN.
- `ruta_default` no sobrescribe una ruta existente con otro gateway: devuelve
  `conflicto`.

Una segunda ejecución devuelve `changed: false`.

## 7. Topología y datos del laboratorio

- GNS3 2.2.61; tres CHR RouterOS **7.22.1** y cinco Alpine Linux.
- `tap-lab1` con `10.60.30.1/24`; gestión en `.182` (`mt-ansible`), `.183`
  (`mt-sucursal`) y `.184` (`mt-sw1`).
- LAN de la sede: `192.168.100.0/24` (`PC1 .11`, `PC2 .12`) por `ether2`.
- Sucursal: `192.168.200.0/24` (`PC-SUC .10`) por `ether2`; WAN por `ether3`
  hacia `10.0.12.1`. `ether1` es solo gestión.
- `mt-ansible` sale a Internet por `ether1` hacia `10.60.30.1`.

## 8. Casos validados

| Caso | Resultado |
|---|---|
| **1. Bloquear una PC** | `bloquear_internet 192.168.100.12` → `changed: true`; PC2 100 % de pérdida; PC1 sin afectación; `permitir` restaura el ping. |
| **2. Sucursal sin Internet** | `ruta_default` hacia `10.0.12.1` → `changed: true` y `verificado: true`; PC-SUC vuelve a 0 % de pérdida; segunda ejecución `changed: false`. |
| **3. LAN desde cero** | `preparar_lan` → `changed: true`; IP `192.168.100.1/24` y NAT por `ether1`; PCs vuelven a salir; segunda ejecución `changed: false`. |

También se comprobó que sin aprobación el MCP rechaza la ejecución y que el
token no se puede reutilizar.

## 9. Trazabilidad

Cada evento queda en `logs/nwa-sesion.jsonl`:

- `preview`, `aprobacion`, `rechazo`, `revocacion`, `consumo_aprobacion`;
- `lectura`, `ejecucion` y `error`;
- herramienta, parámetros, resultado, `changed`, `verificado`, duración y
  últimas líneas de Ansible.

El token se guarda truncado y con hash; la contraseña nunca se escribe. La
conversación del agente se exporta con `scripts/exportar_sesion.sh` a
`logs/opencode-*.json`.

Para revisar la evidencia:

```bash
python3 scripts/ver_log.py --ultimos 40
```

## 10. Pruebas

| Prueba | Resultado |
|---|---|
| `./scripts/verificar_catalogo.sh` | **24 ok, 0 fallos** |
| `./scripts/preflight_video.sh` | **28 ok, 0 fallos, 0 avisos** |
| `./scripts/probar_con_lab.sh --cambios` | lectura, cambios e idempotencia en verde |
| Flujo R5 con el agente OpenCode | vista previa, aprobación y consumo único verificados |

## 11. Cambio técnico respecto de P1

Se mantiene el problema, la arquitectura de cinco capas, la topología, el
catálogo y los playbooks. El único cambio es el **runtime del agente**:
Freebuff conserva `shell` y edición en su agente raíz; OpenCode permite negarlos
por agente. Es una corrección para cumplir R1, no un cambio de alcance.

## 12. Limitaciones

- La validación se hizo sobre CHR en GNS3, no sobre hardware físico; el flujo por
  SSH es el mismo.
- El agente depende del servidor MCP local y del laboratorio encendido.
- El token de aprobación es local al host; no está pensado para multiusuario.
- `opencode run --standalone` tiene una carrera de arranque: para la demo se usa
  la TUI o `opencode run` normal.

## 13. Cómo reproducir

```bash
cd "/home/josejim74/Proyecto#1-ITIEL/Proyecto-1-ITIEL"

# 1. Laboratorio
sudo ./scripts/lab_up.sh
# En GNS3: abrir Proyecto-1-ITIEL.gns3 y Start all

# 2. Credencial (no se escribe en el repo)
read -rsp 'Contraseña del laboratorio: ' LAB_PASS_MT_LAB; echo
export LAB_PASS_MT_LAB

# 3. Comprobaciones
./scripts/verificar_catalogo.sh
./scripts/preflight_video.sh

# 4. Agente
opencode
# elegir el agente "nwa" y pedir, por ejemplo:
#   "mostrame el estado de mt-ansible"
#   "bloqueá 192.168.100.12 en mt-ansible"

# 5. Aprobación en otra terminal
python scripts/nwa_confirm.py <token>

# 6. Evidencia
python3 scripts/ver_log.py --ultimos 40
./scripts/exportar_sesion.sh
```
