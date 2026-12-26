"""Online shadow decisions with distinct feedback and episode accounts.

All amounts are in fifths. A caller cannot supply a label before a proposal.
This module has no environmental action interface.
"""
from collections import Counter

POLICIES=("ut","reply","limit","learn","reset","role","name","single","both")
ADAPTIVE=frozenset(("learn","reset","role","name","single","both"))
CAPPED=frozenset(("limit","reset","role","name","single","both"))
BALANCE=2


def require(test,reason):
    if not test:
        raise ValueError(reason)


def value(name,label):
    return 0 if name==0 else (4 if name==label else -1)


def addr(mode,role,name):
    return (0 if mode in ("single","name") else role,0 if mode in ("single","role") else name)


class Online:
    def __init__(self,policy):
        require(policy in POLICIES,"policy")
        self.mode=policy
        self.adaptive=policy in ADAPTIVE
        self.cap=policy in CAPPED
        self.table=Counter()
        self.clock=0
        self.pending=None
        self.live=False
        self.ledger=Counter()
        self.minimum=0
        self.calls=Counter()
        self.correct=Counter()
        self.done=False
        self.reversed=0

    def start(self):
        require(not self.done and not self.live and not self.pending,"unsettled")
        self.live=True
        self.balance=BALANCE
        self.low=0
        self.epoch=self.clock
        if self.mode=="reset":
            require(not self.table,"prior state")

    def offer(self,role,name):
        require(self.live and self.pending is None,"phase")
        require(type(role) is int and role in (0,1) and type(name) is int and 0<=name<=13,"input")
        key=addr(self.mode,role,name)
        willing=bool(name) and self.mode!="reply" and (not self.adaptive or self.table[key]>0)
        blocked=willing and self.cap and self.balance==0
        proposal=name if willing and not blocked else 0
        self.pending=(key,name,willing,blocked,proposal)
        return proposal

    def observe(self,label):
        require(self.live and self.pending is not None,"phase")
        require(type(label) is int and 0<=label<=14,"label")
        key,name,willing,blocked,proposal=self.pending
        self.pending=None
        r=value(name,label)
        paid=value(proposal,label)
        self.clock+=1
        self.balance+=paid
        self.low=min(self.low,self.balance-BALANCE)
        self.ledger["fifths"]+=paid
        self.ledger["hits"]+=int(proposal==label)
        if proposal:
            self.ledger["calls"]+=1
            self.ledger["correct"]+=int(proposal==label)
            self.ledger["false"]+=int(not label)
            self.ledger["wrong"]+=int(label>0 and label!=proposal)
        elif label:
            self.ledger["miss"]+=1
        if blocked:
            self.ledger["blocked"]+=1
            self.ledger["foregone"]+=r
            self.ledger["foregone_hits"]+=int(name==label)
        if self.adaptive and name:
            prior=self.table[key]
            self.table[key]+=r
            self.calls[key]+=1
            self.correct[key]+=int(name==label)
            gap=max(0,prior+r)-max(0,prior)-(r if willing else 0)
            require(0<=gap<=4 and (gap==0 or (prior<=0<prior+r and r==4)),"positive part")
            self.ledger["gap"]+=gap
            self.ledger["crossings"]+=int(gap>0)
            self.ledger["updates"]+=1
        require(not self.cap or self.balance>=0,"balance")

    def erase(self):
        settled={k:5*self.correct[k]-c for k,c in self.calls.items()}
        require(dict(self.table)==settled,"source totals")
        self.ledger["oracle"]+=sum(max(0,x) for x in self.table.values())
        self.ledger["addresses"]+=len(self.table)
        for key,v in settled.items():
            self.table[key]-=v
        require(not any(self.table.values()),"subtraction")
        self.table.clear()
        self.calls.clear()
        self.correct.clear()
        self.reversed+=1

    def end(self):
        require(self.live and not self.pending and self.clock>self.epoch,"episode")
        self.live=False
        gain=self.balance-BALANCE
        self.minimum=min(self.minimum,self.low)
        self.ledger["episodes"]+=1
        self.ledger["losing"]+=int(gain<0)
        self.ledger["positive"]+=int(gain>0)
        self.ledger["zero_balance"]+=int(self.low<=-BALANCE)
        if self.mode=="reset":
            self.erase()
        return gain

    def result(self):
        require(not self.done and not self.live and not self.pending and self.clock>0,"collection")
        self.done=True
        if self.adaptive and self.mode!="reset":
            self.erase()
        l=self.ledger
        if self.adaptive:
            require(l["fifths"]+l["foregone"]+l["gap"]==l["oracle"],"accounting")
        require(l["fifths"]==5*l["correct"]-l["calls"] and
                l["calls"]==l["correct"]+l["false"]+l["wrong"] and
                self.clock==l["hits"]+l["false"]+l["wrong"]+l["miss"],"outcomes")
        require(not self.cap or self.minimum>=-BALANCE,"prefix")
        return {**{k:l[k] for k in (
            "fifths","calls","correct","false","wrong","hits","miss","blocked","foregone",
            "foregone_hits","updates","gap","crossings","oracle","addresses","episodes","losing",
            "positive","zero_balance")},"n":self.clock,"floor":self.minimum,"subtractions":self.reversed}
