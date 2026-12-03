#!/usr/bin/env python3
"""Pruebas de los parsers de RouterOS (no requieren laboratorio).

Uso: python scripts/test_parsers.py
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from estado_router import (  # noqa: E402
    parse_campos_dos_puntos,
    parse_direcciones,
    parse_gateway,
    parse_interfaces,
    parse_terse,
)


TERSE_INTERFACES = """\
 0  R name=ether1 default-name=ether1 type=ether mtu=1500 running=yes
 1    name=ether2 default-name=ether2 type=ether mtu=1500 running=no
 2  RS name=bridge1 type=bridge mtu=auto running=yes
"""

TERSE_DIRECCIONES = """\
 0  R address=10.60.30.182/24 interface=ether1
 1  R address=192.168.100.1/24 interface=ether2
 2    address=192.168.20.1/24 interface=vlan20
"""

TERSE_RUTA = """\
 0  As dst-address=0.0.0.0/0 routing-table=main gateway=10.60.30.1 immediate-gw=10.60.30.1%ether1 distance=1
   DAc dst-address=10.0.12.0/30 routing-table=main gateway=ether3 distance=0
   DAc dst-address=192.168.100.0/24 routing-table=main gateway=ether2 distance=0
"""

TERSE_SIN_RUTA = ""

IDENTIDAD = """\
name: mt-ansible
"""

RECURSOS = """\
uptime: 1d2h3m4s
version: 7.22.1 (stable)
"""


class PruebasParsers(unittest.TestCase):
    def test_terse_basico(self) -> None:
        filas = parse_terse(TERSE_DIRECCIONES)
        self.assertEqual(len(filas), 3)
        self.assertEqual(filas[0]["address"], "10.60.30.182/24")
        self.assertEqual(filas[0]["flags"], "R")

    def test_interfaces(self) -> None:
        interfaces = parse_interfaces(TERSE_INTERFACES)
        self.assertEqual(
            interfaces,
            [
                {"name": "ether1", "running": True},
                {"name": "ether2", "running": False},
                {"name": "bridge1", "running": True},
            ],
        )

    def test_direcciones(self) -> None:
        self.assertEqual(
            parse_direcciones(TERSE_DIRECCIONES),
            ["10.60.30.182/24", "192.168.100.1/24", "192.168.20.1/24"],
        )

    def test_gateway(self) -> None:
        self.assertEqual(parse_gateway(TERSE_RUTA), "10.60.30.1")
        self.assertEqual(parse_gateway(TERSE_SIN_RUTA), "")

    def test_campos_dos_puntos(self) -> None:
        identidad = parse_campos_dos_puntos(IDENTIDAD)
        recursos = parse_campos_dos_puntos(RECURSOS)
        self.assertEqual(identidad["name"], "mt-ansible")
        self.assertEqual(recursos["version"], "7.22.1 (stable)")
        self.assertEqual(recursos["uptime"], "1d2h3m4s")


if __name__ == "__main__":
    unittest.main(verbosity=2)
