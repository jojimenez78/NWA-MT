#!/usr/bin/env python3
"""estado_router: lectura del estado de un router MikroTik (catálogo NWA-MT).

Uso:
    python scripts/estado_router.py --equipo mt-ansible [--inventario RUTA]

Salida: una sola línea JSON por stdout (los errores van a stderr).
Códigos de salida: 0 ok, 2 error de parámetros, 3 error de ejecución.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
INVENTARIO_POR_DEFECTO = BASE / "scripts" / "inventario.yaml"

# Respaldo opcional para cuando el MCP lo arranca un servicio que no hereda el
# entorno del shell. La variable de entorno tiene prioridad. El archivo debe
# estar fuera del repositorio y con permisos 600 (como ~/.pgpass).
RUTA_PASSWORD = Path.home() / ".nwa" / "password"


def leer_password() -> str:
    valor = (os.environ.get("LAB_PASS_MT_LAB") or "").strip()
    if valor:
        return valor
    try:
        if RUTA_PASSWORD.is_file():
            return RUTA_PASSWORD.read_text(encoding="utf-8").strip()
    except OSError:
        pass
    return ""


class ErrorParametros(Exception):
    """Parámetro inválido: no se intenta conectar."""


class ErrorEjecucion(Exception):
    """Fallo al conectar o al ejecutar comandos."""


# --------------------------------------------------------------------------
# Inventario
# --------------------------------------------------------------------------
def cargar_inventario(ruta: Path) -> dict:
    try:
        import yaml
    except ImportError as exc:  # pragma: no cover
        raise ErrorEjecucion("Falta PyYAML: pip install pyyaml") from exc

    if not ruta.is_file():
        raise ErrorParametros(f"No existe el inventario: {ruta}")
    with ruta.open(encoding="utf-8") as fh:
        datos = yaml.safe_load(fh) or {}
    if "all" not in datos:
        raise ErrorParametros(f"El inventario no tiene la clave 'all': {ruta}")
    return datos


def hosts_routers(datos: dict) -> dict:
    return (
        datos.get("all", {})
        .get("children", {})
        .get("routers", {})
        .get("hosts", {})
        or {}
    )


def resolver_equipo(datos: dict, equipo: str) -> dict:
    hosts = hosts_routers(datos)
    if equipo not in hosts:
        disponibles = ", ".join(sorted(hosts)) or "(ninguno)"
        raise ErrorParametros(
            f"El equipo '{equipo}' no existe en el grupo 'routers'. "
            f"Disponibles: {disponibles}"
        )
    variables = dict(datos.get("all", {}).get("vars", {}) or {})
    variables.update(hosts[equipo] or {})
    if not variables.get("ansible_host"):
        raise ErrorParametros(f"El equipo '{equipo}' no tiene ansible_host.")
    return variables


# --------------------------------------------------------------------------
# Conexión
# --------------------------------------------------------------------------
def conectar(variables: dict):
    try:
        from netmiko import ConnectHandler
    except ImportError as exc:
        raise ErrorEjecucion(
            "Falta Netmiko. Usá el intérprete del proyecto: ../.venv/bin/python"
        ) from exc

    password = leer_password()
    if not password:
        raise ErrorEjecucion(
            "Falta la credencial. Exportá LAB_PASS_MT_LAB o creá "
            f"{RUTA_PASSWORD} con permisos 600 (nunca se guarda en el código)."
        )

    # El inventario agrega "+ct511w4098h" para Ansible (ancho de terminal).
    # Netmiko agrega ese mismo sufijo solo, así que se quita acá.
    usuario = str(variables.get("ansible_user", "admin")).split("+")[0]

    parametros = {
        "device_type": "mikrotik_routeros",
        "host": str(variables["ansible_host"]),
        "username": usuario,
        "password": password,
        "port": int(variables.get("ansible_port", 22)),
        "conn_timeout": 10,
        "auth_timeout": 15,
        "banner_timeout": 15,
        "fast_cli": False,
    }
    try:
        return ConnectHandler(**parametros)
    except Exception as exc:  # netmiko lanza excepciones variadas
        raise ErrorEjecucion(
            f"No se pudo conectar a {parametros['host']}:{parametros['port']} "
            f"como {parametros['username']}: {exc}"
        ) from exc


# --------------------------------------------------------------------------
# Parsers (funciones puras, probadas en scripts/test_parsers.py)
# --------------------------------------------------------------------------
def parse_terse(texto: str) -> list[dict]:
    """Convierte la salida de 'print terse' en una lista de diccionarios.

    RouterOS no siempre imprime el índice en todas las filas (por ejemplo,
    `/ip route print terse` solo lo pone en la primera). Por eso el índice es
    opcional y cada línea física se parsea como una entrada. Las líneas que no
    tienen ningún par clave=valor se descartan.

    Ejemplo de línea:
        0 R name=ether1 type=ether running=yes
    """
    filas: list[dict] = []
    for linea in (texto or "").splitlines():
        limpia = linea.strip()
        if not limpia or limpia.startswith("<"):
            continue

        coincidencia = re.match(r"^(\d+)\s+", limpia)
        indice = int(coincidencia.group(1)) if coincidencia else None
        resto = limpia[coincidencia.end():] if coincidencia else limpia

        banderas = ""
        # Las banderas son letras sueltas (R, As, DAc...) sin '='.
        while True:
            bandera = re.match(r"([A-Za-z]{1,4})(?:\s+|$)", resto)
            if not bandera:
                break
            banderas += bandera.group(1)
            resto = resto[bandera.end():]

        pares = {
            clave: valor.strip('"')
            for clave, valor in re.findall(r'([\w.-]+)=("[^"]*"|[^\s]*)', resto)
        }
        if indice is None and not pares:
            continue
        filas.append({"indice": indice, "flags": banderas, **pares})
    return filas


def parse_interfaces(texto: str) -> list[dict]:
    interfaces = []
    for fila in parse_terse(texto):
        nombre = fila.get("name")
        if not nombre:
            continue
        corriendo = (
            fila.get("running", "").lower() in ("yes", "true")
            or "R" in fila.get("flags", "")
        )
        interfaces.append({"name": nombre, "running": corriendo})
    return interfaces


def parse_direcciones(texto: str) -> list[str]:
    direcciones = []
    for fila in parse_terse(texto):
        direccion = fila.get("address")
        if direccion and "/" in direccion:
            direcciones.append(direccion)
    return direcciones


def parse_gateway(texto: str) -> str:
    for fila in parse_terse(texto):
        if fila.get("dst-address") != "0.0.0.0/0":
            continue
        gateway = fila.get("gateway")
        if gateway:
            return gateway.split("%")[0]
    return ""


def parse_campos_dos_puntos(texto: str) -> dict:
    """Parsea salidas tipo '/system identity print' (clave: valor)."""
    campos: dict[str, str] = {}
    for linea in (texto or "").splitlines():
        if ":" not in linea:
            continue
        clave, _, valor = linea.partition(":")
        campos[clave.strip()] = valor.strip()
    return campos


# --------------------------------------------------------------------------
# Lectura del equipo
# --------------------------------------------------------------------------
COMANDOS = {
    "identidad": "/system identity print",
    "recursos": "/system resource print",
    "interfaces": "/interface print terse without-paging",
    "direcciones": "/ip address print terse without-paging",
    "rutas": "/ip route print terse without-paging",
}


def leer_estado(variables: dict) -> dict:
    conexion = conectar(variables)
    try:
        salidas = {}
        for nombre, comando in COMANDOS.items():
            salidas[nombre] = conexion.send_command(
                comando, read_timeout=30, cmd_verify=False
            )
    finally:
        try:
            conexion.disconnect()
        except Exception:
            pass

    identidad = parse_campos_dos_puntos(salidas["identidad"])
    recursos = parse_campos_dos_puntos(salidas["recursos"])
    version = recursos.get("version", "")
    version = version.split()[0] if version else ""

    return {
        "hostname": identidad.get("name", ""),
        "version": version,
        "uptime": recursos.get("uptime", ""),
        "interfaces": parse_interfaces(salidas["interfaces"]),
        "direcciones": parse_direcciones(salidas["direcciones"]),
        "gateway": parse_gateway(salidas["rutas"]),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Estado de un router MikroTik.")
    parser.add_argument("--equipo", required=True, help="Nombre en el inventario")
    parser.add_argument("--inventario", default=str(INVENTARIO_POR_DEFECTO))
    args = parser.parse_args(argv)

    equipo = args.equipo
    try:
        datos = cargar_inventario(Path(args.inventario))
        variables = resolver_equipo(datos, equipo)
        resultado = leer_estado(variables)
        resultado = {"equipo": equipo, **resultado}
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
    except Exception as exc:  # red de seguridad
        print(json.dumps({"equipo": equipo, "error": str(exc)},
                         ensure_ascii=False))
        print(f"error inesperado: {exc}", file=sys.stderr)
        return 3

    print(json.dumps(resultado, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
