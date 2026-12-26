"""Finite deterministic lower envelopes. All coordinates are exact integers or rational points."""
from dataclasses import dataclass
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import sys

from . import history as h

check,G,HERE,prior,t=h.check,h.G,h.HERE,h.prior,h.t
H,O,I,S=h.m.KINDS
PREC=10**18
PRICES={"free":(0,0,1),"low":(1,1,64),"main":(10,10,64),"upfront":(10,10,1),"high":(50,50,64)}
PROBES=(0,1,5,10,25,50,75,90,99,100)
CONTROLS=(0,15,240,255)
FILES=("PLAN.md","history.py","history.json","envelope.py","test_envelope.py",
       "../student_teacher_invariance/transfer.json","../student_teacher_renewal/results.json",
       "../student_teacher_pilot/price.json","../student_teacher_duo/audit.json")


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def floor(x):
    return x.numerator//x.denominator


def ceil(x):
    return -floor(-x)


@dataclass(frozen=True)
class Price:
    wire:Q
    cpu:Q
    periods:int
    report:Q
    change:Q

    def deployment(self,mask):
        if mask==0:
            return Q(0)
        charge=24+int(mask not in (15,255))
        return charge*self.wire/self.periods+self.cpu*Q(64,10**6)

    def flow(self,lo,hi,fields):
        # Condition on admission to a retry. Physical before/after slots partition cooperation.
        send=self.report*self.cpu+self.wire*Q(145,48)
        step=self.change*self.cpu
        triples=[(lo-step,fields["given_before"]),(hi-step,fields["given_after"]),(-send,fields["given_sent"])]
        def endpoint(k):
            return sum(c*v[k^int(c<0)] for c,v in triples)/G
        low,high=endpoint(0),endpoint(1)
        check(low<=high)
        return floor(low*PREC),ceil(high*PREC)


def count(masses,entry):
    check(len(masses)==8 and all(0<=x<=y<=G for x,y in masses))
    lows=[0]*256
    highs=[0]*256
    for i in range(1,256):
        fixed=i&(i-1)
        bit=(i^fixed).bit_length()-1
        low,high=masses[bit]
        lows[i]=lows[fixed]+low
        highs[i]=highs[fixed]+high
    # Intersect each subset with the complement inferred from the published total.
    output=[]
    for i in range(256):
        a=max(lows[i],entry[0]-highs[255-i])
        b=min(highs[i],entry[1]-lows[255-i])
        check(0<=a<=b<=G)
        output.append((a,b))
    return output


@dataclass
class Scenario:
    first:str
    second:str
    cut:int
    mass:list
    fields:dict

    def good(self,wide):
        return self.first in (I,S) and self.second in (H,O) and (self.cut<=32 if wide else self.cut==32)

    def key(self):
        return [self.first,self.second,self.cut]


def scenarios(snapshot):
    check(snapshot["files"]==h.identity() and snapshot["grid"]==G and tuple(snapshot["names"])==h.NAMES)
    data=prior.b.read("renewal","results")
    check(data["files"]==prior.identity() and tuple(data["columns"])==prior.COLUMNS)
    cases=[]
    for path,record in sorted(data["methods"]["exact"]["records"].items()):
        for i,row in enumerate(record["rows"]):
            fields=dict(zip(data["columns"],row,strict=True))
            check(fields["cut"]==i)
            masses=count(snapshot["paths"][path][min(i,32)],fields["entry"])
            cases.append(Scenario(*path.split("_to_"),i,masses,fields))
    check(len(cases)==520)
    return cases


def payment(cases,proof,price):
    # Numerators retain two independent grids for entry and conditional reward.
    costs=[ceil(price.deployment(mask)*PREC*G) for mask in range(256)]
    flows=[]
    values=[]
    for line in cases:
        lo,hi=price.flow(proof[line.first],proof[line.second],line.fields)
        amount=[lo*x[int(lo<0)]-costs[i] for i,x in enumerate(line.mass)]
        check(amount[0]==0)
        flows.append((lo,hi))
        values.append(amount)
    return values,flows


def coefficients(values,good):
    check(len(values)==len(good) and any(good) and not all(good))
    out=[]
    for column in zip(*values,strict=True):
        pos=min((x,i) for i,x in enumerate(column) if good[i])
        neg=min((x,i) for i,x in enumerate(column) if not good[i])
        # Only a lower bound on P(good). May take P(good)=1.
        start=min(pos[0],neg[0])
        out.append((start,pos[0]-start,pos[1],neg[1]))
    return out


def best(lines,p):
    check(0<=p<=1)
    values=[b*p.denominator+m*p.numerator for b,m,_,_ in lines]
    return values.index(max(values))


def evaluate(line,p):
    return Q(line[0])+p*line[1]


