"""Independent scalar reconstruction, restricted evidence family and B to C decision."""
from collections import Counter
from fractions import Fraction
import json
from math import isqrt
from pathlib import Path
import sys

from overlap import GRID,Overlap,Program,Q
from sense_prepare import HERE,check,digest,pin
from station_data import START
from station_fit import ARMS
from traffic_judge import NAMES,observations,score,specialists
from traffic_policy import WIRE
from transfer_policy import ARCS,DETAIL,MODES,PLAN
from transfer_stream import NEW,code,members
from transfer_tree import Account,Brute,key,radius
from year_clock import outcome

B,C = NEW
REFERENCES = ("parent","leader_budget","move_first","wide")
THRESHOLD = 320


class Evidence:
    def __init__(self,program):
        self.obj = Overlap(program,THRESHOLD)
        self.terms = [(1<<40,0)]*6
        self.peak = 0
        self.first = None
        self.diff = self.n = 0

    def add(self,d):
        self.n += 1
        self.obj.update(d)
        self.diff += d
        if d or self.n==1:
            total = 0
            for i,(m,e) in enumerate(self.terms):
                q = 2048<<i
                scaled = m*(q+d)//q
                shift = scaled.bit_length()-41
                word = scaled>>shift if shift>=0 else scaled<<(-shift)
                self.terms[i] = word,e+shift
                power = e+shift+8
                total += isqrt(word<<power if power>=0 else word>>(-power))
            self.latest = min(self.obj.line,total)
            self.peak = max(self.peak,self.latest)
            if self.first is None and self.latest==self.obj.line:
                self.first = self.n
        check(self.terms==self.obj.cells and self.latest==self.obj.score,"scalar product and root")

    def audit(self):
        x = self.obj.result()
        check((x["n"],x["net"],x["peak"],x["first"])==(self.n,self.diff,self.peak,self.first),"evidence path")
        return x


def row_score(meta,x,item,file,train,tests):
    t = item["trial"]
    check(meta==item["meta"] and pin(b"".join(v.to_bytes(8,"little",signed=True) for v in x))==t["source"],"data")
    controls = score(x,item,file,train)
    branch = file.with_suffix(".choices")
    check(digest(branch)==t["detail"],"saved choices")
    data,gains = observations(x)
    votes = specialists(data,train).tolist()
    r = 2*len(x)//5-START
    s = max(1,sorted(abs(x[i]-x[i-1]) for i in range(1,168))[83])
    p = ARMS.index(t["parent"])
    g = [outcome(*x[i-1:i+2],s)[2] for i in (START-2,START-1)]+gains
    step = [abs(x[i-1]-x[i-2]) for i in range(START,len(x)-1)]
    paths = [key(v,s,votes[i],g[i]) for i,v in enumerate(step)]
    plain = list(WIRE.iter_unpack(file.read_bytes()))
    extra = list(DETAIL.iter_unpack(branch.read_bytes()))
    check(len(extra)==len(paths) and not any(any(rec) for rec in extra[:r]),"frames")
    trees = {k:Brute(k) for k in MODES}
    counts = {k:Counter() for k in MODES}
    accounts = {k:[Account() for _ in ARCS] for k in MODES}
    def settle(i):
        for k,obj in trees.items():
            start = obj.best.get((),0)
            end = obj.credit(paths[i],votes[i][p],gains[i])
            if i>=r:
                counts[k]["best"] += end-start
    for i in range(r-1):
        settle(i)
    previous = None
    for i in range(r,len(gains)):
        if i>=r+2:
            settle(i-2)
        b = votes[i][p]
        gain = gains[i]
        span = radius(step[i],s)
        check(span==extra[i][0] and abs(gains[i-1]+64)<=span,"attainable range")
        order = {}
        for m,k in enumerate(MODES):
            want,prob,bound = trees[k].predict(paths[i],b,previous,span)
            act = [a.settle(w,b,gain) for a,w in zip(accounts[k],want,strict=True)]
            check(extra[i][1+9*m:10+9*m]==(*act,*want,prob),"tree, demand, budget")
            order[k] = act[1]
            counts[k].update(n=1,parent=b*gain,mixed=prob*gain,certificate=bound,
                             ceil_error=(want[1]-act[1])*gain)
        refs = [b,plain[i][5],order["move_first"],votes[i][8]]
        for k,a in zip(REFERENCES,refs,strict=True):
            tests[k].add((order["keep"]-a)*gain)
        previous = paths[i],b
    settle(len(gains)-2)
    settle(len(gains)-1)
    stats = {}
    for k,row in accounts.items():
        for a,j in zip(row,ARCS,strict=True):
            counts[k][j] = a.net
            counts[k][j+"_shadow"] = a.unlimited
            counts[k][j+"_changed"] = a.changed
            counts[k][j+"_vetoes"] = a.blocks
            if k=="keep" or j=="risk":
                name = k if j=="risk" else "keep_"+j
                stats[name] = dict(net=a.net,buys=a.count,changed=a.changed,low=a.worst,blocked=a.blocks)
        check(dict(counts[k])==t["decisions"][k],"accounting")
    controls["scores"].update(stats)
    controls["uniform"] = list(Fraction(stats["keep"]["buys"]*sum(gains[r:]),len(gains)-r).as_integer_ratio())
    return controls


