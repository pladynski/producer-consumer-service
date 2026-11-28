# consumer-producer-service

A Producer and a Consumer service that will be connected through a Queue

![System Architecture](producer-consumer.png)

## Producer
- API exposed via HTTP
- Receives data in JSON format
- Puts the JSON it received in the queue

Build with `FastAPI` and `aio_pika`

## Consumer
- Listens to the queue
- Appends the records to an output.txt file

Built with `pika`

## Development

If using vscode, a `devcontainer` configuration for local development is available.

The app uses `flake8` for code linting and `mypy` for type checking, and uses `pytest` to run unit and integration tests.

## Usage

The `Makefile` contains the commands to run the app.

Use the `env.example` to configure the environment variables in `.env`.

After configuring the `.env` file, start the app by running `make start-app`.
This will pull the images, build then start the containers.

After it is complete, access `http://localhost:8000/docs` to see the swagger documentation of the producer api.
You can also check the logs by running `make logs-app`.

Use the endpoint `/process` to send a message to the queue.
If it returns `success`, the message was put in the queue successfully.
If the logs were opened, you will be able to see something like the following:
```log
producer_1  | 2021-06-13 17:39:34.569 | INFO     | main.py:90 @process - Sent {'hello': 'world'} to queue default
...
consumer_1  | 2021-06-13 17:39:34.564 | INFO     | main.py:37 @callback -  [✓] Received b'{"hello": "world"}' on queue default
```

Now, check the file `output.txt`, in the same folder as the `docker-compose.yml` to see the message added to the end of the file.

## Graftcode version

