#!/usr/bin/env python3
"""nwa_confirm: aprobación humana fuera del modelo (requisito R5 de NWA-MT).

El agente NUNCA puede aprobar un cambio: cuando una herramienta de cambio se
invoca sin token, el servidor MCP devuelve un token y deja el cambio pendiente.
El operador debe ejecutar este script en SU terminal para crear el archivo de
aprobación que el servidor MCP exige antes de ejecutar.

Uso:
    python scripts/nwa_confirm.py <token>          # pide confirmación interactiva
    python scripts/nwa_confirm.py <token> --si     # solo pruebas automatizadas
    python scripts/nwa_confirm.py --listar          # cambios pendientes
    python scripts/nwa_confirm.py <token> --revocar # elimina una aprobación
"""

from __future__ import annotations

import argparse
import getpass
import json
import re
import sys
import time
from pathlib import Path

import nwa_log

NWA_HOME = Path.home() / ".nwa"
PENDIENTES = NWA_HOME / "pending"
APROBACIONES = NWA_HOME / "approvals"
PATRON_TOKEN = re.compile(r"^[0-9a-f]{32}$")


def leer_json(ruta: Path) -> dict | None:
    try:
        with ruta.open(encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError):
        return None


def operador() -> str:
    try:
        return getpass.getuser()
    except Exception:
        return "desconocido"


def listar_pendientes() -> int:
    if not PENDIENTES.is_dir():
        print("No hay cambios pendientes.")
        return 0
    pendientes = sorted(PENDIENTES.glob("*.json"))
    if not pendientes:
        print("No hay cambios pendientes.")
        return 0
    for ruta in pendientes:
        datos = leer_json(ruta)
        if not datos:
            continue
        edad = int(time.time() - datos.get("creado", 0))
        print(f"- token: {datos.get('token')}")
        print(f"  herramienta: {datos.get('tool')}")
        print(f"  parámetros: {json.dumps(datos.get('args', {}), ensure_ascii=False)}")
        print(f"  comando: {datos.get('comando')}")
        print(f"  pendiente desde hace {edad} s")
    return 0


def aprobar(token: str, asumir_si: bool) -> int:
    if not PATRON_TOKEN.match(token):
        print("Token inválido: se esperaban 32 caracteres hexadecimales.",
              file=sys.stderr)
        return 2

    ruta_pendiente = PENDIENTES / f"{token}.json"
    datos = leer_json(ruta_pendiente)
    if not datos:
        print(f"No existe un cambio pendiente con el token {token}.",
              file=sys.stderr)
        return 2

    print("Cambio solicitado por el agente:")
    print(f"  herramienta: {datos.get('tool')}")
    print(f"  parámetros:  {json.dumps(datos.get('args', {}), ensure_ascii=False)}")
    print(f"  comando:     {datos.get('comando')}")
    print()

    if not asumir_si:
        try:
            respuesta = input("¿Aprobar este cambio? [s/N]: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\nCancelado.")
            return 1
        if respuesta not in ("s", "si", "sí", "y", "yes"):
            nwa_log.registrar(
                "rechazo",
                herramienta=datos.get("tool"),
                parametros=datos.get("args"),
                token=token,
                operador=operador(),
                comando=datos.get("comando"),
            )
            print("Cambio NO aprobado. El archivo de aprobación no se creó.")
            return 1

    APROBACIONES.mkdir(parents=True, exist_ok=True)
    destino = APROBACIONES / f"{token}.json"
    with destino.open("w", encoding="utf-8") as fh:
        json.dump({
            "token": token,
            "tool": datos.get("tool"),
            "aprobado": time.time(),
        }, fh)
    nwa_log.registrar(
        "aprobacion",
        herramienta=datos.get("tool"),
        parametros=datos.get("args"),
        token=token,
        operador=operador(),
        comando=datos.get("comando"),
    )
    print(f"Aprobado. El agente puede ejecutar el cambio (token {token}).")
    print("La aprobación vence en 180 segundos y se consume al ejecutarse.")
    return 0


def revocar(token: str) -> int:
    if not PATRON_TOKEN.match(token):
        print("Token inválido.", file=sys.stderr)
        return 2
    datos = leer_json(PENDIENTES / f"{token}.json") or {}
    eliminado = False
    for carpeta in (APROBACIONES, PENDIENTES):
        ruta = carpeta / f"{token}.json"
        if ruta.is_file():
            ruta.unlink()
            eliminado = True
    if eliminado:
        nwa_log.registrar(
            "revocacion",
            herramienta=datos.get("tool"),
            parametros=datos.get("args"),
            token=token,
            operador=operador(),
        )
    print("Aprobación revocada." if eliminado else "No había nada que revocar.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Aprueba o revoca un cambio pendiente del agente NWA-MT."
    )
    parser.add_argument("token", nargs="?", help="Token devuelto por el agente")
    parser.add_argument("--si", dest="asumir_si", action="store_true",
                        help="Aprueba sin preguntar (solo pruebas automatizadas).")
    parser.add_argument("--listar", action="store_true",
                        help="Muestra los cambios pendientes.")
    parser.add_argument("--revocar", action="store_true",
                        help="Elimina la aprobación y el pendiente.")
    args = parser.parse_args(argv)

    if args.listar:
        return listar_pendientes()
    if not args.token:
        parser.print_help()
        return 2
    if args.revocar:
        return revocar(args.token)
    return aprobar(args.token, args.asumir_si)


if __name__ == "__main__":
    sys.exit(main())
