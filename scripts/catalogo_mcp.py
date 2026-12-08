#!/usr/bin/env python3
"""catalogo_mcp: servidor MCP local del catálogo NWA-MT.

Expone exactamente cinco herramientas al agente:
  - estado_router      (lectura)
  - auditar_firewall   (lectura)
  - ruta_default       (cambio, dos fases)
  - bloquear_internet  (cambio, dos fases)
  - preparar_lan       (cambio, dos fases)

Las herramientas de cambio NO se ejecutan en la primera llamada: devuelven un
token y el comando exacto. El operador debe aprobar con
`python scripts/nwa_confirm.py <token>` en su propia terminal. Sin ese archivo
de aprobación el servidor rechaza la ejecución. Esto implementa R5 sin depender
de que el modelo "prometa" pedir permiso.

Transporte: MCP stdio (JSON-RPC por líneas). Sin dependencias externas.
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

import estado_router
import nwa_log

BASE = Path(__file__).resolve().parent.parent
INVENTARIO = BASE / "scripts" / "inventario.yaml"
PLAYBOOKS = BASE / "playbooks"

NWA_HOME = Path.home() / ".nwa"
PENDIENTES = NWA_HOME / "pending"
APROBACIONES = NWA_HOME / "approvals"

TTL_PENDIENTE = 600     # segundos para aprobar desde que se pidió
TTL_APROBACION = 180    # segundos de validez de la aprobación

PATRON_TOKEN = re.compile(r"^[0-9a-f]{32}$")
PATRON_IPV4 = re.compile(r"^\d{1,3}(\.\d{1,3}){3}$")

HERRAMIENTAS_CAMBIO = {"ruta_default", "bloquear_internet", "preparar_lan"}

# Último subproceso ejecutado por una herramienta. Se usa para guardar las
# últimas líneas de stdout/stderr en el registro de la sesión.
ULTIMO_PROCESO: subprocess.CompletedProcess | None = None


class ErrorCatalogo(Exception):
    """Error de validación o de ejecución controlado."""


# --------------------------------------------------------------------------
# Inventario
# --------------------------------------------------------------------------
def leer_inventario() -> dict:
    try:
        import yaml
    except ImportError as exc:  # pragma: no cover
        raise ErrorCatalogo("Falta PyYAML en el intérprete del servidor MCP.") from exc

    if not INVENTARIO.is_file():
        raise ErrorCatalogo(f"No existe el inventario: {INVENTARIO}")
    with INVENTARIO.open(encoding="utf-8") as fh:
        datos = yaml.safe_load(fh) or {}
    return datos


def variables_equipo(equipo: str) -> dict:
    datos = leer_inventario()
    hosts = (
        datos.get("all", {})
        .get("children", {})
        .get("routers", {})
        .get("hosts", {})
        or {}
    )
    if equipo not in hosts:
        disponibles = ", ".join(sorted(hosts)) or "(ninguno)"
        raise ErrorCatalogo(
            f"El equipo '{equipo}' no existe en el grupo 'routers'. "
            f"Disponibles: {disponibles}"
        )
    variables = dict(datos.get("all", {}).get("vars", {}) or {})
    variables.update(hosts[equipo] or {})
    return variables


def validar_ip_en_lan(equipo: str, ip: str) -> None:
    if not PATRON_IPV4.match(ip or ""):
        raise ErrorCatalogo(f"'{ip}' no es una IPv4 válida.")
    variables = variables_equipo(equipo)
    red = variables.get("lan_red")
    if not red:
        raise ErrorCatalogo(f"El equipo '{equipo}' no define lan_red.")
    try:
        direccion = ipaddress.ip_address(ip)
        network = ipaddress.ip_network(red, strict=False)
    except ValueError as exc:
        raise ErrorCatalogo(f"Red o IP inválida: {exc}") from exc
    if direccion not in network:
        raise ErrorCatalogo(
            f"La IP {ip} no pertenece a la LAN de {equipo} ({red})."
        )


def validar_gateway(gateway: str) -> None:
    try:
        ipaddress.IPv4Address(gateway)
    except ValueError as exc:
        raise ErrorCatalogo(f"El gateway '{gateway}' no es una IPv4 válida.") from exc


# --------------------------------------------------------------------------
# Ejecución
# --------------------------------------------------------------------------
def entorno() -> dict:
    env = dict(os.environ)
    # El MCP puede haber sido arrancado por un servicio que no hereda el
    # entorno del shell; se resuelve la credencial y se inyecta a los
    # subprocesos (scripts Python y ansible-playbook).
    password = estado_router.leer_password()
    if password:
        env["LAB_PASS_MT_LAB"] = password
    env.setdefault("ANSIBLE_HOST_KEY_CHECKING", "False")
    env.setdefault("ANSIBLE_FORCE_COLOR", "0")
    env.setdefault("ANSIBLE_STDOUT_CALLBACK", "default")
    return env


def ejecutar(comando: list[str], timeout: int = 240) -> subprocess.CompletedProcess:
    global ULTIMO_PROCESO
    ULTIMO_PROCESO = None
    try:
        ULTIMO_PROCESO = subprocess.run(
            comando,
            cwd=str(BASE),
            env=entorno(),
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return ULTIMO_PROCESO
    except FileNotFoundError as exc:
        raise ErrorCatalogo(f"No se encontró el ejecutable: {comando[0]}") from exc
    except subprocess.TimeoutExpired as exc:
        raise ErrorCatalogo(
            f"El comando excedió {timeout} s: {' '.join(comando)}"
        ) from exc


def _limpiar_salida(texto: str) -> str:
    """Quita la contraseña de la salida antes de guardarla en el log."""
    password = estado_router.leer_password()
    if password:
        texto = texto.replace(password, "***")
    return texto


def ejecutar_script(nombre: str, argumentos: list[str]) -> dict:
    comando = [sys.executable, str(BASE / "scripts" / nombre), *argumentos]
    proceso = ejecutar(comando)
    salida = (proceso.stdout or "").strip().splitlines()
    if not salida:
        raise ErrorCatalogo(
            f"{nombre} no devolvió JSON. stderr: "
            f"{(proceso.stderr or '').strip()[:800]}"
        )
    try:
        return json.loads(salida[-1])
    except json.JSONDecodeError as exc:
        raise ErrorCatalogo(
            f"{nombre} devolvió una salida inválida: {salida[-1][:400]}"
        ) from exc


def ejecutar_playbook(archivo: str, equipo: str,
                      extra_vars: dict | None = None) -> dict:
    with tempfile.NamedTemporaryFile(
        prefix="nwa-", suffix=".json", delete=False
    ) as tmp:
        ruta_salida = Path(tmp.name)

    comando = [
        "ansible-playbook",
        "-i", str(INVENTARIO),
        str(PLAYBOOKS / archivo),
        "-l", equipo,
        "-e", f"nwa_salida={ruta_salida}",
    ]
    for clave, valor in (extra_vars or {}).items():
        comando += ["-e", f"{clave}={valor}"]

    try:
        proceso = ejecutar(comando)
        if not ruta_salida.is_file():
            raise ErrorCatalogo(
                f"El playbook {archivo} no generó el resultado esperado. "
                f"stderr: {(proceso.stderr or '').strip()[:800]}"
            )
        with ruta_salida.open(encoding="utf-8") as fh:
            return json.load(fh)
    finally:
        ruta_salida.unlink(missing_ok=True)


# --------------------------------------------------------------------------
# Confirmación en dos fases (R5)
# --------------------------------------------------------------------------
def crear_pendiente(tool: str, args: dict, comando: str) -> dict:
    PENDIENTES.mkdir(parents=True, exist_ok=True)
    token = uuid.uuid4().hex
    datos = {
        "token": token,
        "tool": tool,
        "args": args,
        "comando": comando,
        "creado": time.time(),
    }
    with (PENDIENTES / f"{token}.json").open("w", encoding="utf-8") as fh:
        json.dump(datos, fh, ensure_ascii=False)
    nwa_log.registrar(
        "preview",
        herramienta=tool,
        parametros=args,
        comando=comando,
        token=token,
    )
    return {
        "estado": "pendiente_confirmacion",
        "token": token,
        "herramienta": tool,
        "parametros": args,
        "comando_exacto": comando,
        "instruccion_operador": f"python scripts/nwa_confirm.py {token}",
        "expira_en_segundos": TTL_PENDIENTE,
        "nota": (
            "No se ejecutó nada. El operador debe aprobar en su terminal; "
            "el agente no puede crear la aprobación."
        ),
    }


def consumir_aprobacion(token: str, tool: str) -> None:
    if not PATRON_TOKEN.match(token or ""):
        raise ErrorCatalogo("Token de aprobación inválido.")
    ruta_pendiente = PENDIENTES / f"{token}.json"
    ruta_aprobacion = APROBACIONES / f"{token}.json"
    try:
        with ruta_pendiente.open(encoding="utf-8") as fh:
            pendiente = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        raise ErrorCatalogo("El token no existe o ya fue consumido.") from exc

    if pendiente.get("tool") != tool:
        raise ErrorCatalogo("El token pertenece a otra herramienta.")
    if time.time() - pendiente.get("creado", 0) > TTL_PENDIENTE:
        ruta_pendiente.unlink(missing_ok=True)
        raise ErrorCatalogo("El token expiró; volvé a pedir la vista previa.")

    try:
        with ruta_aprobacion.open(encoding="utf-8") as fh:
            aprobacion = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        raise ErrorCatalogo(
            "Falta la aprobación del operador. Pedile que ejecute: "
            f"python scripts/nwa_confirm.py {token}"
        ) from exc

    if time.time() - aprobacion.get("aprobado", 0) > TTL_APROBACION:
        ruta_aprobacion.unlink(missing_ok=True)
        raise ErrorCatalogo("La aprobación expiró; pedila de nuevo.")
    if aprobacion.get("tool") != tool:
        raise ErrorCatalogo("La aprobación no corresponde a esta herramienta.")

    ruta_aprobacion.unlink(missing_ok=True)
    ruta_pendiente.unlink(missing_ok=True)
    nwa_log.registrar(
        "consumo_aprobacion",
        herramienta=tool,
        token=token,
    )


# --------------------------------------------------------------------------
# Herramientas
# --------------------------------------------------------------------------
def tool_estado_router(args: dict) -> dict:
    equipo = str(args.get("equipo", "")).strip()
    variables_equipo(equipo)  # valida existencia
    return ejecutar_script("estado_router.py", ["--equipo", equipo])


def tool_auditar_firewall(args: dict) -> dict:
    equipo = str(args.get("equipo", "")).strip()
    variables_equipo(equipo)
    return ejecutar_playbook("03_auditar_firewall.yml", equipo)


def tool_preparar_lan(args: dict) -> dict:
    equipo = str(args.get("equipo", "")).strip()
    variables_equipo(equipo)
    comando = (
        f"ansible-playbook playbooks/01_preparar_lan.yml "
        f"-i scripts/inventario.yaml -l {equipo}"
    )
    token = str(args.get("token", "") or "")
    if not token:
        return crear_pendiente("preparar_lan", {"equipo": equipo}, comando)
    consumir_aprobacion(token, "preparar_lan")
    resultado = ejecutar_playbook("01_preparar_lan.yml", equipo)
    return {"estado": "ejecutado", **resultado}


def tool_bloquear_internet(args: dict) -> dict:
    equipo = str(args.get("equipo", "")).strip()
    ip = str(args.get("ip", "")).strip()
    accion = str(args.get("accion", "")).strip()
    if accion not in ("bloquear", "permitir"):
        raise ErrorCatalogo("accion debe ser 'bloquear' o 'permitir'.")
    variables_equipo(equipo)
    validar_ip_en_lan(equipo, ip)
    comando = (
        f"ansible-playbook playbooks/02_acceso_internet.yml "
        f"-i scripts/inventario.yaml -l {equipo} -e pc={ip} -e accion={accion}"
    )
    token = str(args.get("token", "") or "")
    if not token:
        return crear_pendiente(
            "bloquear_internet",
            {"equipo": equipo, "ip": ip, "accion": accion},
            comando,
        )
    consumir_aprobacion(token, "bloquear_internet")
    resultado = ejecutar_playbook(
        "02_acceso_internet.yml", equipo, {"pc": ip, "accion": accion}
    )
    return {"estado": "ejecutado", **resultado}


def tool_ruta_default(args: dict) -> dict:
    equipo = str(args.get("equipo", "")).strip()
    gateway = str(args.get("gateway", "")).strip()
    variables_equipo(equipo)
    validar_gateway(gateway)
    comando = (
        f"python scripts/ruta_default.py --equipo {equipo} --gateway {gateway}"
    )
    token = str(args.get("token", "") or "")
    if not token:
        return crear_pendiente(
            "ruta_default",
            {"equipo": equipo, "gateway": gateway},
            comando,
        )
    consumir_aprobacion(token, "ruta_default")
    resultado = ejecutar_script(
        "ruta_default.py", ["--equipo", equipo, "--gateway", gateway]
    )
    return {"estado": "ejecutado", **resultado}


HERRAMIENTAS = {
    "estado_router": {
        "descripcion": (
            "Devuelve nombre, versión, uptime, interfaces con su estado, "
            "direcciones IP y ruta por defecto de un router MikroTik. "
            "Es de solo lectura."
        ),
        "esquema": {
            "type": "object",
            "properties": {
                "equipo": {
                    "type": "string",
                    "description": "Nombre del equipo en el inventario, por ejemplo mt-ansible.",
                }
            },
            "required": ["equipo"],
            "additionalProperties": False,
        },
        "funcion": tool_estado_router,
    },
    "auditar_firewall": {
        "descripcion": (
            "Lista las reglas de filtro y de NAT de un router e indica qué IPs "
            "tienen bloqueado el acceso a Internet. Es de solo lectura."
        ),
        "esquema": {
            "type": "object",
            "properties": {
                "equipo": {
                    "type": "string",
                    "description": "Nombre del equipo en el inventario.",
                }
            },
            "required": ["equipo"],
            "additionalProperties": False,
        },
        "funcion": tool_auditar_firewall,
    },
    "ruta_default": {
        "descripcion": (
            "Configura la ruta por defecto (0.0.0.0/0) hacia el gateway "
            "indicado, solo si no existe ya. Es un cambio: la primera llamada "
            "devuelve una vista previa y un token; el operador debe aprobar con "
            "scripts/nwa_confirm.py y luego se repite la llamada con el token."
        ),
        "esquema": {
            "type": "object",
            "properties": {
                "equipo": {"type": "string"},
                "gateway": {
                    "type": "string",
                    "description": "IPv4 del gateway, por ejemplo 10.0.12.1.",
                },
                "token": {
                    "type": "string",
                    "description": "Token de aprobación devuelto por la vista previa.",
                },
            },
            "required": ["equipo", "gateway"],
            "additionalProperties": False,
        },
        "funcion": tool_ruta_default,
    },
    "bloquear_internet": {
        "descripcion": (
            "Deniega o permite el acceso a Internet de una IP de la LAN. "
            "Es un cambio en dos fases: vista previa con token y aprobación "
            "externa del operador."
        ),
        "esquema": {
            "type": "object",
            "properties": {
                "equipo": {"type": "string"},
                "ip": {
                    "type": "string",
                    "description": "IPv4 que pertenece a la LAN del equipo.",
                },
                "accion": {
                    "type": "string",
                    "enum": ["bloquear", "permitir"],
                },
                "token": {
                    "type": "string",
                    "description": "Token de aprobación devuelto por la vista previa.",
                },
            },
            "required": ["equipo", "ip", "accion"],
            "additionalProperties": False,
        },
        "funcion": tool_bloquear_internet,
    },
    "preparar_lan": {
        "descripcion": (
            "Asigna la IP de gateway a la LAN y crea el NAT masquerade usando "
            "lan_gw, lan_red y wan_if del inventario. Es un cambio en dos fases."
        ),
        "esquema": {
            "type": "object",
            "properties": {
                "equipo": {"type": "string"},
                "token": {
                    "type": "string",
                    "description": "Token de aprobación devuelto por la vista previa.",
                },
            },
            "required": ["equipo"],
            "additionalProperties": False,
        },
        "funcion": tool_preparar_lan,
    },
}


# --------------------------------------------------------------------------
# Protocolo MCP (stdio)
# --------------------------------------------------------------------------
def responder(peticion: dict) -> dict | None:
    metodo = peticion.get("method")
    ident = peticion.get("id")
    params = peticion.get("params") or {}

    if metodo == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": ident,
            "result": {
                "protocolVersion": params.get("protocolVersion") or "2025-11-25",
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "nwa-tools", "version": "1.0.0"},
            },
        }

    if metodo in ("notifications/initialized", "initialized"):
        return None

    if metodo == "ping":
        return {"jsonrpc": "2.0", "id": ident, "result": {}}

    if metodo == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": ident,
            "result": {
                "tools": [
                    {
                        "name": nombre,
                        "description": datos["descripcion"],
                        "inputSchema": datos["esquema"],
                    }
                    for nombre, datos in HERRAMIENTAS.items()
                ]
            },
        }

    if metodo == "resources/list":
        return {"jsonrpc": "2.0", "id": ident,
                "result": {"resources": []}}

    if metodo == "prompts/list":
        return {"jsonrpc": "2.0", "id": ident, "result": {"prompts": []}}

    if metodo == "tools/call":
        nombre = params.get("name")
        argumentos = params.get("arguments") or {}
        if nombre not in HERRAMIENTAS:
            nwa_log.registrar(
                "error",
                herramienta=str(nombre),
                parametros=argumentos,
                motivo=f"Herramienta desconocida: {nombre}",
            )
            return error(ident, -32602, f"Herramienta desconocida: {nombre}")
        inicio = time.monotonic()
        try:
            resultado = HERRAMIENTAS[nombre]["funcion"](argumentos)
            duracion = int((time.monotonic() - inicio) * 1000)
            if resultado.get("estado") != "pendiente_confirmacion":
                fase = (
                    "ejecucion"
                    if nombre in HERRAMIENTAS_CAMBIO and argumentos.get("token")
                    else "lectura"
                )
                proceso = ULTIMO_PROCESO
                nwa_log.registrar(
                    fase,
                    herramienta=nombre,
                    parametros=argumentos,
                    resultado=resultado,
                    changed=resultado.get("changed"),
                    verificado=resultado.get("verificado"),
                    duracion_ms=duracion,
                    stdout=_limpiar_salida(
                        (proceso.stdout or "") if proceso else ""
                    ),
                    stderr=_limpiar_salida(
                        (proceso.stderr or "") if proceso else ""
                    ),
                )
            return {
                "jsonrpc": "2.0",
                "id": ident,
                "result": {
                    "content": [{
                        "type": "text",
                        "text": json.dumps(resultado, ensure_ascii=False),
                    }],
                    "isError": False,
                },
            }
        except (ErrorCatalogo, ValueError) as exc:
            nwa_log.registrar(
                "error",
                herramienta=nombre,
                parametros=argumentos,
                motivo=str(exc),
                duracion_ms=int((time.monotonic() - inicio) * 1000),
            )
            return {
                "jsonrpc": "2.0",
                "id": ident,
                "result": {
                    "content": [{
                        "type": "text",
                        "text": json.dumps(
                            {"estado": "error", "motivo": str(exc)},
                            ensure_ascii=False,
                        ),
                    }],
                    "isError": True,
                },
            }
        except Exception as exc:  # nunca tumbar el servidor por una llamada
            nwa_log.registrar(
                "error",
                herramienta=nombre,
                parametros=argumentos,
                motivo=f"Error inesperado: {exc}",
                duracion_ms=int((time.monotonic() - inicio) * 1000),
            )
            return {
                "jsonrpc": "2.0",
                "id": ident,
                "result": {
                    "content": [{
                        "type": "text",
                        "text": json.dumps(
                            {"estado": "error", "motivo": f"Error inesperado: {exc}"},
                            ensure_ascii=False,
                        ),
                    }],
                    "isError": True,
                },
            }

    return error(ident, -32601, f"Método no soportado: {metodo}")


def error(ident, codigo: int, mensaje: str) -> dict:
    return {
        "jsonrpc": "2.0",
        "id": ident,
        "error": {"code": codigo, "message": mensaje},
    }


def leer_mensaje(stream) -> dict | None:
    """Lee un mensaje MCP: JSON por línea o con cabecera Content-Length."""
    while True:
        linea = stream.readline()
        if not linea:
            return None
        linea = linea.strip()
        if not linea:
            continue
        if linea.lower().startswith(b"content-length:"):
            longitud = int(linea.split(b":", 1)[1].strip())
            while True:  # consumir cabeceras hasta la línea vacía
                cabecera = stream.readline()
                if cabecera in (b"\r\n", b"\n", b""):
                    break
            cuerpo = stream.read(longitud)
            if not cuerpo:
                return None
            return json.loads(cuerpo.decode("utf-8"))
        try:
            return json.loads(linea.decode("utf-8"))
        except json.JSONDecodeError:
            continue


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Servidor MCP del catálogo NWA-MT.")
    parser.add_argument("--list-tools", action="store_true",
                        help="Imprime las herramientas y sale (para pruebas).")
    args = parser.parse_args(argv)

    if args.list_tools:
        print(json.dumps({
            "server": "nwa-tools",
            "tools": [
                {"name": nombre, "description": datos["descripcion"]}
                for nombre, datos in HERRAMIENTAS.items()
            ],
        }, ensure_ascii=False))
        return 0

    entrada = sys.stdin.buffer
    salida = sys.stdout
    while True:
        try:
            peticion = leer_mensaje(entrada)
        except Exception as exc:
            print(f"[nwa-tools] mensaje inválido: {exc}", file=sys.stderr)
            continue
        if peticion is None:
            break
        respuesta = responder(peticion)
        if respuesta is None:
            continue
        salida.write(json.dumps(respuesta, ensure_ascii=False) + "\n")
        salida.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
