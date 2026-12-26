"""No SDK import, account, session lookup or tool execution. Synthetic events only."""
from contextlib import closing
import json
from pathlib import Path
from secrets import token_hex
import tempfile
from types import SimpleNamespace as Object

from host import Controller, LEARN, SHADOW
from .projection import Exporter, KINDS
from .receiver import Endpoint


def fixture(agent, kind, call=None, alias=None):
    item_type, raw_type = KINDS[kind]
    if kind == "message_output_created":
        raw = Object(type=raw_type, status="completed", role="assistant")
    elif kind == "tool_called":
        raw = Object(type=raw_type, name=alias, call_id=call, status="completed")
    else:
        raw = dict(type=raw_type, call_id=call)
    item = Object(agent=agent, type=item_type, raw_item=raw, tool_name=alias)
    return Object(type="run_item_stream_event", name=kind, item=item)


def example():
    with tempfile.TemporaryDirectory() as td, closing(
        Controller(Path(td)/"private.sqlite", "airline", create=True, clock=lambda: 10)
    ) as host:
        agent, source = object(), token_hex(32)
        endpoint = Endpoint(host, {"sample_status_v2": "get_flight_status"})
        learn = endpoint.grant(source, LEARN, until=60, approved=True)
        s = Exporter(endpoint.start(source, token_hex(32), 0, learn=learn), agent)
        s.user(None, accepted=True)
        s.turn(lambda: [fixture(agent, "tool_called", "local-1", "sample_status_v2")], accepted=True)
        s.result(lambda: fixture(agent, "tool_output", "local-1"), accepted=True)
        s.turn(lambda: [fixture(agent, "message_output_created")], accepted=True)
        status = s.finish(success=True)
        shadow = endpoint.grant(source, SHADOW, until=60, approved=True)
        test = Exporter(endpoint.start(source, token_hex(32), 0, shadow=shadow), agent)
        suggestion = test.user(None, accepted=True)
        test.abort()
        withdrawn = host.withdraw(source)
        return dict(training=status, label=suggestion.label, withdrawn=withdrawn,
                    active=sum(row[-1] for row in endpoint.ledger()), actions_executed=0)


if __name__ == "__main__":
    print(json.dumps(example(), sort_keys=True))
