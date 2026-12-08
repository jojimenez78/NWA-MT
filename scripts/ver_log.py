#!/usr/bin/env python3
"""ver_log: visor legible del registro de la sesión NWA-MT.

Uso:
    python3 scripts/ver_log.py
    python3 scripts/ver_log.py --ultimos 30
    python3 scripts/ver_log.py --evento ejecucion
    python3 scripts/ver_log.py --herramienta bloquear_internet
    python3 scripts/ver_log.py --json

Lee `logs/nwa-sesion.jsonl` (o la ruta de la variable NWA_LOG) y muestra una
línea de tiempo compacta: vista previa, aprobación, ejecución y verificación.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import nwa_log

ETIQUETAS = {
    "preview": "VISTA PREVIA",
    "aprobacion": "APROBADO",
    "rechazo": "RECHAZADO",
    "revocacion": "REVOCADO",
    "consumo_aprobacion": "TOKEN CONSUMIDO",
    "ejecucion": "EJECUTADO",
    "lectura": "LECTURA",
    "error": "ERROR",
}


def cargar(ruta: Path) -> list[dict]:
    registros: list[dict] = []
    if not ruta.is_file():
        return registros
    for linea in ruta.read_text(encoding="utf-8", errors="replace").splitlines():
        linea = linea.strip()
        if not linea:
            continue
        try:
            registros.append(json.loads(linea))
        except json.JSONDecodeError:
            continue
    return registros


def formatear(registro: dict) -> str:
    ts = str(registro.get("ts", ""))[:19].replace("T", " ")
    evento = ETIQUETAS.get(
        str(registro.get("evento", "")), str(registro.get("evento", ""))
    )
    herramienta = registro.get("herramienta", "")
    partes = [f"[{ts}] {evento:<16} {herramienta}"]

    parametros = registro.get("parametros")
    if parametros:
        partes.append("  " + json.dumps(parametros, ensure_ascii=False))
    if registro.get("token"):
        partes.append(
            f"  token={registro['token']} "
            f"hash={registro.get('token_hash', '')}"
        )
    if registro.get("operador"):
        partes.append(f"  operador={registro['operador']}")
    if registro.get("comando"):
        partes.append(f"  comando: {registro['comando']}")
    if registro.get("changed") is not None:
        linea = f"  changed={str(registro['changed']).lower()}"
        if registro.get("verificado") is not None:
            linea += f" verificado={str(registro['verificado']).lower()}"
        partes.append(linea)
    if registro.get("resultado"):
        resultado = json.dumps(registro["resultado"], ensure_ascii=False)
        if len(resultado) > 600:
            resultado = resultado[:600] + "…"
        partes.append(f"  resultado: {resultado}")
    if registro.get("motivo"):
        partes.append(f"  motivo: {registro['motivo']}")
    if registro.get("duracion_ms") is not None:
        partes.append(f"  duración: {registro['duracion_ms']} ms")
    if registro.get("stdout"):
        ultima = registro["stdout"].strip().splitlines()[-1:]
        if ultima:
            partes.append(f"  stdout: {ultima[0][:200]}")
    if registro.get("stderr"):
        ultima = registro["stderr"].strip().splitlines()[-1:]
        if ultima:
            partes.append(f"  stderr: {ultima[0][:200]}")
    return "\n".join(partes)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Muestra el registro de la sesión NWA-MT."
    )
    parser.add_argument("--archivo", default=None,
                        help="Ruta del JSONL (por defecto logs/nwa-sesion.jsonl).")
    parser.add_argument("--ultimos", type=int, default=0,
                        help="Mostrar solo los últimos N eventos.")
    parser.add_argument("--evento", default=None,
                        help="Filtrar por evento: preview, aprobacion, ejecucion...")
    parser.add_argument("--herramienta", default=None,
                        help="Filtrar por herramienta.")
    parser.add_argument("--json", action="store_true", dest="como_json",
                        help="Imprimir el JSON crudo, una línea por evento.")
    args = parser.parse_args(argv)

    ruta = Path(args.archivo) if args.archivo else nwa_log.ruta_log()
    if not ruta.is_file():
        print(f"No existe el registro: {ruta}", file=sys.stderr)
        print("Hacé una llamada al agente o al MCP para generarlo.", file=sys.stderr)
        return 1

    registros = cargar(ruta)
    if args.evento:
        registros = [r for r in registros if r.get("evento") == args.evento]
    if args.herramienta:
        registros = [r for r in registros if r.get("herramienta") == args.herramienta]
    if args.ultimos > 0:
        registros = registros[-args.ultimos:]

    if not registros:
        print("No hay eventos que coincidan con el filtro.")
        return 0

    for registro in registros:
        if args.como_json:
            print(json.dumps(registro, ensure_ascii=False))
        else:
            print(formatear(registro))
            print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
