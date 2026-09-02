#!/usr/bin/env bash
# Host consumer (22280) and producer (22290) as separate Graftcode Python nodes.
# ConsumerFacade.callback lives in the consumer process (original callback).
# ProducerFacade.process publishes over Hypertube SDK instead of AMQP.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LOGDIR="${LOGDIR:-/tmp/gg-logs-pcs}"
VENV="${VENV:-$ROOT/.venv}"
mkdir -p "$LOGDIR"
export PATH="${HOME}/.local/bin:/home/box/.local/bin:${PATH}"
echo ROOT="$ROOT"

if [ ! -x "$VENV/bin/python" ]; then
  echo "creating venv at $VENV"
  python3 -m venv "$VENV"
  "$VENV/bin/pip" install -q --upgrade pip
  "$VENV/bin/pip" install -q loguru pika "pydantic>=1.10,<3" pydantic-settings \
    hypertube-python-sdk==3.1.8
fi
export PYTHONPATH="$VENV/lib/python3.13/site-packages${PYTHONPATH:+:$PYTHONPATH}"
export CONSUMER_GRAFT_HOST="${CONSUMER_GRAFT_HOST:-ws://127.0.0.1:22280/ws}"
export PRODUCER_GRAFT_HOST="${PRODUCER_GRAFT_HOST:-ws://127.0.0.1:22290/ws}"

kill_port() {
  local port="$1"
  local pids
  pids="$(ss -tlnp 2>/dev/null | awk -v p=":$port" '$4 ~ p {print}' | grep -oE 'pid=[0-9]+' | cut -d= -f2 | sort -u || true)"
  if [ -n "$pids" ]; then
    echo "killing leftover on port $port: $pids"
    kill -9 $pids 2>/dev/null || true
  fi
}

pkill -f "producer-consumer-service/.*/graft" 2>/dev/null || true
kill_port 22280
kill_port 22281
kill_port 22290
kill_port 22291
sleep 1

: > "$LOGDIR/consumer.gg.log"
: > "$LOGDIR/producer.gg.log"

RT=python
# Start consumer first so Binaries extract completes before producer.
nohup env PYTHONPATH="$PYTHONPATH" CONSUMER_GRAFT_HOST="$CONSUMER_GRAFT_HOST" \
  gg --runtime "$RT" \
  --modules "$ROOT/app/consumer/graft/" \
  --types consumer_facade.ConsumerFacade \
  --initMethod consumer_facade.ConsumerFacade.start \
  --port 22280 --httpPort 22281 \
  --GV=0 --GMA=false --GSMU=false \
  > "$LOGDIR/consumer.gg.log" 2>&1 &
echo "consumer gg pid=$!"

wait_ws() {
  local log="$1"; local label="$2"; local i
  for i in $(seq 1 90); do
    if grep -a -q "Websocket server is available" "$log" 2>/dev/null; then
      echo "$label ready"
      grep -a "Websocket server is available\|Type enabled\|GUID:\|Error initializing\|Error" "$log" | tail -12
      return 0
    fi
    if grep -a -q "Error initializing" "$log" 2>/dev/null; then
      echo "$label failed to initialize" >&2
      tail -80 "$log" >&2
      return 1
    fi
    sleep 1
  done
  echo "$label did not become ready" >&2
  tail -80 "$log" >&2
  return 1
}

wait_ws "$LOGDIR/consumer.gg.log" consumer

nohup env PYTHONPATH="$PYTHONPATH" CONSUMER_GRAFT_HOST="$CONSUMER_GRAFT_HOST" \
  gg --runtime "$RT" \
  --modules "$ROOT/app/producer/graft/" \
  --types producer_facade.ProducerFacade \
  --initMethod producer_facade.ProducerFacade.start \
  --port 22290 --httpPort 22291 \
  --GV=0 --GMA=false --GSMU=false \
  --doNotExtractBinaries \
  > "$LOGDIR/producer.gg.log" 2>&1 &
echo "producer gg pid=$!"

wait_ws "$LOGDIR/producer.gg.log" producer
echo "both graft nodes up (consumer=:22280 producer=:22290)"
