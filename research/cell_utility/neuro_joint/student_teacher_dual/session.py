"""Independent per-use approvals for a trusted host, without changing its storage schema."""
from contextlib import contextmanager
from dataclasses import dataclass

from host import LEARN
from host.adapter.live import VisibleRun
from host.adapter.receiver import MAX_CALLS
from prefix import encoded
from stream_owner import require
from ..student_teacher_shadow import bundle,session as slot,sdk


@dataclass(frozen=True,slots=True)
class Structure:
    """No slot values. Maximum batch size and registered first label follow Endpoint."""
    seq:int
    kind:str
    first:int|None=None
    count:int=0
    result:int|None=None

    @classmethod
    def of(cls,frame):
        require(type(frame) is slot.Frame,"integer projection")
        return cls(frame.seq,frame.kind,frame.calls[0] if frame.calls else None,len(frame.calls),frame.slot)

    def wire(self,ch):
        require(slot.number(self.seq,511) and type(self.kind) is str and
                self.kind in ("user","assistant","tool") and slot.number(self.count,MAX_CALLS+1),
                "structure")
        if self.kind=="tool":
            require(self.first is None and self.count==0 and slot.number(self.result,MAX_CALLS),"result")
            fields = dict(kind="result",slot=self.result)
        else:
            require(self.result is None,"unexpected result")
            if self.kind=="user":
                require(self.first is None and self.count==0,"unexpected call")
                fields = dict(kind="user",mask=0)
            elif self.count:
                require(type(self.first) is int and self.first in ch.endpoint.allowed,"unregistered first label")
                fields = dict(kind="calls",first=self.first,count=self.count)
            else:
                require(self.first is None,"unexpected reply label")
                fields = dict(kind="reply")
        return encoded(dict(v=1,run=ch.run,seq=self.seq,turn=ch.turn,**fields))


@dataclass(frozen=True,slots=True)
class Advice:
    structural:object
    positions:slot.Hint


class Tap:
    """Retain only the Controller's returned Suggestion alongside a successful position hint."""
    def __init__(self,channel):
        self.channel = channel
        self.label = None

    def __getattr__(self,name):
        if name in ("run","endpoint","check","guarded","seq","turn","phase","finish"):
            return getattr(self.channel,name)
        raise AttributeError(name)

    def accept(self,raw):
        self.label = self.channel.accept(raw)
        return self.label

    def abort(self):
        self.label = None
        self.channel.abort()


class Local:
    def __init__(self,host,catalog):
        self.slots = bundle.attach(host,catalog)

    def learn(self,source,*,until,approved=False):
        return self.slots.endpoint.grant(source,LEARN,until=until,approved=approved)

    def start(self,source,group,trial,*,learn=None,permit=None,agent=None):
        require(learn is not None or permit is not None,"explicit purpose")
        if permit is not None:
            require(type(permit) is slot.Permit and permit in self.slots.permits and
                    permit.source==source,"matching slot approval")
        ticket = permit.shadow if permit is not None else None
        ch = self.slots.endpoint.start(source,group,trial,learn=learn,shadow=ticket)
        try:
            return Session(self.slots,ch,learn is not None,permit is not None,agent)
        except BaseException:
            ch.abort()
            raise


class Session:
    """Single trusted process. One fixed set of purposes; no downgrade on revocation."""
    def __init__(self,owner,channel,learning,shadow,agent):
        self.channel = Tap(channel)
        self.learning = learning
        self.shadow = shadow
        # Respect the Controller's own suppression of hints on a previously seen unit.
        self.project = shadow and not channel._session._replay
        self.sdk = agent is not None
        self.raw = None
        self.in_callback = False
        self.side = None
        if self.project:
            self.side = sdk.Live(owner,self.channel,agent) if self.sdk else slot.Session(owner,self.channel)
        elif self.sdk:
            self.side = VisibleRun.for_sdk(self.channel,agent)

    def abort(self):
        self.raw = None
        if self.side is not None:
            self.side.abort()
        self.channel.abort()

    @contextmanager
    def _scope(self,learning,shadow):
        try:
            require(not self.in_callback and learning is self.learning and shadow is self.shadow,
                    "separate approval of every requested purpose")
            self.in_callback = True
            self.channel.check()
            yield
        except BaseException:
            self.abort()
            raise
        finally:
            self.in_callback = False

    def _result(self,position):
        if not self.project or position is None:
            return None
        self.channel.check()
        return Advice(self.channel.label,position)

    def begin(self,make_view=None,*,learning=False,shadow=False):
        """SDK user input or, for structural frames, a conversation opened by the assistant."""
        with self._scope(learning,shadow):
            if self.sdk:
                if self.project:
                    return self._result(self.side.begin(make_view,accepted=True))
                self.side.begin(accepted=True)
            elif self.project:
                return self._result(self.side.initial(accepted=True))
            return None

    def push(self,make_structure,*,make_frame=None,learning=False,shadow=False):
        with self._scope(learning,shadow):
            require(not self.sdk,"use item for SDK events")
            data = make_structure()
            self.channel.check()
            require(type(data) is Structure,"no position data in structural input")
            raw = data.wire(self.channel)
            if self.project:
                def authorized():
                    frame = make_frame()
                    require(Structure.of(frame)==data,"projection does not match structure")
                    return frame
                return self._result(self.side.push(authorized,accepted=True))
            if data!=self.raw:
                require(self.channel.seq==data.seq,"structural event order")
                require(self.channel.accept(raw) is None,"unexpected structural hint")
                self.raw = data
            return None

    def item(self,make_event,*,make_view=None,make_outcome=None,learning=False,shadow=False):
        with self._scope(learning,shadow):
            require(self.sdk,"use push for structural frames")
            if self.project:
                out = self.side.push(make_event,make_view=make_view,make_outcome=make_outcome,accepted=True)
                return self._result(out)
            require(self.side.push(make_event,accepted=True) is None,"unexpected SDK hint")
            return None

    def finish(self,make_run=None,*,success,learning=False,shadow=False):
        try:
            with self._scope(learning,shadow):
                if self.sdk:
                    return self.side.finish(make_run,accepted=True,success=success)
                require(make_run is None,"no SDK terminal")
                if self.project:
                    return self.side.finish(success=success,accepted=True)
                return self.channel.finish(success=success)
        finally:
            self.abort()
