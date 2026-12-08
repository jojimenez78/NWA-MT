#!/usr/bin/env python3
"""nwa_log: registro JSONL de la sesión NWA-MT.

Cada vista previa, aprobación, ejecución, lectura y error queda en
`logs/nwa-sesion.jsonl`. El archivo es local, no se versiona y nunca contiene
la contraseña ni el token completo.

Uso desde el código:

    import nwa_log
    nwa_log.registrar("preview", herramienta="...", parametros={...},
                      token="...")

Variable de entorno:

    NWA_LOG   ruta alternativa del archivo (para pruebas o para la demo).
"""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

BASE = Path(__file__).resolve().parent.parent
RUTA_POR_DEFECTO = BASE / "logs" / "nwa-sesion.jsonl"
MAX_TEXTO = 2000


def ruta_log() -> Path:
    """Ruta activa del registro (permite aislar las pruebas con NWA_LOG)."""
    return Path(os.environ.get("NWA_LOG") or RUTA_POR_DEFECTO)


def _ahora() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _token_corto(token: str) -> str:
    return f"{token[:8]}…" if len(token) > 8 else token


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()[:12]


def sanitizar(datos: Any) -> Any:
    """Copia los datos ocultando tokens y credenciales."""
    if isinstance(datos, dict):
        limpio: dict[str, Any] = {}
        for clave, valor in datos.items():
            nombre = str(clave).lower()
            if nombre == "token":
                limpio[clave] = _token_corto(str(valor))
            elif nombre in {"password", "passwd", "secret", "contraseña"}:
                limpio[clave] = "***"
            else:
                limpio[clave] = sanitizar(valor)
        return limpio
    if isinstance(datos, list):
        return [sanitizar(item) for item in datos]
    return datos


def registrar(evento: str, **datos: Any) -> None:
    """Agrega una línea JSON al registro. Nunca lanza excepción."""
    ruta = ruta_log()
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        registro: dict[str, Any] = {"ts": _ahora(), "evento": evento}
        for clave, valor in datos.items():
            if clave == "parametros":
                valor = sanitizar(valor)
            elif clave == "token":
                token = str(valor)
                registro["token"] = _token_corto(token)
                registro["token_hash"] = _hash_token(token)
                continue
            elif clave in {"stdout", "stderr"} and isinstance(valor, str):
                valor = valor[-MAX_TEXTO:]
            registro[clave] = valor
        with ruta.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(registro, ensure_ascii=False) + "\n")
    except OSError:
        # El registro es evidencia, no debe tumbar el servidor MCP.
        pass
