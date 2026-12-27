"""Only host-approved structural items of one visible tool-only run. No global hooks."""
from contextlib import contextmanager

from prefix import root
from stream_owner import require
from .projection import Exporter,field,KINDS
from .receiver import MAX_CALLS


class VisibleRun:
    """Trusted host owns the lifetime and separately approves every event and terminal state."""
    def __init__(self,exporter):
        self.sink = exporter
        self.pending = []
        self.items = []
        self.turns = []
        self.begun = self.terminal = self.busy = False

    @classmethod
    def for_sdk(cls,channel,agent):
        return cls(Exporter.for_sdk(channel,agent))

    def abort(self):
        self.pending.clear()
        self.items.clear()
        self.turns.clear()
        self.sink.abort()

    @contextmanager
    def _scope(self,accepted):
        try:
            require(not self.busy,"nested stream callback")
            self.busy = True
            with self.sink._approved(accepted):
                yield
        except BaseException:
            self.abort()
            raise
        finally:
            self.busy = False

    def begin(self,make_mask=None,*,accepted=False):
        with self._scope(accepted):
            require(not self.begun,"one input")
            self.begun = True
            return self.sink.user(make_mask,accepted=True)

    def _raw(self,raw):
        kind,status = field(raw,"type"),field(raw,"status")
        require(kind in ("message","function_call","function_call_output")
                and field(raw,"namespace") is None and field(raw,"caller") is None,"item")
        if kind=="message":
            require(status=="completed" and field(raw,"role")=="assistant","assistant")
            ident = field(raw,"id")
            require(type(ident) is str and 0<len(ident)<=256,"message id")
            return dict(type=kind,status=status,role="assistant",
                        id=root([self.sink.channel.run,ident]))
        call = self.sink._correlate(raw)
        if kind=="function_call":
            name = field(raw,"name")
            require(status=="completed" and type(name) is str and
                    name in self.sink.channel.endpoint.names,"unregistered or incomplete")
            return dict(type=kind,name=name,status=status,call_id=call)
        require(status in (None,"completed"),"function output")
        return dict(type=kind,status=status,call_id=call)

    def _compact(self,event):
        name,raw,item = self.sink._shape(event)
        data = self._raw(raw)
        alias = data.get("name")
        if name=="tool_called":
            require(field(item,"tool_name")==alias,"alias conflict")
        # Reattach only the selected agent and compact structure to the trusted sink.
        return dict(type="run_item_stream_event",name=name,item=dict(
            type=KINDS[name][0],agent=self.sink._agent,raw_item=data,tool_name=alias))

    def push(self,make_item,*,accepted=False):
        """The host supplies one accepted RunItemStreamEvent. Returned hints have no authority."""
        with self._scope(accepted):
            require(self.begun and not self.terminal and len(self.items)<510,"stream phase")
            event = self._compact(make_item())
            self.sink.channel.check()
            mark = root(event["item"]["raw_item"])
            self.items.append(mark)
            if event["name"]=="tool_called":
                require(not self.sink._slots and len(self.pending)<MAX_CALLS,"call order")
                self.pending.append(event)
                return None
            if event["name"]=="tool_output":
                if self.pending:
                    self.turns.append([root(v["item"]["raw_item"]) for v in self.pending])
                    self.sink.turn(lambda:self.pending,accepted=True)
                    self.pending.clear()
                return self.sink.result(lambda:event,accepted=True)
            require(not self.pending and not self.sink._slots,"unfinished calls")
            self.sink.turn(lambda:[event],accepted=True)
            self.terminal = True
            self.turns.append([mark])
            return None

    def _verify(self,result):
        require(field(result,"is_complete") is True and field(result,"interruptions")==[]
                and field(result,"last_agent") is self.sink._agent,"run not accepted")
        inventory = field(result,"new_items")
        responses = field(result,"raw_responses")
        require(type(inventory) is list and len(inventory)==len(self.items)
                and type(responses) is list and len(responses)==len(self.turns),"incomplete inventory")
        names = {v[0]:k for k,v in KINDS.items()}
        for item,expected in zip(inventory,self.items,strict=True):
            kind = field(item,"type")
            require(type(kind) is str and kind in names,"unsupported item")
            obj = self._compact(dict(type="run_item_stream_event",name=names[kind],item=item))
            require(root(obj["item"]["raw_item"])==expected,"item mismatch")
        for response,expected in zip(responses,self.turns,strict=True):
            group = field(response,"output")
            require(type(group) is list and len(group)==len(expected)
                    and [root(self._raw(x)) for x in group]==expected,"turn mismatch")

    def finish(self,make_run,*,accepted=False,success):
        """Call after exhausting the event iterator and receiving independent host approval."""
        try:
            with self._scope(accepted):
                require(self.terminal and not self.pending and type(success) is bool,"terminal")
                self._verify(make_run())
                return self.sink.finish(success=success)
        finally:
            self.abort()
