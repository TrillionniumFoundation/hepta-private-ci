"""Device-only integer positions alongside the existing retail SHADOW channel."""
from contextlib import contextmanager
from dataclasses import dataclass,field

from host import SHADOW
from host.adapter.receiver import Endpoint,MAX_CALLS
from prefix import ACTIONS,encoded,root
from stream_owner import require
from ..student_teacher_calibrated import router as c

r = c.r
ACTIONS_R = ACTIONS["retail"]
MAX_SLOTS = 256


def number(x,end):
    return type(x) is int and 0<=x<end


def positions(xs,n,limit):
    require(type(xs) is tuple and len(xs)<=limit and all(number(x,n) for x in xs),"slot list")


@dataclass(frozen=True,slots=True)
class View:
    size:int=0
    past:tuple=()
    references:tuple=()
    scope:str="missing"

    def observer(self):
        require(number(self.size,MAX_SLOTS+1) and type(self.scope) is str and
                self.scope in ("missing","known","conflict"),"scope")
        require(self.scope=="known" or self.size==0,"closed scope")
        positions(self.past,self.size,self.size)
        positions(self.references,self.size,4*MAX_SLOTS)
        require(self.past==tuple(sorted(set(self.past))),"unordered past")
        return r.batch.Observation(tuple(range(self.size)),frozenset(self.past),self.references,self.scope)


@dataclass(frozen=True,slots=True)
class Outcome:
    indices:tuple=()
    outside:int=0

    def target(self,n,calls):
        positions(self.indices,n,MAX_CALLS)
        require(self.indices==tuple(sorted(set(self.indices))) and number(self.outside,MAX_CALLS+1),
                "observed positions")
        count = calls.count(r.batch.READ)
        unique = len(self.indices)+self.outside
        require((not count and not unique) or 0<unique<=count,"read outcome")
        return frozenset(self.indices)|frozenset(-j-1 for j in range(self.outside))


@dataclass(frozen=True,slots=True)
class Hint:
    indices:tuple
    reason:str


@dataclass(frozen=True,slots=True)
class Frame:
    seq:int
    kind:str
    view:View|None=None
    calls:tuple=()
    observed:Outcome|None=None
    slot:int|None=None

    def wire(self,ch):
        require(number(self.seq,511) and type(self.kind) is str and
                self.kind in ("user","tool","assistant") and type(self.calls) is tuple,"frame")
        if self.kind=="assistant":
            require(self.view is None and self.slot is None and type(self.observed) is Outcome,"action")
            require(len(self.calls)<=MAX_CALLS and all(type(i) is int and i in ch.endpoint.allowed
                                                       for i in self.calls),"approved catalogue")
            self.observed.target(MAX_SLOTS,tuple(ACTIONS_R[i] for i in self.calls))
            data = dict(kind="calls",first=self.calls[0],count=len(self.calls)) if self.calls else dict(kind="reply")
        else:
            require(type(self.view) is View and not self.calls and self.observed is None,"observation")
            self.view.observer()
            if self.kind=="user":
                require(self.slot is None,"no result")
                data = dict(kind="user",mask=0)
            else:
                require(number(self.slot,MAX_CALLS),"result slot")
                data = dict(kind="result",slot=self.slot)
        return encoded(dict(v=1,run=ch.run,seq=self.seq,turn=ch.turn,**data))


