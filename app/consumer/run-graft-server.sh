#!/bin/bash
# Hosts the consumer with Graftcode Gateway (gg). Its RabbitMQ plugin consumes the original queue (graft-plugin.json;
# keep host/queue/user in sync with .env) and calls ConsumerService.consume for each message.
# Needs gg (https://github.com/grft-dev/graftcode-gateway/releases), libRabbitmqPlugin.so next to graft-plugin.json
# (https://github.com/grft-dev/graftcode-extensions/releases) and a Python with requirements.txt installed.
# If gg cannot find libpython, set HYPERTUBE_PYTHON_RUNTIME_PATH=/path/to/libpython3.x.so (and PYTHONPATH).
cd "$(dirname "$0")"
export PYTHONPATH="$(cd ../.. && pwd)${PYTHONPATH:+:$PYTHONPATH}"  # so the graft can import app.consumer
exec gg --runtime python --modules ./graft/ --config ./graft-plugin.json --port "${GG_PORT:-8101}" --httpPort "${GG_HTTP_PORT:-8111}"
