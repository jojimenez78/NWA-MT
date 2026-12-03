#!/usr/bin/env python3
"""ruta_default: configura la ruta por defecto de un router MikroTik.

Uso:
    python scripts/ruta_default.py --equipo mt-sucursal --gateway 10.0.12.1 [--check]

Reglas:
  - Solo agrega la ruta si NO existe una ruta por defecto.
  - Si ya existe con el mismo gateway, no cambia nada (changed=false).
  - Si ya existe con OTRO gateway, no la sobrescribe: devuelve estado "conflicto".

Salida: una sola línea JSON por stdout. Códigos: 0 ok, 2 parámetros/conflicto, 3 ejecución.
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from estado_router import (  # noqa: E402
    INVENTARIO_POR_DEFECTO,
    ErrorEjecucion,
    ErrorParametros,
    cargar_inventario,
    conectar,
    parse_terse,
    resolver_equipo,
)

COMENTARIO = "nwa-default"


def leer_rutas(conexion) -> list[dict]:
    salida = conexion.send_command(
        '/ip route print terse where dst-address="0.0.0.0/0" without-paging',
        read_timeout=30,
        cmd_verify=False,
    )
    return [
        fila for fila in parse_terse(salida)
        if fila.get("dst-address") == "0.0.0.0/0" and fila.get("gateway")
    ]


def normalizar_gateway(valor: str) -> str:
    return (valor or "").split("%")[0].strip()


def ejecutar(equipo: str, variables: dict, gateway: str,
             solo_verificar: bool) -> tuple[dict, int]:
    conexion = conectar(variables)
    try:
        rutas = leer_rutas(conexion)
        if rutas:
            actual = normalizar_gateway(rutas[0]["gateway"])
            if actual == gateway:
                return ({
                    "equipo": equipo,
                    "gateway": gateway,
                    "gateway_actual": actual,
                    "changed": False,
                    "verificado": True,
                    "estado": "sin_cambios",
                }, 0)
            return ({
                "equipo": equipo,
                "gateway": gateway,
                "gateway_actual": actual,
                "changed": False,
                "verificado": False,
                "estado": "conflicto",
                "motivo": (
                    "Ya existe una ruta por defecto con otro gateway. "
                    "No se sobrescribe: hay que quitarla explícitamente."
                ),
            }, 2)

        if solo_verificar:
            return ({
                "equipo": equipo,
                "gateway": gateway,
                "changed": False,
                "verificado": False,
                "estado": "faltante",
            }, 0)

        conexion.send_command(
            f'/ip route add dst-address=0.0.0.0/0 gateway={gateway} '
            f'comment="{COMENTARIO}"',
            read_timeout=30,
            cmd_verify=False,
        )

        rutas = leer_rutas(conexion)
        verificado = any(
            normalizar_gateway(fila["gateway"]) == gateway for fila in rutas
        )
        return ({
            "equipo": equipo,
            "gateway": gateway,
            "changed": True,
            "verificado": verificado,
            "estado": "configurado" if verificado else "no_verificado",
        }, 0 if verificado else 3)
    finally:
        try:
            conexion.disconnect()
        except Exception:
            pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Configura la ruta por defecto de un router MikroTik."
    )
    parser.add_argument("--equipo", required=True)
    parser.add_argument("--gateway", required=True)
    parser.add_argument("--inventario", default=str(INVENTARIO_POR_DEFECTO))
    parser.add_argument(
        "--check", action="store_true",
        help="Solo consulta; nunca modifica el router.",
    )
    args = parser.parse_args(argv)

    equipo = args.equipo
    try:
        try:
            ipaddress.IPv4Address(args.gateway)
        except ValueError as exc:
            raise ErrorParametros(
                f"El gateway '{args.gateway}' no es una IPv4 válida."
            ) from exc

        datos = cargar_inventario(Path(args.inventario))
        variables = resolver_equipo(datos, equipo)
        resultado, codigo = ejecutar(
            equipo, variables, args.gateway, args.check
        )
    except ErrorParametros as exc:
        print(json.dumps({"equipo": equipo, "error": str(exc)},
                         ensure_ascii=False))
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ErrorEjecucion as exc:
        print(json.dumps({"equipo": equipo, "error": str(exc)},
                         ensure_ascii=False))
        print(f"error: {exc}", file=sys.stderr)
        return 3
    except Exception as exc:
        print(json.dumps({"equipo": equipo, "error": str(exc)},
                         ensure_ascii=False))
        print(f"error inesperado: {exc}", file=sys.stderr)
        return 3

    print(json.dumps(resultado, ensure_ascii=False))
    return codigo


if __name__ == "__main__":
    sys.exit(main())
