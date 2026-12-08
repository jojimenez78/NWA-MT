#!/usr/bin/env python3
"""Prueba offline del servidor MCP y del flujo de aprobación (sin laboratorio).

Verifica:
  - initialize y tools/list con las 5 herramientas.
  - validación de equipo e IP.
  - vista previa de un cambio (no ejecuta).
  - rechazo si el operador no aprobó.
  - aceptación cuando nwa_confirm creó la aprobación.

Uso: ../.venv/bin/python scripts/test_mcp_offline.py
"""

from __future__ import annotations

import atexit
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
SCRIPT = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT))

# La suite no debe contaminar logs/nwa-sesion.jsonl (evidencia real de la demo).
_LOG_PRUEBA = Path(tempfile.gettempdir()) / "nwa-test-offline.jsonl"
_LOG_PRUEBA.unlink(missing_ok=True)
os.environ["NWA_LOG"] = str(_LOG_PRUEBA)
atexit.register(lambda: _LOG_PRUEBA.unlink(missing_ok=True))

import catalogo_mcp  # noqa: E402

ESPERADAS = {
    "estado_router",
    "auditar_firewall",
    "ruta_default",
    "bloquear_internet",
    "preparar_lan",
}
fallos: list[str] = []


def comprobar(condicion: bool, mensaje: str) -> None:
    if condicion:
        print(f"  ok   {mensaje}")
    else:
        print(f"  FAIL {mensaje}")
        fallos.append(mensaje)


def rpc(proceso, peticion: dict) -> dict:
    proceso.stdin.write(json.dumps(peticion) + "\n")
    proceso.stdin.flush()
    return json.loads(proceso.stdout.readline())


def main() -> int:
    proceso = subprocess.Popen(
        [sys.executable, str(SCRIPT / "catalogo_mcp.py")],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        init = rpc(proceso, {
            "jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2025-11-25"},
        })
        comprobar("result" in init, "initialize responde")

        listado = rpc(proceso, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        nombres = {t["name"] for t in listado["result"]["tools"]}
        comprobar(nombres == ESPERADAS,
                  f"las 5 herramientas están ({sorted(nombres)})")

        malo = rpc(proceso, {
            "jsonrpc": "2.0", "id": 3, "method": "tools/call",
            "params": {"name": "estado_router",
                       "arguments": {"equipo": "no-existe"}},
        })
        comprobar(malo["result"]["isError"] is True,
                  "equipo inexistente se rechaza")

        ip_mala = rpc(proceso, {
            "jsonrpc": "2.0", "id": 4, "method": "tools/call",
            "params": {"name": "bloquear_internet",
                       "arguments": {"equipo": "mt-ansible",
                                     "ip": "8.8.8.8",
                                     "accion": "bloquear"}},
        })
        comprobar(ip_mala["result"]["isError"] is True,
                  "IP fuera de la LAN se rechaza")

        preview = rpc(proceso, {
            "jsonrpc": "2.0", "id": 5, "method": "tools/call",
            "params": {"name": "preparar_lan",
                       "arguments": {"equipo": "mt-ansible"}},
        })
        datos = json.loads(preview["result"]["content"][0]["text"])
        token = datos.get("token", "")
        comprobar(datos.get("estado") == "pendiente_confirmacion",
                  "la vista previa no ejecuta y devuelve token")
        comprobar(len(token) == 32, "el token tiene formato válido")

        sin_aprobar = rpc(proceso, {
            "jsonrpc": "2.0", "id": 6, "method": "tools/call",
            "params": {"name": "preparar_lan",
                       "arguments": {"equipo": "mt-ansible", "token": token}},
        })
        comprobar(sin_aprobar["result"]["isError"] is True,
                  "sin aprobación del operador se rechaza")

        aprobacion = subprocess.run(
            [sys.executable, str(SCRIPT / "nwa_confirm.py"), token, "--si"],
            capture_output=True, text=True,
        )
        comprobar(aprobacion.returncode == 0,
                  "nwa_confirm crea la aprobación")

        try:
            catalogo_mcp.consumir_aprobacion(token, "preparar_lan")
            comprobar(True, "la aprobación válida se consume una sola vez")
        except catalogo_mcp.ErrorCatalogo as exc:
            comprobar(False, f"la aprobación válida falló: {exc}")

        try:
            catalogo_mcp.consumir_aprobacion(token, "preparar_lan")
            comprobar(False, "el token reutilizado debería fallar")
        except catalogo_mcp.ErrorCatalogo:
            comprobar(True, "el token no se puede reutilizar")
    finally:
        proceso.stdin.close()
        proceso.wait(timeout=10)
        # Limpieza de archivos de la prueba
        for carpeta in (catalogo_mcp.PENDIENTES, catalogo_mcp.APROBACIONES):
            for ruta in carpeta.glob("*.json"):
                datos = None
                try:
                    datos = json.loads(ruta.read_text(encoding="utf-8"))
                except Exception:
                    pass
                if datos and datos.get("tool") == "preparar_lan":
                    ruta.unlink(missing_ok=True)

    print()
    if fallos:
        print(f"FALLARON {len(fallos)} comprobaciones")
        return 1
    print("Todas las comprobaciones offline pasaron")
    return 0


if __name__ == "__main__":
    sys.exit(main())
