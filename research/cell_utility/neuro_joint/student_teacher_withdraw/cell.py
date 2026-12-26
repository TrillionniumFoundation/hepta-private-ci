"""Simulated opt-in position learning with local calibration. Single-process trusted harness."""
from collections import Counter,defaultdict
from dataclasses import dataclass
from fractions import Fraction as F

from host.adapter.receiver import MAX_CALLS
from prefix import encoded
from stream_owner import require
from ..student_teacher_calibrated import train as t
from ..student_teacher_shadow import session as s

l,r,c = t.l,t.r,t.c
MASKS = (1,2,4,7)
RULES = l.RULES


@dataclass(frozen=True,slots=True,repr=False,eq=False)
class Permit:
    slot:int


def positions(task,frames):
    """Keep only preceding position context and observed answer for each assistant turn."""
    view = s.View().observer()
    event = last = "begin"
    waiting = set()
    user = False
    result = []
    for j,frame in enumerate(frames):
        require(type(frame) is s.Frame and frame.seq==j and s.number(j,511) and
                type(frame.calls) is tuple and type(frame.kind) is str,"position input")
        if frame.kind=="assistant":
            require(not waiting and event!="assistant" and type(frame.observed) is s.Outcome and
                    frame.view is None and frame.slot is None and len(frame.calls)<=MAX_CALLS and
                    all(s.number(i,len(s.ACTIONS_R)) and i>0 for i in frame.calls),"turn")
            names = tuple(s.ACTIONS_R[i] for i in frame.calls)
            ctx = r.Context(view,event,last,user)
            target = frame.observed.target(len(view.roster),names)
            result.append(r.Turn(task,ctx,target))
            last = r.category(set(names))
            if r.batch.READ in names:
                user = False
            waiting = set(range(len(names)))
        else:
            require(not frame.calls and frame.observed is None and type(frame.view) is s.View,"view")
            if frame.kind=="user":
                require(frame.slot is None and not waiting and (event=="begin" or (event=="assistant" and last=="speech")),"user")
                user = True
            else:
                require(frame.kind=="tool" and s.number(frame.slot,MAX_CALLS)
                        and frame.slot in waiting,"output")
                waiting.remove(frame.slot)
            view = frame.view.observer()
        event = frame.kind
    require(not waiting and result,"incomplete")
    return tuple(result)


def projection(packets,models):
    # Every local fine context is represented, even when its moment vector is zero.
    keys = sorted({k for p in packets for k,_ in p.states if "." in k})
    return tuple((k,tuple(RULES.index(models[i].get(k,models[i].get(k.split(".")[0],"none")))
                          for i in MASKS)) for k in keys)


def summarize(local,request):
    """Per-device grouping from local records and a projection of the leave-one-out fit."""
    programs = dict(request)
    data = defaultdict(lambda:[F(0)]*4)
    for trials in local.values():
        sizes = Counter(turn.task for trial in trials for turn in trial)
        for trial in trials:
            h = c.History()
            for turn in trial:
                coarse,options = r.batch.options(turn.context.observed)
                codes = programs[turn.context.state(coarse)]
                actions = tuple(options[RULES[i]] for i in codes)+(frozenset(),)
                if h.seen>=2:
                    pool = actions[c.POOL]
                    y = turn.target
                    for i in c.ALTS:
                        acts = actions[i]
                        if acts==pool:
                            continue
                        key = c.features(h,actions,i,False)
                        hits = int(bool(y))*((acts==y)-(pool==y))
                        extra = len(acts-y)-len(pool-y)
                        denom = 3*len(sizes)*sizes[turn.task]
                        for j,v in enumerate((1,hits-extra,extra,hits)):
                            data[key][j] += F(v,denom)
                h = h.advance(turn.target,actions)
    return {k:tuple(v) for k,v in sorted(data.items())}


