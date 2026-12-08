# Instrucciones para agentes de código

Antes de tocar nada, leé `CONTEXTO_AGENTE.txt` y `docs/implementacion.md`.

## Reglas del proyecto

- El nombre del proyecto es **NWA-MT**.
- El agente solo puede cambiar la red con las 5 herramientas del catálogo MCP.
  No agregues herramientas que ejecuten comandos arbitrarios.
- Las credenciales se leen de `LAB_PASS_MT_LAB`. Nunca las escribas en archivos.
- No modifiques `project-files/` (discos de GNS3) ni lo agregues al repo.
- El inventario usa el grupo `routers`; no vuelvas a `hosts: mikrotik`.
- El grupo `routers` usa `ansible_user: "admin+ct511w4098h"` para que RouterOS
  no parte los comandos largos. `estado_router.py` quita ese sufijo antes de
  pasarlo a Netmiko. No lo dupliques.
- `mt-sucursal` sale por `ether3` (10.0.12.1); `ether1` es solo gestión.
- El NAT se define solo con `out-interface`, como dice el informe.
- Las credenciales se resuelven con `LAB_PASS_MT_LAB` y, como respaldo,
  `~/.nwa/password` (600, fuera del repo). Nunca las escribas en el repo.
- Los cambios de red son en dos fases: vista previa con token y aprobación
  externa con `scripts/nwa_confirm.py`. No las conviertas en una sola llamada.
- `changed` en los JSON es siempre booleano.

## Antes de dar algo por terminado

```bash
./scripts/verificar_catalogo.sh
```

Debe terminar con `0 fallos`. Lo que requiera el laboratorio se prueba con
`./scripts/probar_con_lab.sh` y no se puede validar sin GNS3 arriba.

Para la demo del agente usá la TUI o `opencode run` normal. `opencode run
--standalone` tiene una carrera de arranque y el agente no ve las herramientas
MCP.

Antes de grabar, `./scripts/preflight_video.sh` debe terminar en
`LISTO PARA GRABAR`. Si cambiaste scripts del MCP, reiniciá el servicio con
`opencode service restart`: OpenCode reutiliza el proceso viejo y no carga el
logging nuevo.