This fork keeps **RabbitMQ and the architecture of the original** and shows how the same producer → consumer hand-off looks with [Graftcode](https://www.graftcode.com): the FastAPI producer calls the consumer through a typed **graft**, and Graftcode's official [RabbitMQ plugin](https://github.com/grft-dev/graftcode-extensions/tree/main/communication-plugins/rabbitmq) carries each call over the broker through the original queue (`RABBITMQ_QUEUE_NAME`, default `default`).

- **Consumer:** instead of the hand-written pika consumer loop, Graftcode Gateway (`gg`) hosts `ConsumerService.consume(body)` (`app/consumer/graft/consumer_graft.py`), and its RabbitMQ plugin **consumes the queue**. Each message runs the **unchanged** `app.consumer.main.callback` (append to `output.txt`, ack or reject) and the result (`"ack"` / `"rejected"`) is published to the caller's reply queue.
- **Producer:** instead of `channel.default_exchange.publish(...)`, `POST /process` calls `ConsumerService.consume(...)` from the generated graft `graft-pypi-consumer-service`. The graft's RabbitMQ plugin publishes the call to the same queue on the same broker (`RABBITMQ_HOST`, user, password from the settings) and waits on its own exclusive reply queue. The producer's startup still connects with aio-pika and declares the durable queue (the plugin needs it to exist).

Plugin config, gateway side (`app/consumer/graft-plugin.json`, used by `app/consumer/run-graft-server.sh` → `gg --runtime python --modules ./graft/ --config ./graft-plugin.json`):

```json
{ "name": "RabbitmqPlugin", "host": "localhost", "port": 5672, "queue": "default", "user": "guest", "password": "guest", "vhost": "/" }
```

Caller side (`app/producer/main.py`), from the existing settings:

```python
ConsumerGraftConfig.set_config(json.dumps({'configurations': {'graft_pypi_consumer_service': {'plugin': {
    'name': 'RabbitmqPlugin', 'host': HOST, 'port': 5672, 'queue': QUEUE_NAME,
    'user': USERNAME, 'password': PASSWORD, 'vhost': '/'}}}}))
```

On Linux the name is `RabbitmqPlugin` (gg adds `lib`…`.so`). `gg` loads `libRabbitmqPlugin.so` from the folder of the config file; the producer loads it with `dlopen`, so start it with `LD_LIBRARY_PATH` pointing at it. Download: https://github.com/grft-dev/graftcode-extensions/releases (tested v1.2.0).

### What changed

| Side | File | Change |
| --- | --- | --- |
| Consumer | `app/consumer/graft/consumer_graft.py`, `pyproject.toml` (new) | Public `ConsumerService.consume(body: str) -> str` that runs the unchanged `callback`. |
| Consumer | `app/consumer/graft-plugin.json`, `run-graft-server.sh` (new) | Plugin config and `gg` start script. |
| Producer | `app/producer/main.py` | `default_exchange.publish(...)` → graft call; plugin config from the settings. |
| Tests | `app/tests/test_producer.py` | `test_post_process` also mocks `ConsumerService.consume`. |
| Repo | `.gitignore` | Graftcode runtime files and the plugin binary. |

Not changed: `app/consumer/main.py` (`python -m app.consumer.main` still runs the original consumer), `app/utils/*`, Dockerfiles, `docker-compose.yml`.

### Measured diff (vs upstream `2b9d87a`, `git diff --numstat`)

| Scope | Files | Added | Removed |
| --- | --- | --- | --- |
| Producer `app/producer/main.py` | 1 | 11 | 7 |
| Consumer `consumer_graft.py` (new) | 1 | 20 | 0 |
| Code only (`.py`, incl. test) | 3 | 32 | 7 |
| Everything except this README section | 7 | 61 | 7 |
| Everything, incl. this README section | 8 | 134 | 7 |

### How to run it locally (tested with gg 1.5.1, RabbitMQ plugin v1.2.0, RabbitMQ 4.0.5, CPython 3.12.16)

```bash
pip install -r requirements.txt
curl -fsSL https://github.com/grft-dev/graftcode-extensions/releases/download/v1.2.0/rabbitmq-linux-x86_64.tar.gz | tar -xz
cp libRabbitmqPlugin.so app/consumer/

# 1) Producer (declares the queue on startup)
LD_LIBRARY_PATH=$PWD uvicorn app.producer.main:app --port 8000
# 2) Consumer hosted by Graftcode Gateway, consuming the queue through the plugin (gg: https://github.com/grft-dev/graftcode-gateway/releases)
./app/consumer/run-graft-server.sh      # writes app/consumer/output.txt
#    Install the graft with the pip command gg prints (also at http://localhost:8101/pypi).

curl -H 'Content-Type: application/json' -d '{"hello": "world"}' localhost:8000/process
```

### Smoke test (run on 2026-11-28, 23:19:42–23:20:19 Atlantic/Canary time, RabbitMQ 4.0.5)

| Run | Processes | Result |
| --- | --- | --- |
| A. Upstream `2b9d87a` | producer pid 172272, consumer pid 172308 | 2 × `POST /process` → 200 `{"result":"Success"}`; `output.txt`: `{"hello": "world", "n": 42}`, `{"a": [1, 2]}`. |
| B. This fork | **producer pid 172380**, **consumer = gg pid 172429** | Same responses and the **same two `output.txt` lines** (written by the gg process), consumer log `[✓] Received ... on queue default`. `rabbitmqctl list_connections`: 1 AMQP connection from gg, 2 from the producer (aio-pika and the graft plugin). `list_consumers`: gg consumes `default`, the producer consumes its reply queue `amq.gen-EGnsMOgcLi2KCIetT9PGeQ`; gg published 2 responses to it. **No** connection from the producer to gg's own port :8101. |
| C. Consumer stopped | gg killed, restarted as pid 173019 | A `POST` sent while it was down waited: `default` held **1 message, 0 consumers**. After the restart the message was handled, `output.txt` got `{"while": "down"}`, and the request returned 200. |

**Behavioural differences:** request/reply: `POST /process` returns after the consumer has handled the message (upstream returns right after publishing), and fails if no reply arrives within `rpcTimeoutMs` (default 30 s).

Links: [Graftcode](https://www.graftcode.com) · [RabbitMQ plugin](https://github.com/grft-dev/graftcode-extensions/tree/main/communication-plugins/rabbitmq) · [Docs](https://docs.graftcode.com). Graftcode is free to use without an account; only the Enterprise edition is paid.
