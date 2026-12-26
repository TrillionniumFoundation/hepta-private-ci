"""A local score vector, expiring imports and an outcome-driven one-peer rule."""
from collections import Counter
from fractions import Fraction as Q
from hashlib import sha256
from struct import Struct

from paid_policy import CABINS,check,rank

WIDTH=96
STEP=48
STEPS=33
HEADER=Struct("<4sBBBB")
SCORES=Struct("<96h")
SIZE=2*HEADER.size+SCORES.size
MODES=("local","all","one","two","three","rotate","choose","zero_local","zero_all","zero_choose")
OFFSETS=(1,2,3)


def slot(q,price):
    check(type(price) is int and price>0 and q[3] in CABINS,"features")
    return 32*CABINS.index(q[3])+min(31,price//25)


def message(t,dst,src,kind):
    check(all(type(x) is int for x in (t,dst,src,kind)) and 1<=t<STEPS and
          dst!=src and src in range(4) and dst in range(4) and kind in (0,1),"address")
    return HEADER.pack(b"LNK1",t,dst,src,kind)


def required(s):
    # Minimum observations capable of producing S=5H-N, 0<=H<=N.
    return 5*max(0,(s+3)//4)-s


def payload(data,t,dst,src):
    check(type(data) is bytes and len(data)==HEADER.size+SCORES.size and
          data[:HEADER.size]==message(t,dst,src,1),"reply")
    row=SCORES.unpack_from(data,HEADER.size)
    check(sum(required(s) for s in row)<=t*STEP,"infeasible history")
    return row


def select(rule,t,utility,blocks):
    check(rule in MODES and type(t) is int and 0<=t<STEPS,"round")
    kind=rule.removeprefix("zero_")
    if not t or kind=="local":
        return ()
    if kind=="all":
        return OFFSETS
    if kind in ("one","two","three"):
        return (("one","two","three").index(kind)+1,)
    if kind=="rotate" or t<=3:
        return ((t-1)%3+1,)
    if t%4==0:
        return ((t//4-1)%3+1,)
    check(kind=="choose" and all(blocks[k]>0 for k in OFFSETS),"coverage")
    return (max(OFFSETS,key=lambda k:Q(utility[k],blocks[k])),)


class Cell:
    def __init__(self,node,rule,seed):
        check(type(node) is int and node in range(4) and rule in MODES and
              type(seed) is int and seed in range(2),"node")
        self.node=node
        self.seed=seed
        self.rule=rule
        self.prior=0 if rule.startswith("zero_") else 4
        self.seen=[0]*WIDTH
        self.wins=[0]*WIDTH
        self.own=[0]*WIDTH
        self.estimate=Counter()
        self.used=Counter()
        self.trace=[]
        self.digest=sha256()
        self.pending=None
        self.time=0
        self.phase="idle"
        self.delivered=set()
        self.links=()
        self.overlays={}
        self.swaps=0
        self.pulls=0
        self.events=[]

    def request(self):
        check(self.phase=="idle" and self.time<STEPS,"request phase")
        links=select(self.rule,self.time,self.estimate,self.used)
        self.swaps+=int(bool(self.links) and self.links!=links)
        self.links=links
        self.phase="sync"
        self.delivered=set()
        return {(self.node+k)%4:message(self.time,self.node,(self.node+k)%4,0) for k in self.links}

    def reply(self,requester,data):
        check(self.phase=="sync" and type(data) is bytes and
              data==message(self.time,requester,self.node,0) and requester not in self.delivered,"request")
        self.delivered.add(requester)
        return message(self.time,requester,self.node,1)+SCORES.pack(*self.own)

    def receive(self,source,data):
        check(self.phase=="sync" and (source-self.node)%4 in self.links
              and source not in self.overlays,"unsolicited")
        self.overlays[source]=payload(data,self.time,self.node,source)
        self.digest.update(message(self.time,self.node,source,0)+data)
        self.pulls+=1

    def begin(self):
        check(self.phase=="sync" and len(self.overlays)==len(self.links),"incomplete exchange")
        self.phase="active"
        self.gain=0
        self.before=len(self.events)

    def decide(self,q,first):
        check(self.phase=="active" and self.pending is None,"phase")
        i=slot(q,first)
        own=self.prior+self.own[i]
        use=own+sum(v[i] for v in self.overlays.values())>0
        probe=not use and rank(q,self.seed)[0]<32
        self.pending=(i,use,probe,int(use)-int(own>0))
        return use,probe,use or probe

    def settle(self,outcome):
        check(self.phase=="active" and self.pending is not None,"feedback")
        i,use,probe,delta=self.pending
        check(type(outcome) is bool if use or probe else outcome is None,"blind")
        self.pending=None
        bonus=0
        if outcome is not None:
            r=5*int(outcome)-1
            self.own[i]+=r
            self.seen[i]+=1
            self.wins[i]+=int(outcome)
            bonus=r*delta*(1 if use else 8)
        self.gain+=bonus
        self.events.append((self.time,delta,bonus))

    def close(self):
        check(self.phase=="active" and not self.pending and len(self.events)-self.before<=STEP,
              "unfinished")
        check(self.own==[5*a-b for a,b in zip(self.wins,self.seen,strict=True)],"local evidence")
        if len(self.links)==1:
            k=self.links[0]
            self.estimate[k]+=self.gain
            self.used[k]+=1
        self.trace.append((self.links,self.gain))
        self.overlays.clear()
        self.time+=1
        self.phase="idle"

    def clear(self):
        check(self.phase=="idle" and not self.overlays and self.time==STEPS,"erase")
        self.seen[:]=self.wins[:]=self.own[:]=[0]*WIDTH
        self.estimate.clear()
        self.used.clear()
        self.events.clear()
        self.trace.clear()
        self.links=()
        self.phase="closed"


def exchange(cells):
    check(tuple(c.node for c in cells)==tuple(range(4)) and len({c.time for c in cells})==1,
          "synchronous membership")
    requests=[c.request() for c in cells]
    paid=0
    for dst,packets in enumerate(requests):
        for src,data in sorted(packets.items()):
            reply=cells[src].reply(dst,data)
            cells[dst].receive(src,reply)
            paid+=len(data)+len(reply)
    for c in cells:
        c.begin()
    check(paid==SIZE*sum(len(c.links) for c in cells),"wire billing")
    return paid
