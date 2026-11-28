"""Graftcode contract of the consumer, hosted by Graftcode Gateway (gg) in its own process.

gg's RabbitMQ plugin consumes the original queue (RABBITMQ_QUEUE_NAME) and calls consume() for each
message; consume() runs the unchanged app.consumer.main.callback (append to output.txt, ack / reject).
"""
from types import SimpleNamespace as _SimpleNamespace

from app.consumer import main as _consumer  # existing consumer code (repo root is on PYTHONPATH, see run-graft-server.sh)

_consumer.FILE = open(_consumer.OUTPUT_FILE, 'a', buffering=1)


class ConsumerService:
    @staticmethod
    def consume(body: str) -> str:
        result = []
        channel = _SimpleNamespace(basic_ack=lambda delivery_tag: result.append('ack'),
                                   basic_nack=lambda delivery_tag, requeue: result.append('rejected'))
        _consumer.callback(channel, _SimpleNamespace(delivery_tag=None), None, body.encode('utf-8'))
        return result[0]