class Device:
    """Separate simulation grant for ephemeral retention and local recalibration."""
    def __init__(self,slot):
        require(s.number(slot,26),"slot")
        self.slot = slot
        self.ticket = None
        self.local = defaultdict(list)
        self.seen = set()
        self.state = "new"
        self.busy = False

    def grant(self,*,positions=False,retain=False,aggregate=False,calibrate=False):
        require(self.state=="new" and positions is retain is aggregate is calibrate is True,
                "explicit position training, retention, summary and calibration approvals")
        self.ticket = Permit(self.slot)
        self.state = "collect"
        return self.ticket

    def valid(self,ticket,state):
        if type(ticket) is not Permit or ticket is not self.ticket or self.state!=state:
            raise PermissionError("independent position grant required")

    def record(self,ticket,source,task,trial,make_frames,terminal,*,approved=False):
        self.valid(ticket,"collect")
        require(approved is True and not self.busy and type(source) is str and source in l.SOURCES and
                s.number(task,256) and s.number(trial,4),"trial authorization")
        key = source,task,trial
        require(key not in self.seen,"already handled")
        def authorized():
            self.valid(ticket,"collect")
            it = iter(make_frames())
            end = object()
            while True:
                self.valid(ticket,"collect")
                frame = next(it,end)
                self.valid(ticket,"collect")
                if frame is end:
                    return
                yield frame
        self.busy = True
        try:
            rows = positions(task,authorized())
            self.valid(ticket,"collect")
            success = terminal()
            self.valid(ticket,"collect")
            require(type(success) is bool,"terminal")
            self.seen.add(key)
            if success:
                self.local[source].append(rows)
                return len(rows)
            return 0
        finally:
            self.busy = False

    def seal(self,ticket):
        self.valid(ticket,"collect")
        require(not self.busy and self.local,"empty or active")
        packets = tuple(l.local(self.slot,name,[row for trial in trials for row in trial])
                        for name,trials in sorted(self.local.items()))
        self.state = "sealed"
        return packets

    def answer(self,ticket,request):
        self.valid(ticket,"sealed")
        require(type(request) is tuple and all(type(k) is str and type(v) is tuple
                and len(v)==len(MASKS) and all(s.number(i,len(RULES)) for i in v)
                for k,v in request),"projected rules")
        return summarize(self.local,request)

    def revoke(self,ticket):
        if type(ticket) is not Permit or ticket is not self.ticket:
            raise PermissionError("unknown permit")
        self.state = "closed"
        self.local.clear()
        self.seen.clear()
        self.ticket = None


def combine(messages):
    grouped = defaultdict(dict)
    for slot,terms in messages.items():
        for key,values in terms.items():
            grouped[key][slot] = values
    accepted = {}
    for key,items in grouped.items():
        choice = c.qualify(key,items,False)
        if choice:
            accepted[key] = choice
    return dict(groups=len(grouped),accepted=accepted)


def payload(slot,request,reply):
    return len(encoded([slot,request])),len(encoded([slot,{k:[str(x) for x in v] for k,v in reply.items()}]))


def assemble(bank,devices,cache):
    """Return no fitted calibration unless every changed local answer is recomputed."""
    fresh = {}
    counts = Counter()
    active = {i for i,_ in bank.active}
    for slot in sorted(active):
        device,ticket = devices[slot]
        device.valid(ticket,"sealed")
        require(ticket.slot==slot,"device binding")
        others = {k:v for k,v in bank.active.items() if k[0]!=slot}
        fold = l.Ledger(others)
        for packet in others.values():
            require(fold.receive(packet),"fold")
        packets = tuple(v for k,v in bank.active.items() if k[0]==slot)
        request = projection(packets,l.model(fold.tables()))
        reuse = slot in cache and cache[slot][2] is ticket and cache[slot][0]==request
        if reuse:
            reply = cache[slot][1]
            counts["reused"] += 1
        else:
            reply = device.answer(ticket,request)
            counts["contacts"] += 1
            if slot in cache and cache[slot][1]!=reply:
                counts["changed"] += 1
        require(type(reply) is dict,"missing authorized device")
        req,res = payload(slot,request,reply)
        counts["all_requests"] += req
        counts["all_replies"] += res
        if not reuse:
            counts["requests"] += req
            counts["replies"] += res
        fresh[slot] = request,reply,ticket
    for slot in fresh:
        device,ticket = devices[slot]
        device.valid(ticket,"sealed")
        require(ticket is fresh[slot][2],"changed permit")
    return fresh,counts
