"""From a SEPARATE Python process, call ProducerFacade / ConsumerFacade over WS."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_VENV = _ROOT / ".venv/lib/python3.13/site-packages"
if not _VENV.exists():
    _VENV = Path("/tmp/pcs-venv/lib/python3.13/site-packages")
if _VENV.exists() and str(_VENV) not in sys.path:
    sys.path.insert(0, str(_VENV))

from hypertube.sdk import RuntimeBridge
from hypertube.utils.connectionData.WsConnectionData import WsConnectionData


def env(k, f):
    v = os.getenv(k)
    return v.strip() if v and v.strip() else f


def fail(m):
    print("SMOKE TEST FAILED: " + m)
    raise SystemExit(m)


def facade(host, type_name):
    return (
        RuntimeBridge.web_socket(WsConnectionData(host))
        .python()
        .get_type(type_name)
        .execute()
    )


def call(obj, method, *args):
    return obj.invoke_static_method(method, *args).execute().get_value()


def main():
    caller_pid = os.getpid()
    consumer_host = env("CONSUMER_GRAFT_HOST", "ws://127.0.0.1:22280/ws")
    producer_host = env("PRODUCER_GRAFT_HOST", "ws://127.0.0.1:22290/ws")
    print("== Graftcode min smoke (FastAPI AMQP -> Graft, remote producer + consumer) ==")
    print("caller pid            = " + str(caller_pid))
    print("consumer host         = " + consumer_host)
    print("producer host         = " + producer_host)

    consumer = facade(consumer_host, "consumer_facade.ConsumerFacade")
    producer = facade(producer_host, "producer_facade.ProducerFacade")

    consumer_pid = int(call(consumer, "hostPid"))
    producer_pid = int(call(producer, "hostPid"))
    print("consumer.hostPid()    = " + str(consumer_pid))
    print("producer.hostPid()    = " + str(producer_pid))
    if consumer_pid == caller_pid:
        fail("consumer.hostPid() equals caller pid — call stayed in-process")
    if producer_pid == caller_pid:
        fail("producer.hostPid() equals caller pid — call stayed in-process")
    if consumer_pid == producer_pid:
        fail("consumer and producer share a pid — they must be two nodes")

    payload = {"hello": "world", "n": 42}
    body = json.dumps(payload, ensure_ascii=False)
    published = str(call(producer, "process", body))
    print("ProducerFacade.process() -> " + published)
    if published != "ok":
        fail("expected process result ok, got " + published)

    last = str(call(consumer, "lastReceived"))
    print("ConsumerFacade.lastReceived() = " + last)
    if last != body:
        fail("expected lastReceived " + body + ", got " + last)

    count = int(call(consumer, "receivedCount"))
    print("ConsumerFacade.receivedCount() = " + str(count))
    if count < 1:
        fail("expected receivedCount >= 1, got " + str(count))

    print(
        "REMOTE PROOF: caller pid="
        + str(caller_pid)
        + " producer pid="
        + str(producer_pid)
        + " consumer pid="
        + str(consumer_pid)
        + " — Hypertube crossed WS to other processes."
    )
    print("SMOKE TEST PASSED")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("SMOKE TEST FAILED: " + str(e))
        raise
