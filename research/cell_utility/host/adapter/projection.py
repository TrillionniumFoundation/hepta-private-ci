"""Trusted opt-in exporter. Do not attach this to a generic telemetry stream."""
from contextlib import contextmanager
from importlib.metadata import version
from itertools import islice

from prefix import encoded, root
from stream_owner import require
from .receiver import MAX_CALLS

TARGET = "0.28.0"
KINDS = {
    "message_output_created": ("message_output_item", "message"),
    "tool_called": ("tool_call_item", "function_call"),
    "tool_output": ("tool_call_output_item", "function_call_output"),
}


def field(obj, name):
    return obj.get(name) if type(obj) is dict else getattr(obj, name, None)


class Exporter:
    """Use for_sdk for live object shapes. No runner, tracing, or SDK calls."""

    def __init__(self, channel, agent):
        require(agent is not None, "one explicit agent")
        self.channel = channel
        self._agent = agent
        self._seen = set()
        self._slots = {}

    @classmethod
    def for_sdk(cls, channel, agent):
        with channel.guarded():
            require(version("openai-agents") == TARGET, "untested SDK release")
            return cls(channel, agent)

    def abort(self):
        self._seen.clear()
        self._slots.clear()
        self._agent = None
        self.channel.abort()

    @contextmanager
    def _approved(self, accepted):
        try:
            with self.channel.guarded():
                require(accepted is True, "host must accept the visible event")
                yield
        except BaseException:
            self.abort()
            raise

    def _emit(self, kind, **fields):
        c = self.channel
        raw = encoded(dict(v=1, run=c.run, seq=c.seq, turn=c.turn, kind=kind, **fields))
        return c.accept(raw)

    def _shape(self, event):
        require(field(event, "type") == "run_item_stream_event", "not a completed item")
        name, item = field(event, "name"), field(event, "item")
        require(type(name) is str and name in KINDS and field(item, "agent") is self._agent,
                "unaccepted item or handoff")
        raw = field(item, "raw_item")
        require((field(item, "type"), field(raw, "type")) == KINDS[name], "ambiguous item type")
        require(field(raw, "caller") is None and field(raw, "namespace") is None,
                "nested or namespaced item")
        return name, raw, item

    def _correlate(self, raw):
        call = field(raw, "call_id")
        require(type(call) is str and 0 < len(call) <= 256 and call.isascii()
                and call.isprintable() and call.strip() == call, "invalid call reference")
        # Per-run correlation only. Not persisted or transmitted.
        return root([self.channel.run, call])

    def user(self, make_mask, *, accepted=False):
        with self._approved(accepted):
            require(not self._slots, "unfinished work")
            if self.channel.endpoint.cues:
                mask = make_mask()
            else:
                require(make_mask is None, "cues not granted")
                mask = 0
            return self._emit("user", mask=mask)

    def turn(self, items_for_one_turn, *, accepted=False):
        with self._approved(accepted):
            require(not self._slots, "missing tool output")
            # The host supplies exactly one already accepted, ordered turn.
            items = list(islice(items_for_one_turn(), MAX_CALLS+1))
            require(1 <= len(items) <= MAX_CALLS, "invalid group size")
            calls = []
            for event in items:
                name, raw, item = self._shape(event)
                require(field(raw, "status") == "completed", "incomplete item")
                if name == "message_output_created":
                    require(len(items) == 1 and field(raw, "role") == "assistant",
                            "mixed or ambiguous message")
                    return self._emit("reply")
                require(name == "tool_called", "not a call")
                alias = field(raw, "name")
                require(type(alias) is str and alias in self.channel.endpoint.names and
                        field(item, "tool_name") == alias, "unregistered or conflicting name")
                call = self._correlate(raw)
                require(call not in self._seen, "duplicate function id")
                self._seen.add(call)
                self._slots[call] = len(calls)
                calls.append(self.channel.endpoint.names[alias])
            return self._emit("calls", first=calls[0], count=len(calls))

    def result(self, make_output, *, accepted=False):
        with self._approved(accepted):
            require(self._slots, "no pending function")
            name, raw, _ = self._shape(make_output())
            require(name == "tool_output" and field(raw, "status") in (None, "completed"),
                    "incomplete function result")
            call = self._correlate(raw)
            require(call in self._slots, "unknown or repeated result")
            return self._emit("result", slot=self._slots.pop(call))

    def finish(self, *, success):
        try:
            require(not self._slots, "interrupted turn")
            return self.channel.finish(success=success)
        finally:
            self.abort()
