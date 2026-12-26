"""One explicit controller channel for the approved multi-turn archive profile."""
from contextlib import contextmanager

from host.adapter.demo import fixture
from host.adapter.projection import Exporter
from host.adapter.receiver import MAX_CALLS
from prefix import ACTIONS
from stream_owner import require


class Unregistered(ValueError):
    """Even one unknown sibling terminates this observation."""


def calls(message):
    value = message.get("tool_calls")
    if value is None:
        return ()
    require(type(value) is list and len(value)<=MAX_CALLS,"call group")
    items = []
    for item in value:
        require(type(item) is dict and item.get("requestor")=="assistant","caller")
        name,ident = item.get("name"),item.get("id")
        require(type(name) is str and bool(name) and type(ident) is str,"call")
        items.append((name,ident))
    return tuple(items)


def compact(message):
    """Only for the pinned public simulation format, run inside an approved pull."""
    require(type(message) is dict,"source shape")
    kind = message.get("role")
    require(type(kind) is str,"role")
    if kind=="assistant":
        return dict(kind=kind,calls=calls(message))
    require(message.get("tool_calls") is None or message["tool_calls"]==[],"non-assistant invocation")
    if kind=="user":
        return dict(kind=kind)
    require(kind=="tool" and message.get("requestor")=="assistant","role or result source")
    return dict(kind=kind,ident=message.get("id"))


class Observation:
    """Trusted host supplies one complete approved action group at a time."""
    def __init__(self,channel):
        require(not channel.endpoint.cues,"no lexical approval")
        self.channel = channel
        self.agent = object()
        self.sink = Exporter(channel,self.agent)
        self.busy = self.done = False
        self.frames = self.octets = self.maximum = self.parallel = 0

    def abort(self):
        self.sink.abort()
        self.agent = None
        self.done = True

    @contextmanager
    def _accept(self,seq,accepted):
        try:
            require(not self.done and not self.busy,"inactive observation")
            self.busy = True
            self.channel.check()
            require(accepted is True and type(seq) is int and seq==self.channel.seq,"approval or order")
            yield
        except BaseException:
            self.abort()
            raise
        finally:
            self.busy = False

    def _group(self,group):
        require(type(group) is tuple and len(group)<=MAX_CALLS,"group")
        if not group:
            return [fixture(self.agent,"message_output_created")]
        items = []
        for pair in group:
            require(type(pair) is tuple and len(pair)==2,"entry")
            name,ident = pair
            require(type(name) is str and bool(name) and type(ident) is str,"call")
            if name not in self.channel.endpoint.names:
                raise Unregistered("unmapped action")
            items.append(fixture(self.agent,"tool_called",ident,name))
        return items

    def push(self,seq,pull,*,accepted=False):
        """Returns only a provisional post-user hint after the item has been accepted."""
        with self._accept(seq,accepted):
            item = pull()
            self.channel.check()
            require(type(item) is dict and type(item.get("kind")) is str,"item")
            kind = item["kind"]
            if kind=="user":
                require(set(item)=={"kind"},"user")
                hint = self.sink.user(None,accepted=True)
            elif kind=="assistant":
                require(set(item)=={"kind","calls"},"turn")
                group = self._group(item["calls"])
                self.sink.turn(lambda:group,accepted=True)
                self.parallel += int(len(group)>1)
                hint = None
            else:
                require(kind=="tool" and set(item)=={"kind","ident"}
                        and type(item["ident"]) is str,"result")
                self.sink.result(lambda:fixture(self.agent,"tool_output",item["ident"]),accepted=True)
                hint = None
            require(self.channel.seq==seq+1,"missing callback")
            size = len(self.channel._last)
            self.frames += 1
            self.octets += size
            self.maximum = max(self.maximum,size)
            if hint is None:
                return None
            require(hint.after_seq==seq,"hint position")
            index = ACTIONS[self.channel.endpoint.domain].index(hint.label)
            return index if not index or index in self.channel.endpoint.allowed else None

    def finish(self,seq,outcome,*,accepted=False):
        try:
            with self._accept(seq,accepted):
                success = outcome()
                self.channel.check()
                require(type(success) is bool,"host terminal")
                return self.sink.finish(success=success)
        finally:
            self.abort()
