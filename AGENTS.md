# Instrucciones para agentes de código

Antes de tocar nada, leé `CONTEXTO_AGENTE.txt` y `docs/implementacion.md`.

## Reglas del proyecto

- El nombre del proyecto es **NWA-MT**.
- El agente solo puede cambiar la red con las 5 herramientas del catálogo MCP.
  No agregues herramientas que ejecuten comandos arbitrarios.
- Las credenciales se leen de `LAB_PASS_MT_LAB`. Nunca las escribas en archivos.
- No modifiques `project-files/` (discos de GNS3) ni lo agregues al repo.
- El inventario usa el grupo `routers`; no vuelvas a `hosts: mikrotik`.
- `mt-sucursal` sale por `ether3` (10.0.12.1); `ether1` es solo gestión.
- El NAT se define solo con `out-interface`, como dice el informe.
- Los cambios de red son en dos fases: vista previa con token y aprobación
  externa con `scripts/nwa_confirm.py`. No las conviertas en una sola llamada.
- `changed` en los JSON es siempre booleano.

## Antes de dar algo por terminado

```bash
./scripts/verificar_catalogo.sh
```

Debe terminar con `0 fallos`. Lo que requiera el laboratorio se prueba con
`./scripts/probar_con_lab.sh` y no se puede validar sin GNS3 arriba.
