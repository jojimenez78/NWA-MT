# Registros de la sesión

Esta carpeta guarda la evidencia de la demo:

- `nwa-sesion.jsonl`: una línea por evento del MCP y de la aprobación
  (vista previa, aprobación, ejecución, lectura, error). Se genera con
  `scripts/catalogo_mcp.py` y `scripts/nwa_confirm.py`.
- `opencode-*.json`: exportación saneada de una sesión del agente, generada
  con `scripts/exportar_sesion.sh`.

Los archivos `*.jsonl` y `*.json` están en `.gitignore` para no subir
evidencia con datos del laboratorio por accidente. Se pueden compartir
manualmente o forzar su inclusión si el profesor los pide.

Ver el registro:

```bash
python3 scripts/ver_log.py --ultimos 40
```
