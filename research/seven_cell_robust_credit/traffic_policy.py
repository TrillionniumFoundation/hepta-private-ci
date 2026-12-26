"""One active stream, one immutable menu, first-period choice and second-period evidence."""
from collections import deque
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import sys
from numpy.random import PCG64

from evidence_compare import LOCK as GATE
from quarter_bare import mapped
from sense_prepare import HERE,check,digest,dump
from stack_live import Stack
from station_controller import Account,BUDGET,Machine,Q,exposure
from station_data import Column,LOCK,ROW,STACK,START
from station_fit import ARMS
from station_online import B,SEED,issue_features
from station_validate import Model

PLAN = "9b8852844e3a098ac688d02f238c73c66d05944154fe1db5a15200db17d56c76"
OFFER = struct.Struct("<q")
# mask, leader index, base, raw lead, mixture, leader with budget, pool, direction, both raw proposals,
# available balances of the latter three accounts
WIRE = struct.Struct("<10B3I")
CONTRACT = ("leader_budget","pool","direction")


class Owner:
    def __init__(self,api,h,gate):
        self.api = api
        self.h = h
        self.gate = gate
        self.queue = deque()
        self.parents = [0]*8
        self.reference = None
        self.totals = [0]*8
        self.moments = [[[0,0,0] for _ in range(3)] for _ in range(8)]
        self.cash = [BUDGET]*3
        self.received = 0
        self.pay = [0]*3
        self.changes = [0]*3
        self.blocks = [0]*3
        self.worst = [0]*3
        self.random = PCG64(SEED)
        self.original = Account(h)

    def elect(self,n):
        check(self.reference is None and not self.queue and n>0,"freeze")
        j = 0
        for k in range(1,8):
            x,y = n*1024-self.parents[j],n*1024-self.parents[k]
            better = self.api.f["lineage_pick"](x,0,y,0,0)
            check(better==int(y<x),"choice")
            if better:
                j = k
        self.reference = j

    def propose(self,t,votes):
        check(self.reference is not None and self.received==max(0,t-1) and len(self.queue)<=1,"order")
        j = self.totals.index(max(self.totals))
        b,w = votes[self.reference],votes[j]
        uncut = [w]
        for idx in (0,1+w):
            plus,minus,ss = self.moments[j][idx]
            proposed = self.gate(plus,minus,ss,b,w,2)
            check(proposed in (0,1),"threshold")
            uncut.append(proposed)
        actual = []
        for i,proposal in enumerate(uncut):
            value = self.h.reserve(self.cash[i],b,proposal*Q,0)
            rest,bits = divmod(value,4)
            a = bits&1
            check(bits>>1==proposal and self.cash[i]-rest==exposure(a,b),"charge")
            self.cash[i] = rest
            self.changes[i] += a!=b
            self.blocks[i] += a!=proposal
            actual.append(a)
        item = self.original.issue(t,votes,b,int(self.random.random_raw())&4095)
        check(item.leader==w,"timing")
        self.queue.append((t,votes,b,actual))
        return j,b,w,item.actual,*actual,*uncut[1:],*self.cash

    def settle(self,k,g):
        check(self.queue and self.queue[0][0]==k==self.received,"maturity")
        _,votes,b,actual = self.queue.popleft()
        for j,x in enumerate(votes):
            self.totals[j] += x*g
            if x!=b:
                d = (x-b)*g
                for ix in (0,1+x):
                    acc = self.moments[j][ix]
                    acc[0] += max(0,d)
                    acc[1] += max(0,-d)
                    acc[2] += d*d
        for i,a in enumerate(actual):
            self.cash[i] = self.h.refund(self.cash[i],b,a,g+1088)
            self.pay[i] += (a-b)*g
            waiting = sum(exposure(rows[i],parent) for _,_,parent,rows in self.queue)
            check(self.cash[i]==BUDGET+self.pay[i]-waiting,"reserve balance")
            self.worst[i] = min(self.worst[i],self.pay[i])
        self.original.settle(k+2,g)
        self.received += 1


def stream(train,api,h,gate,cost,n):
    check(450<=n<=30000 and digest(HERE/"TRAFFIC_PLAN.md")==PLAN,"traffic study")
    limit = n*2//5
    check(digest(HERE/"station_validate.json")==B and api.lock==STACK,"frozen")
    spec = json.loads((HERE/"station_validate.json").read_bytes())
    models = {name:Model(api,train/"fit",name) for name in ARMS[2:]}
    check(all(m.ticket==spec["report"][k]["ticket"] for k,m in models.items()),"immutable models")
    received,emitted,states = sha256(),sha256(),sha256()
    inp,output = sys.stdin.buffer,sys.stdout.buffer
    def read():
        raw = inp.read(OFFER.size)
        check(len(raw)==OFFER.size,"synchronous input")
        received.update(raw)
        return OFFER.unpack(raw)[0]
    col = Column([read() for _ in range(START)],api,cost)
    owner = Owner(api,h,gate)
    pending = {}
    for t in range(START,n-1):
        check(len(col.x)==t,"incoming time")
        if t==limit:
            check(not pending,"all prefix credits known")
            owner.elect(limit-1-START)
        raw = col.snapshot()
        states.update(ROW.pack(0,t,0,0,*raw))
        features = issue_features(raw,t)
        bits = (0,1)+tuple(m.tree.evaluate(features[k])[1] for k,m in models.items())
        mask = sum(v<<j for j,v in enumerate(bits))
        if t<limit:
            if t<limit-1:
                pending[t] = bits
            wire = WIRE.pack(mask,*([0]*12))
        else:
            wire = WIRE.pack(mask,*owner.propose(t-limit,bits))
        emitted.update(wire)
        output.write(wire)
        output.flush()
        gain = col.advance(read())
        if t-1 in pending:
            for j,v in enumerate(pending.pop(t-1)):
                owner.parents[j] += gain*v
        elif t>limit:
            owner.settle(t-limit-1,gain)
    owner.settle(n-limit-2,col.advance(read()))
    check(not inp.read(1) and not owner.queue and owner.received==n-limit-1,"all paid")
    for model in models.values():
        model.tree.verify()
    proof = owner.original.report()
    return dict(n=n,cut=limit,init=owner.parents,parent=ARMS[owner.reference],source=received.hexdigest(),
                states=states.hexdigest(),issued=emitted.hexdigest(),settled=owner.received,arms=owner.totals,
                relative=owner.pay,worst=owner.worst,changes=owner.changes,blocks=owner.blocks,
                original=proof["actual"])


def run(stack,credit,controller,threshold,train,n):
    owned = []
    api = Stack(stack)
    h = Machine(controller)
    try:
        fn = mapped(credit,LOCK,"year",owned)["year_credit"]
        gate = mapped(threshold,GATE,"evidence",owned)["evidence_select"]
        item = stream(train,api,h,gate,fn,n)
        sys.stdout.buffer.write(dump(item))
    finally:
        api.close()
        h.close()
        for fd in owned:
            os.close(fd)


if __name__=="__main__":
    run(*map(Path,sys.argv[1:6]),int(sys.argv[6]))
