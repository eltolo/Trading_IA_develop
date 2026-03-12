from __future__ import annotations

from typing import Any, Dict, Optional

from debate_trading.cli.routing import route_and_execute


def _ok(tag: str, **data: Any) -> Dict[str, Any]:
    return {"stdout": tag, "stderr": "", "data": data}


def test_route_react():
    out = route_and_execute(
        entrada="react: analiza AAPL",
        ejecutar_agente_react_result=lambda q: _ok("react", q=q),
        ejecutar_comite_inversion=lambda m, t: _ok("comite", t=t),
        procesar_pedido_fundamental=lambda m, t: _ok("fundamental", t=t),
        procesar_pedido_codigo=lambda m: _ok("tecnico", m=m),
    )
    assert out.route == "react"
    assert out.result["stdout"] == "react"


def test_route_comite():
    out = route_and_execute(
        entrada="que opinas de AAPL?",
        ejecutar_agente_react_result=lambda q: _ok("react"),
        ejecutar_comite_inversion=lambda m, t: _ok("comite", t=t),
        procesar_pedido_fundamental=lambda m, t: _ok("fundamental", t=t),
        procesar_pedido_codigo=lambda m: _ok("tecnico", m=m),
    )
    assert out.route == "comite"
    assert out.ticker == "AAPL"


def test_route_fundamental():
    out = route_and_execute(
        entrada="analisis fundamental de TSLA",
        ejecutar_agente_react_result=lambda q: _ok("react"),
        ejecutar_comite_inversion=lambda m, t: _ok("comite"),
        procesar_pedido_fundamental=lambda m, t: _ok("fundamental", t=t),
        procesar_pedido_codigo=lambda m: _ok("tecnico"),
    )
    assert out.route == "fundamental"
    assert out.ticker == "TSLA"


def test_route_tecnico_default_adds_codigo_prefix():
    out = route_and_execute(
        entrada="precio AAPL",
        ejecutar_agente_react_result=lambda q: _ok("react"),
        ejecutar_comite_inversion=lambda m, t: _ok("comite"),
        procesar_pedido_fundamental=lambda m, t: _ok("fundamental"),
        procesar_pedido_codigo=lambda m: _ok("tecnico", m=m),
    )
    assert out.route == "tecnico"
    assert out.result["data"]["m"].startswith("#codigo ")