def hull(lines):
    # Increasing slopes. Retain ties at crossing points by explicit evaluation.
    stack=[]
    for k in sorted(range(len(lines)),key=lambda i:(lines[i][1],-lines[i][0],i)):
        y,m=lines[k][:2]
        if stack and lines[stack[-1][0]][1]==m:
            continue
        while stack:
            w,x=stack[-1]
            z,n=lines[w][:2]
            pivot=Q(z-y,m-n)
            if x is None or pivot>x:
                break
            stack.pop()
        stack.append((k,pivot if stack else None))
    edges=[Q(0),*[x for _,x in stack[1:] if 0<x<1],Q(1)]
    points=[[str(x),best(lines,x)] for x in edges]
    interior=[best(lines,(x+y)/2) for x,y in zip(edges,edges[1:])]
    for i,key in enumerate(interior):
        for j in (i,i+1):
            check(evaluate(lines[key],edges[j])==evaluate(lines[points[j][1]],edges[j]))
    return dict(points=points,between=interior)


def threshold(line):
    b,m=line[:2]
    check(m>=0)
    return "all" if b>0 else None if b+m<=0 else str(Q(-b,m))


def bounds(cases,good,flows,price):
    # Bounds concern only the fixed score proxy, holding the charged second round fixed.
    fixed=price.deployment(255)*PREC*G
    random_oracle=[max(0,hi)*s.mass[255][1] for s,(_,hi) in zip(cases,flows,strict=True)]
    top=coefficients([[x] for x in random_oracle],good)[0]
    pairs=[]
    for origin in (I,S):
        members=[j for j,s in enumerate(cases) if s.first==origin and s.cut>=32]
        anchors=[i for i in members if good[i]]
        avoid=[i for i in members if not good[i]]
        check(len(anchors)==2 and len(avoid)==64)
        active=min(anchors,key=lambda j:flows[j][1])
        other=min(avoid,key=lambda j:flows[j][1])
        mass=min(cases[j].mass[255][1] for j in members)
        check(mass>=max(cases[j].mass[255][0] for j in members))
        high=flows[active][1]
        low=min(high,flows[other][1])
        pairs.append((mass*low,mass*(high-low),active,other))
    return fixed,top,pairs


def lower_price(q):
    return floor(Q(q,G*64))


def upper_price(q):
    return ceil(Q(q,G*64))


def summarize(cases,values,flows,price,wide):
    good=[s.good(wide) for s in cases]
    check(sum(good)==(132 if wide else 4))
    lines=coefficients(values,good)
    check(len(lines)==256)
    fixed,oracle,pairs=bounds(cases,good,flows,price)
    panel={}
    for percent in PROBES:
        p=Q(percent,100)
        i=best(lines,p)
        optimum=evaluate(lines[i],p)
        top=max(0,evaluate(oracle,p)-fixed)
        shared=max(0,min(evaluate(line,p) for line in pairs)-fixed)
        check(0<=optimum<=min(top,shared))
        references=[lower_price(evaluate(lines[j],p)) for j in CONTROLS]
        panel[percent]=dict(mask=i,worst=lower_price(optimum),controls=references,
                            oracle=upper_price(top),identical=upper_price(shared))
    return dict(hull=hull(lines),lines=lines,thresholds=[threshold(x) for x in lines],
                examples=panel,oracle=oracle,pairs=pairs,deduction=str(fixed))


def sources(kind):
    base=prior.b.read("invariance","transfer")
    proof={x:Q(y) for x,y in base["evidence"][-1].items()}
    if kind=="prior":
        return proof,"19/20",None
    check(kind=="joint")
    from ..student_teacher_paired import apply
    raw=(HERE/"../student_teacher_paired/transfer.json").read_bytes()
    current=json.loads(raw)
    check(current==apply.run() and not any(current["conflict"].values()))
    measured={x:Q(y) for x,y in current["lower"].items()}
    check(all(proof[key]<=measured[key] for key in proof))
    return measured,current["confidence"],sha256(raw).hexdigest()


def run(kind):
    start=t.start()
    files=identity()
    snapshot=json.loads((HERE/"history.json").read_bytes())
    sample=scenarios(snapshot)
    points,conf,independent=sources(kind)
    fees=prior.b.read("pilot","price")
    ledger={}
    clock=dict(prepare=t.elapsed(start),prices={})
    for label,(b,c,k) in PRICES.items():
        mark=t.start()
        price=Price(Q(b,10**6),Q(c,100),k,Q(fees["tree"]),Q(fees["extra_choice"]))
        values,flows=payment(sample,points,price)
        ledger[label]={name:summarize(sample,values,flows,price,wide) for wide,name in enumerate(("cut32","early"))}
        clock["prices"][label]=t.elapsed(mark)
    check(identity()==files)
    clock["total"]=t.elapsed(start)
    return dict(files=files,summary_grid=PREC,coefficient_grid=PREC*G*64,independent=independent,confidence=conf,
                proof={x:str(v) for x,v in points.items()},prices=PRICES,controls=CONTROLS,
                scenarios=[x.key() for x in sample],results=ledger),clock


if __name__=="__main__":
    result,clock=run(sys.argv[1])
    with Path(sys.argv[2]).open("x") as out:
        print(json.dumps(clock,sort_keys=True,indent=2),file=out)
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
