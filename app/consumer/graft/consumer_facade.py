"""Graftcode facade for the consumer. Hosted by gg --runtime python."""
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


class _Chan:
    def __init__(self):
        self.acked = False
        self.nacked = False

    def basic_ack(self, delivery_tag):
        self.acked = True

    def basic_nack(self, delivery_tag, requeue=False):
        self.nacked = True


class _Method:
    delivery_tag = 1


class ConsumerFacade:
    _started = False
    _last = ""
    _count = 0

    @staticmethod
    def hostPid() -> int:
        return os.getpid()

    @staticmethod
    def start() -> str:
        import app.consumer.main as consumer

        out = _ROOT / "output.txt"
        consumer.OUTPUT_FILE = out
        if consumer.FILE is None or getattr(consumer.FILE, "closed", False):
            consumer.FILE = open(out, "a", buffering=1)
        ConsumerFacade._started = True
        print(
            f"[consumer pid={os.getpid()}] ConsumerFacade ready "
            f"(callback writes output.txt in this process)",
            flush=True,
        )
        return "ok"

    @staticmethod
    def _ensure():
        if not ConsumerFacade._started:
            ConsumerFacade.start()

    @staticmethod
    def callback(body: str) -> str:
        """AMQP consume replacement: original callback over Graftcode WS."""
        ConsumerFacade._ensure()
        import app.consumer.main as consumer

        ch = _Chan()
        raw = body.encode("utf-8") if isinstance(body, str) else body
        consumer.callback(ch, _Method(), None, raw)
        if ch.nacked:
            print(
                f"[consumer pid={os.getpid()}] callback rejected {body!r}",
                flush=True,
            )
            return "rejected"
        ConsumerFacade._last = body if isinstance(body, str) else body.decode("utf-8")
        ConsumerFacade._count += 1
        print(
            f"[consumer pid={os.getpid()}] callback({ConsumerFacade._last}) "
            f"count={ConsumerFacade._count}",
            flush=True,
        )
        return "ok"

    @staticmethod
    def lastReceived() -> str:
        ConsumerFacade._ensure()
        return ConsumerFacade._last

    @staticmethod
    def receivedCount() -> int:
        ConsumerFacade._ensure()
        return ConsumerFacade._count
