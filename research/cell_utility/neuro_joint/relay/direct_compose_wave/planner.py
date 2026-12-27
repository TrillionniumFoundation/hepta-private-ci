"""Suspend each group at precisely its next observable request."""
from struct import unpack
from ..direct_repeated.study import check
from ..direct_compose_needed.request import alternatives,distinguish,dispatch,PAIRS
from ..direct_compose_needed.replay import provider
from ..direct_compose_loop.wire import GET,ACK,DECISION

OPEN = 0
RULE = "state_normal"


def plan(ctrl,order,lengths):
    meta,states = {},{}
    i = order[0]
    for depth in range(3):
        check(i not in meta,"duplicate")
        data = yield i,OPEN
        meta[i] = unpack(">BBB",data[:3])
        if meta[i][1]:
            lengths[i], = unpack(">I",data[3:])
        else:
            check(len(data)==3,"metadata")
        while True:
            choices = {s:ctrl.forced(RULE,meta,s) for s in alternatives(meta,lengths,states)}
            actions = set(choices.values())
            if len(actions)==1:
                answer = actions.pop()
                if answer is not None:
                    check(answer in meta,"winner")
                    return tuple(meta),answer
                break
            if not states:
                need = distinguish(choices,ctrl.order)
            else:
                peers = {k for j,pair in enumerate(PAIRS)
                         if {s[j] for s in choices}=={0,1} for k in pair}
                need = [k for k in ctrl.order if k in peers and k not in states]
            check(0<len(need)<=2,"cannot distinguish")
            for k in need:
                check(k in lengths and k not in states,"state request")
                states[k] = yield k,GET
                check(len(states[k])==lengths[k],"size")
        if depth==0:
            i = order[1](meta[i])
        elif depth==1:
            i = 3-sum(meta)
    raise ValueError("unfinished")


class Task:
    def __init__(self,index,ctrl,order):
        check(0<=index<DECISION,"index")
        self.index = index
        self.sizes = {}
        self.events = []
        self.answer = None
        self.plan = plan(ctrl,order,self.sizes)
        self.pending = next(self.plan)

    def advance(self,data):
        check(self.pending is not None,"already closed")
        peer,kind = self.pending
        self.events.append((peer,kind,data))
        commands = [(peer,ACK)] if kind==GET else []
        try:
            self.pending = self.plan.send(data)
        except StopIteration as end:
            self.pending = None
            self.answer = end.value
            active,winner = end.value
            commands.extend((i,DECISION+winner) for i in active)
        return commands


def reference(ctrl,order,group):
    """Original synchronous routine, including every returned byte."""
    events = []
    serve = provider(group)
    def ask(i,step):
        check(step in ("attached","raw"),"unexpected step")
        data = serve(i,step)
        events.append((i,OPEN if step=="attached" else GET,data))
        return data
    active,winner,bill = dispatch(ctrl,RULE,"attached",order,ask)
    return events,(active,winner),bill
