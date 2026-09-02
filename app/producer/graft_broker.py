"""Graftcode WS replacement for RabbitMQ publish (aio_pika)."""
from __future__ import annotations

import os
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_VENV = _ROOT / ".venv/lib/python3.13/site-packages"
if not _VENV.exists():
    _VENV = Path("/tmp/pcs-venv/lib/python3.13/site-packages")
_v = str(_VENV)
if _VENV.exists() and _v not in sys.path:
    sys.path.insert(0, _v)


class GraftBroker:
    """Publish JSON by invoking ConsumerFacade.callback over Graftcode WS."""

    def __init__(self, host=None):
        self.host = host or os.getenv(
            "CONSUMER_GRAFT_HOST", "ws://127.0.0.1:22280/ws"
        )
        self._facade = None

    def _consumer(self):
        if self._facade is not None:
            return self._facade
        from hypertube.sdk import RuntimeBridge
        from hypertube.utils.connectionData.WsConnectionData import WsConnectionData

        self._facade = (
            RuntimeBridge.web_socket(WsConnectionData(self.host))
            .python()
            .get_type("consumer_facade.ConsumerFacade")
            .execute()
        )
        return self._facade

    def publish(self, body: str) -> str:
        result = (
            self._consumer()
            .invoke_static_method("callback", body)
            .execute()
            .get_value()
        )
        return str(result)
