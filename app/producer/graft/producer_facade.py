"""Graftcode facade for the producer. Hosted by gg --runtime python."""
from __future__ import annotations

import os
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]
_root = str(_ROOT)
if _root not in sys.path:
    sys.path.insert(0, _root)

_VENV = _ROOT / ".venv/lib/python3.13/site-packages"
if not _VENV.exists():
    _VENV = Path("/tmp/pcs-venv/lib/python3.13/site-packages")
_v = str(_VENV)
if _VENV.exists() and _v not in sys.path:
    sys.path.insert(0, _v)


class ProducerFacade:
    _started = False

    @staticmethod
    def hostPid() -> int:
        return os.getpid()

    @staticmethod
    def start() -> str:
        ProducerFacade._started = True
        print(
            f"[producer pid={os.getpid()}] ProducerFacade ready "
            f"(process publishes via Hypertube SDK in this process)",
            flush=True,
        )
        return "ok"

    @staticmethod
    def _ensure():
        if not ProducerFacade._started:
            ProducerFacade.start()

    @staticmethod
    def process(body: str) -> str:
        """AMQP publish replacement: consume ConsumerFacade over Graftcode WS."""
        ProducerFacade._ensure()
        from app.producer.graft_broker import GraftBroker

        result = GraftBroker().publish(body)
        print(
            f"[producer pid={os.getpid()}] process({body}) -> {result}",
            flush=True,
        )
        return str(result)
