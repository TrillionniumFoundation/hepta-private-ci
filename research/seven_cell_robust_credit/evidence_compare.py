"""Post hoc controls. Compare policies on exactly the same rows, feedback clock, fees and balance."""
from collections import deque
import json
import os
from pathlib import Path
import sys

from quarter_bare import mapped
from sense_prepare import HERE,check,digest,pin
from station_controller import BUDGET,BAD,K,Machine,Q,exposure
from station_data import public
from station_fit import ARMS
from station_online import ACTION,B
from year_clock import outcome

LOCK = "d8b100387b76bef1b98e5382e77b913e9b0e958b3c4855118270fdb75e4132e6"
TICKETS = {"B":"a92a6e31566c78423a37d857023be0a3192713c75579ac30b2d12450818d720a",
           "C":"e31bc8441c3e806cf9ac2b1588ce9c619fa8d2d1945b30e28f1926a8b8c35bcb"}


class Wallet:
    def __init__(self,h):
        self.h = h
        self.available = BUDGET
        self.open = deque()
        self.low = self.advantage = self.paid = self.rejections = 0
        self.before = self.changed = self.positives = self.negatives = 0
        self.first_stuck = None

    def step(self,k,base,want,threshold):
        check(len(self.open)<=1,"clock")
        if self.available<threshold and all(a==b for b,a,_ in self.open) and self.first_stuck is None:
            self.first_stuck = k
        wire = self.h.reserve(self.available,base,want*Q,0)
        check(wire!=BAD,"debit")
        after,flags = divmod(wire,4)
        a = want if self.available>=exposure(want,base) else base
        check(flags==want*2+a and self.available-after==exposure(a,base),"reserve")
        check(self.first_stuck is None or a==base,"no undeclared funds")
        self.open.append((base,a,want))
        self.available = after
        self.paid += a
        self.rejections += want!=a
        self.changed += a!=base

    def mature(self,gain):
        b,a,u = self.open.popleft()
        self.before += (u-b)*gain
        relative = (a-b)*gain
        self.advantage += relative
        self.positives += relative>0
        self.negatives += relative<0
        self.low = min(self.low,self.advantage)
        self.available = self.h.refund(self.available,b,a,gain+1088)
        check(self.available==BUDGET+self.advantage-sum(exposure(y,x) for x,y,_ in self.open),"capital")

    def report(self,n):
        check(not self.open and self.low>=-BUDGET,"floor")
        return dict(uncapped=self.before,delta=self.advantage,buys=self.paid,changed=self.changed,
                    blocked=self.rejections,remaining=0 if self.first_stuck is None else n-self.first_stuck,
                    worst=self.low,positive=self.positives,negative=self.negatives)


def check_kernel(fn):
    count = 0
    for d in range(-4,17):
        for v in range(65):
            for k in range(5):
                for base in (0,1):
                    result = fn(20+d,20,v,base,1-base,k)
                    expected = 1-base if d>0 and v and d*d>=k*k*v else base
                    check(expected==result,"evidence")
                    count += 1
    for i,m in enumerate((1<<25,1<<25,1<<36,1,1,4)):
        args = [0]*6
        args[i] = m+1
        check(fn(*args)==BAD,"bounds")
    return count

def column(h,fn,orders,x,start,parent):
    experts = [0]*K
    # Column zero pools both directions. Columns one and two separate reductions and additions.
    history = [[[0,0,0] for _ in range(3)] for _ in range(K)]
    scope = ("pool","direction")
    wallets = {name:Wallet(h) for name in ["leader","original"]+[s+str(i) for s in scope for i in range(5)]}
    n = len(orders)
    s = max(1,sorted(abs(x[i]-x[i-1]) for i in range(1,168))[83])
    total = 0
    for t in range(n+2):
        if t>=2:
            j = t-2
            pos = start+j
            g = outcome(*x[pos-1:pos+2],s)[2]
            bits,_,_,base,*_ = orders[j]
            total += base*g
            for idx in range(K):
                vote = bits>>idx&1
                experts[idx] += vote*g
                if vote==base:
                    continue
                delta = (vote-base)*g
                for which in (0,1+vote):
                    box = history[idx][which]
                    box[0] += max(delta,0)
                    box[1] += max(-delta,0)
                    box[2] += delta*delta
            for w in wallets.values():
                w.mature(g)
        if t>=n:
            continue
        mask,_,_,base,proposal,actual,leader,_ = orders[t]
        j = experts.index(max(experts))
        check(leader==mask>>j&1 and base==mask>>parent&1,"causal leader")
        threshold = 1088 if parent==0 else 960
        wallets["original"].step(t,base,proposal,threshold)
        check(wallets["original"].open[-1][1]==actual,"old action")
        wallets["leader"].step(t,base,leader,threshold)
        for title,slot in zip(scope,(0,1+leader),strict=True):
            positive,negative,v = history[j][slot]
            diff = positive-negative
            for k in range(5):
                pick = fn(positive,negative,v,base,leader,k)
                check(pick==(leader if diff>0 and v and diff*diff>=k*k*v else base),"filter")
                wallets[title+str(k)].step(t,base,pick,threshold)
    return total,{k:w.report(n) for k,w in wallets.items()}


def run(mode,repo,orders,kernel,ctrl):
    check(digest(HERE/"station_validate.json")==B,"B")
    parent = json.loads((HERE/"station_validate.json").read_bytes())
    file = HERE/("station_stream_"+mode+".json")
    check(digest(file)==TICKETS[mode],"fixed trial")
    expected = json.loads(file.read_bytes())["trial"]
    raw = (orders/"issued").read_bytes()
    check(pin(raw)==expected["actions"],"transcript")
    records = list(ACTION.iter_unpack(raw))
    values = public(repo,int(mode=="C"))
    s = expected["start"]
    check(len(records)==7*(len(values)-1-s),"count")
    h = Machine(ctrl)
    keep = []
    panel = []
    try:
        fn = mapped(kernel,LOCK,"evidence",keep)["evidence_select"]
        tests = check_kernel(fn)
        for j,x in enumerate(zip(*values,strict=True)):
            base = ARMS.index(parent["decisions"][j]["parent"])
            net,table = column(h,fn,records[j::7],x,s,base)
            old = expected["reports"][j]
            check(old["parent"]==net and old["relative"]==table["original"]["delta"] and
                  old["leader"]-net==table["leader"]["uncapped"] and
                  old["proposal"]-net==table["original"]["uncapped"],"references")
            panel.append(table)
    finally:
        h.close()
        for fd in keep:
            os.close(fd)
    summary = {}
    for k in panel[0]:
        rows = [t[k] for t in panel]
        summary[k] = {q:sum(r[q] for r in rows) for q in rows[0] if q!="worst"}
        summary[k].update(wins=sum(r["delta"]>0 for r in rows),worst=min(r["worst"] for r in rows),
                          effects=[r["delta"] for r in rows])
    return dict(code=digest(Path(__file__)),kernel=LOCK,trial=TICKETS[mode],boundary=tests,exploratory=True,
                total=sum(x["parent"] for x in expected["reports"]),summary=summary)


if __name__=="__main__":
    print(json.dumps(run(sys.argv[1],*map(Path,sys.argv[2:])),indent=2,sort_keys=True))
