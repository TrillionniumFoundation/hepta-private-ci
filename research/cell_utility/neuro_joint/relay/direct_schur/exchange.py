"""Paired projected replies with a distinct no-extra replay and one common virtual ceiling."""
from collections import Counter
from time import perf_counter_ns

import numpy as np

from ..direct_history.system import solution
from ..direct_history.wire import acknowledge,pack,unpack
from ..direct_lexical.diagnostic import signal
from ..direct_lexical.wire import attach,broadcast,encode,restore,separate
from ..direct_shrink.metric import IDX,estimate
from ..direct_shrink.schedule import plans,roster
from ..direct_stream.protocol import SCHEDULE,start
from ..model import check
from .exact import P,projected
from .project import EXTRA,audit,choose,install,model,replies,send_direction


REGIMES = ("original","natural","common")
MODES = ("unchanged","fixed","joint","guard")


def allocate(rows,own,seq,seen,actual,virtual,regime):
    check(regime in REGIMES,"regime")
    orders = plans(rows,own,seq,seen,actual,virtual,"common" if regime=="common" else "natural")
    if regime=="original":
        return orders
    for i,order in enumerate(orders):
        credit,quote,_,_,_,_,_,barrier,full = order.ledger
        quote,barrier = quote+EXTRA,barrier+EXTRA
        take = virtual[i]+credit>=barrier
        debit = quote if take else SCHEDULE
        rest = actual[i]+credit-debit
        shadow = virtual[i]+credit-(barrier if take else SCHEDULE)
        check(0<=shadow<=rest,"budget")
        pending = 0 if take else sum(int(c[0]) for c in order.counts)
        order.ledger = [credit,quote,debit,rest,shadow,int(take),pending,barrier,full]
    return orders


def incoming(rows,order,seq,root,state,method):
    t0 = perf_counter_ns()
    vectors = []
    for node in roster(root):
        a,y = rows[node]
        vectors.append(signal(a,y,IDX)[0])
    formed = perf_counter_ns()
    payload = [encode(v,4) for v in vectors]
    messages = [attach(blob,payload[i],i,seq,4) for i,blob in enumerate(order.frames,1)]
    sent = perf_counter_ns()
    signals = [restore(payload[0],4)]
    state += order.counts[0]
    for node,blob in enumerate(messages,1):
        h,v = separate(blob,node,seq,len(IDX),4)
        check(np.array_equal(h,order.counts[node]),"received history")
        state += h
        signals.append(v)
    check(int(state[0])==sum(len(y) for _,y in rows),"admission")
    decoded = perf_counter_ns()
    h = solution(state,P)
    lexical,_ = estimate(rows[root][0][:,65:],int(state[0]),np.sum(signals,axis=0),method)
    fit = perf_counter_ns()
    return h,lexical,sum(map(len,messages)),dict(residual=formed-t0,encode=sent-formed,
                                                  decode=decoded-sent,fit=fit-decoded)


def exchange(rows,sources,order,seq,root,state,mode):
    check(order.ledger[5],"admission")
    h,lexical,up,timing = incoming(rows,order,seq,root,state,mode)
    begin = perf_counter_ns()
    base = unpack(pack(h,8),P,8)
    v,direction = send_direction(lexical,seq)
    dispatched = perf_counter_ns()
    exact = [projected(sources[i],v) for i in roster(root)]
    formed = perf_counter_ns()
    center,radius,replied,encoded = replies(exact,seq)
    received = perf_counter_ns()
    candidates,decision,bounds,solved = choose(state,base,v,center,radius)
    guarded = perf_counter_ns()
    models = {}
    down,ack = set(),set()
    install_times = {}
    for method,parameters in candidates.items():
        t = perf_counter_ns()
        models[method],cost = install(parameters[0],v,parameters[1],seq)
        ready = perf_counter_ns()
        down.add(cost)
        ack.add(acknowledge(seq))
        install_times[method] = [ready-t,perf_counter_ns()-ready]
    check(len(down)==len(ack)==1,"equal frames")
    costs = dict(upload=up,direction=direction,reply=replied,final=down.pop(),ack=ack.pop())
    check(SCHEDULE+sum(costs.values())==order.ledger[2],"projected bill")
    checked = perf_counter_ns()
    record = audit(state,sources,exact,models,v,decision,bounds)
    end = perf_counter_ns()
    timing.update(direction=dispatched-begin,projected=formed-dispatched,reply_encoding=encoded-formed,
                  reply_frames=received-encoded,solve=solved-received,guard=guarded-solved,audit=end-checked)
    return models,costs,record,timing,install_times


def original(rows,order,seq,root,state,mode):
    h,lexical,up,timing = incoming(rows,order,seq,root,state,mode)
    tick = perf_counter_ns()
    b,v,down = broadcast(h,lexical,4,seq)
    models = {"previous":model(b,v,1.)}
    ready = perf_counter_ns()
    ack = acknowledge(seq)
    costs = dict(upload=up,final=down,ack=ack)
    check(sum(costs.values())+SCHEDULE==order.ledger[2],"original bill")
    return models,costs,None,timing,{"previous":[ready-tick,perf_counter_ns()-ready]}


class Case:
    def __init__(self,root,regime):
        self.root,self.regime = root,regime
        self.modes = ("previous",) if regime=="original" else MODES
        self.shared = {name:start().astype(float) for name in self.modes}
        self.local = {name:[v]*8 for name,v in self.shared.items()}
        self.state = np.zeros(P*(P+3)//2,"<i8")
        self.outputs = {name:[] for name in self.modes}
        self.ledger,self.events = [],[]
        self.cost,self.clock = Counter(),Counter()
        self.times = {name:Counter() for name in self.modes}

    def predict(self,design):
        output = {}
        for name in self.modes:
            start_time = perf_counter_ns()
            p = np.concatenate([np.clip(a@self.shared[name],0.,1.) for a in design])
            q = np.concatenate([np.clip(a@w,0.,1.) for a,w in zip(design,self.local[name],strict=True)])
            self.times[name]["predict"] += perf_counter_ns()-start_time
            output[name] = p,q
        return output

    def update(self,answers,labels,rows,sources,order,seq,method):
        from ..direct_personal.edit import dual
        self.cost.update(schedule=SCHEDULE)
        self.clock.update(pricing=order.pricing)
        self.ledger.append(order.ledger)
        if order.ledger[5]:
            if self.regime=="original":
                result = original(rows,order,seq,self.root,self.state,method)
            else:
                result = exchange(rows,sources,order,seq,self.root,self.state,method)
            self.shared,costs,record,timing,transfer = result
            self.cost.update(costs)
            self.clock.update(timing)
            if record is not None:
                self.events.append(record)
            for name,(transfer_time,receipt) in transfer.items():
                self.times[name].update(installation=transfer_time,receipt=receipt)
        for name in self.modes:
            self.outputs[name].append((*labels,*answers[name]))
            t = perf_counter_ns()
            self.local[name] = [dual(a,y,self.shared[name]) for a,y in rows]
            self.times[name].update(edit=perf_counter_ns()-t)