def audit(mode,repo,train,folder,program,source):
    dataset = json.loads(source.read_bytes())
    check(dataset["mode"]==mode and dataset["plan"]==PLAN==digest(HERE/"BRANCH_TRANSFER_PLAN.md")
          and dataset["code"]==code(),"fixed source")
    tests = {k:Evidence(program) for k in REFERENCES}
    rows = [row_score(meta,x,item,folder/str(i),train,tests)
            for i,((meta,x),item) in enumerate(zip(members(mode,repo),dataset["rows"],strict=True))]
    totals = {k:{a:sum(z["scores"][k][a] for z in rows) for a in ("net","buys","changed")}
              for k in rows[0]["scores"]}
    evidence = {k:v.audit() for k,v in tests.items()}
    net = totals["keep"]["net"]
    gains = {k:net-v["net"] for k,v in totals.items() if k!="keep"}
    check(all(evidence[k]["net"]==gains[k] for k in REFERENCES),"endpoints")
    wins = sum(z["scores"]["keep"]["net"]>z["scores"]["parent"]["net"] for z in rows)
    uniform = sum(Fraction(*z["uniform"]) for z in rows)
    steps = sum(z["n"] for z in rows)
    checks = dict(economic=all(gains[k]>0 for k in (*NAMES,"move_first")),uniform=net>uniform,
                  majority=wins*2>len(rows),evidence=all(v["passed"] for v in evidence.values()))
    passed = all(checks.values()) if mode in NEW else None
    follow = None
    if mode==C:
        receipt = HERE/f"transfer_judge_{B}.json"
        prior = json.loads(receipt.read_bytes())
        check(prior["mode"]==B and prior["source"]==digest(HERE/f"transfer_stream_{B}.json")
              and prior["plan"]==PLAN and prior["passed"]==all(prior["checks"].values()),"B decision")
        selected = "keep" if prior["passed"] else "parent"
        follow = dict(prior=digest(receipt),selected=selected,score=totals[selected]["net"],
                      relative_to_keep=totals[selected]["net"]-net,transfer=passed and prior["passed"])
    return dict(mode=mode,plan=PLAN,source=digest(source),totals=totals,difference=gains,
                uniform=list(uniform.as_integer_ratio()),wins=wins,n=steps,series=rows,
                evidence=evidence,denominator=GRID*len(Q),checks=checks,passed=passed,follow=follow)


if __name__=="__main__":
    kernel = Program(Path(sys.argv[5]))
    try:
        report = audit(sys.argv[1],*map(Path,sys.argv[2:5]),kernel,Path(sys.argv[6]))
        print(json.dumps(report,sort_keys=True,indent=2))
    finally:
        kernel.close()
