#!/usr/bin/env bash
# From a SEPARATE Python process, call ProducerFacade / ConsumerFacade over WS.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LOG="${1:-/workspace/conversions/producer-consumer-service-test.log}"
LOGDIR="${LOGDIR:-/tmp/gg-logs-pcs}"
VENV="${VENV:-$ROOT/.venv}"
export CONSUMER_GRAFT_HOST="${CONSUMER_GRAFT_HOST:-ws://127.0.0.1:22280/ws}"
export PRODUCER_GRAFT_HOST="${PRODUCER_GRAFT_HOST:-ws://127.0.0.1:22290/ws}"
export PATH="${HOME}/.local/bin:/home/box/.local/bin:${PATH}"
if [ ! -x "$VENV/bin/python" ]; then
  VENV=/tmp/pcs-venv
fi
export PYTHONPATH="$VENV/lib/python3.13/site-packages${PYTHONPATH:+:$PYTHONPATH}"

{
  echo "==== graftcode-min smoke $(date -u -Is) UTC / $(TZ=Europe/Warsaw date -Is) PT ===="
  echo "caller will be a separate Python process; consumer gg :22280 producer gg :22290"
  ss -tlnp 2>/dev/null | awk '/22280|22290/' || true
  echo "--- gg processes ---"
  ps -eo pid,cmd | awk '/gg --runtime python/ && /producer-consumer-service/ && !/awk/'
  echo "--- invoke ---"
  "$VENV/bin/python" "$ROOT/scripts/SmokeRemote.py"
  echo "--- consumer node log (pid lines) ---"
  grep -a "consumer pid=\|ConsumerFacade ready\|callback(" "$LOGDIR/consumer.gg.log" | tail -20 || true
  echo "--- producer node log (pid lines) ---"
  grep -a "producer pid=\|ProducerFacade ready\|process(" "$LOGDIR/producer.gg.log" | tail -20 || true
} 2>&1 | tee "$LOG"