class Actor:
    """No SDK, provider metadata or user-visible text. Only per-run positional facts."""
    def __init__(self,models,fit):
        self.models,self.fit = models,fit
        self.h = c.History()
        self.view = View().observer()
        self.event = self.last = "begin"
        self.new_user = False
        self.pending = None

    def forecast(self):
        require(self.pending is None,"already predicted")
        ctx = r.Context(self.view,self.event,self.last,self.new_user)
        self.pending = c.suggest(ctx,self.models)
        j,reason = c.decide(self.h,self.pending,self.fit,c.MAIN)
        candidate = tuple(sorted(self.pending[j]))
        positions(candidate,len(self.view.roster),MAX_SLOTS)
        return Hint(candidate,reason)

    def observe(self,kind,view):
        require(type(view) is View and self.pending is None,"observation state")
        self.view = view.observer()
        self.event = kind
        if kind=="user":
            self.new_user = True

    def answer(self,labels,outcome):
        require(type(outcome) is Outcome and self.pending is not None,"forecast before feedback")
        names = tuple(ACTIONS_R[i] for i in labels)
        target = outcome.target(len(self.view.roster),names)
        self.h = self.h.advance(target,self.pending)
        self.pending = None
        self.last = r.category(set(names))
        self.event = "assistant"
        if r.batch.READ in names:
            self.new_user = False


@dataclass(frozen=True,slots=True,eq=False,repr=False)
class Permit:
    source:str=field(repr=False)
    shadow:str=field(repr=False)


class Local:
    """The extra opt-in is transient and deliberately narrower than a generic host session."""
    def __init__(self,host,tools,models,fit):
        self.endpoint = Endpoint(host,tools)
        require(self.endpoint.domain=="retail" and ACTIONS_R.index(r.batch.READ) in self.endpoint.allowed,
                "registered retail reads")
        self.models,self.fit = models,fit
        self.policy = root([models,fit,self.endpoint.policy])
        self.permits = set()

    def grant(self,source,*,until,approved=False,approve_slots=False):
        require(approved is True and approve_slots is True,"separate slot consent")
        token = self.endpoint.grant(source,SHADOW,until=until,approved=True)
        permit = Permit(source,token)
        self.permits.add(permit)
        return permit

    def revoke(self,permit):
        require(type(permit) is Permit and permit in self.permits,"position permit")
        self.permits.remove(permit)
        return self.endpoint.host.revoke(permit.shadow)

    def start(self,permit,group,trial,*,agent=None):
        require(type(permit) is Permit and permit in self.permits,"position permit")
        channel = self.endpoint.start(permit.source,group,trial,shadow=permit.shadow)
        if agent is not None:
            from .sdk import Live
            return Live(self,channel,agent)
        return Session(self,channel)


class Base:
    def __init__(self,owner,channel):
        self.owner,self.channel = owner,channel
        self.actor = Actor(owner.models,owner.fit)
        self.busy = False
        self.frame = self.reply = None

    def abort(self):
        self.actor = self.frame = self.reply = None
        self.channel.abort()

    @contextmanager
    def approved(self,accepted,terminal=False):
        try:
            require(accepted is True and not self.busy,"declined or nested callback")
            self.busy = True
            with self.channel.guarded():
                require(root([self.owner.models,self.owner.fit,self.owner.endpoint.policy])==self.owner.policy,
                        "policy changed")
                yield
                if not terminal:
                    require(root([self.owner.models,self.owner.fit,self.owner.endpoint.policy])==self.owner.policy,
                            "local policy changed during callback")
                    self.channel.check()
        except BaseException:
            self.abort()
            raise
        finally:
            self.busy = False


class Session(Base):
    def initial(self,*,accepted=False):
        """Only if the assistant, not a user, opens the turn."""
        with self.approved(accepted):
            require(self.channel.phase=="initial","not an opening assistant")
            return self.actor.forecast()

    def push(self,make_frame,*,accepted=False):
        with self.approved(accepted):
            ch = self.channel
            data = make_frame()
            ch.check()
            require(type(data) is Frame,"sanitized frame")
            wire = data.wire(ch)
            if data==self.frame:
                return self.reply
            require(data.seq==ch.seq,"local frame order")
            ch.accept(wire)
            if data.kind=="assistant":
                self.actor.answer(data.calls,data.observed)
            else:
                self.actor.observe(data.kind,data.view)
            self.frame = data
            self.reply = self.actor.forecast() if ch.phase=="assistant" else None
            return self.reply

    def finish(self,*,success,accepted=False):
        try:
            with self.approved(accepted,terminal=True):
                return self.channel.finish(success=success)
        finally:
            self.abort()
