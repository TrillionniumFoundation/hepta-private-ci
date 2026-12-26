"""Recompute the score law from the pinned deployment, without the Node generator."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import sys

from ..student_teacher_suffixbound import verify as v
from ..student_teacher_separate import audit as source

HERE=Path(__file__).parent
check,up,np,D,S=v.check,v.up,v.np,v.D,v.S
BASES=(Q(926,925),Q(1261,1260))
RATES=(75,95)
FILES=("independent.cjs","certificate.json","verify.py","test_verify.py","__init__.py",
       "../student_teacher_suffixbound/verify.py","../student_teacher_suffixbound/verify.cc",
       "../student_teacher_separate/audit.py","../student_teacher_duo/selection.json",
       "../student_teacher_ratio/fit.json","../student_teacher_round/polish.json",
       "../student_teacher_pilot/price.json","../student_teacher_decide/laws.json")


def files():
    return {n:sha256((HERE/n).read_bytes()).hexdigest() for n in FILES}


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def tilt(P,X,reference):
    # Verify the KL comparison with rational powers, flooring Z first.
    T=reference["T"]
    N=reference["N"]
    r=Q(int(reference["p"]),int(reference["q"]))
    check(r>1 and N==1611 and reference["scale"]==16*N)
    terms=[p*r**x for p,x in zip(P,X,strict=True)]
    Z=sum(terms)/sum(P)
    expectation=sum(x*t for x,t in zip(X,terms,strict=True))/sum(terms)
    low=(16*N*expectation)//1
    check(low==reference["low"] and low+1==reference["high"])
    G=1<<160
    value=Q((Z*G)//1,G)**N*T
    ratio=Q((value*G)//1,G)**16/r**(low+1)
    check(ratio>1 and ratio*10**12>=int(reference["ratioLower"]))
    check(sum(p for p,x in zip(P,X,strict=True) if x==max(X))*(1<<100)>sum(P))
    check(max(X)>=450 and expectation<3)
    return low


def recover(laws,labels,reference):
    results=[]
    for j,(rate,base) in enumerate(zip(RATES,BASES,strict=True)):
        signs=[(-1)**j*x for x in labels]
        weights=list(map(int,reference["optimum"]["upper"][j]))
        powers=[base**x for x in signs]
        groups=[[],[]]
        moves=sorted(set(signs),reverse=True)
        data=[]
        err=2*source.E
        for outside,row in laws.values():
            denominator=sum(row)
            means=sum(x*y for x,y in zip(powers,row,strict=True))/denominator
            groups[int(outside)].append(means+err*(max(powers)-min(powers)))
            top=Q(weights[int(outside)],D)
            mass=[sum(w for u,w in zip(signs,row,strict=True) if u==z) for z in moves]
            data.append([up(Q(S*w,denominator)*base**z/top) for w,z in zip(mass,moves,strict=True)]+
                        [up(S*err*max(powers)/top)])
        check([up(D*max(v)) for v in groups]==weights and (weights[0]<weights[1])==(rate==75))
        low,high=min(signs),max(signs)
        cap=Q((100-rate)*weights[0]+rate*weights[1],100*D)
        check(0<cap<1)
        results.append(dict(base=base,span=high-low,edge=S,ratio=base**low*D/min(weights),
                            cap=cap,offset=np.array([z-low for z in moves],dtype=np.int32),
                            kernel=np.asarray(data,np.uint64),values=np.array([S],dtype=np.uint64)))
    return results


def advance(record,fn):
    base=record["base"]
    span=record["span"]
    old=record["values"]
    width=len(old)+span
    full=np.zeros(width+span,dtype=np.uint64)
    full[span:width]=old
    value=record["edge"]
    for j in range(width,len(full)):
        value=-((-value*base.denominator)//base.numerator)
        full[j]=value
    record["values"]=fn(width,record["offset"],record["kernel"],full)
    record["edge"]=up(record["edge"]*record["ratio"])


def bound(r):
    return max(int(r["values"].max()),up(r["edge"]/r["base"]))


def point(n,c,d,pair,factors):
    a,b=pair
    x,y=factors
    alpha=x*a["cap"]**n*BASES[0]**(-c)
    beta=y*b["cap"]**n*BASES[1]**(c-1)
    at_max=beta*BASES[1]**(d-c)
    check(alpha<=Q(1,1024)<alpha*BASES[0])
    check(at_max<=Q(1,20)<at_max*BASES[1])
    return dict(n=n,c=c,d=d,alpha=up(10**12*alpha),beta=up(10**12*beta),passed=beta<=Q(1,20))


def paid(n):
    tree=Q(read("../student_teacher_pilot/price")["tree"])
    wire=166+Q(290*n,48)
    cpu=n*(2*tree+Q(64,10**6))
    return dict(wire=str(wire),cpu=str(cpu),total=str(wire/100000+cpu/10))


def run(raw,packet):
    initial=files()
    ref=read("certificate")
    table=read("../student_teacher_round/polish")["chosen"]["model"]["score"]
    labels=read("../student_teacher_ratio/fit")["labels"]
    _,totals,_,_=source.old.read(raw,packet)
    _,bins=source.project(source.read("fit"),totals)
    check([list(map(str,bins[n])) for n in source.NAMES]==ref["bins"])
    laws=source.populations(bins)
    check(set(labels)==set(laws) and len(labels)==12)
    low=0
    for j,case in enumerate(ref["optimum"]["witness"]):
        rate=RATES[j]
        check((case["sign"],case["share"],case["T"])==((-1)**j,rate,(1024,20)[j]))
        first,x=laws[labels[case["j"]]]
        second,y=laws[labels[case["k"]]]
        check(not first and second)
        P=[(100-rate)*a+rate*b for a,b in zip(x,y,strict=True)]
        low+=tilt(P,[(-1)**j*t for t in table],case)
    check(low>16)
    records=recover(laws,table,ref)
    proof=ref["adjusted"]
    check(proof["grid"]==1<<26 and proof["weights"]==ref["optimum"]["upper"])
    check(proof["report"]["0"]==ref["optimum"]["result"])
    step=0
    results={}
    with v.compiled() as (fn,compiler):
        for k in (0,1,2,4,8,16,32):
            while step<k:
                for record in records:
                    advance(record,fn)
                step+=1
            precise=[bound(r) for r in records]
            targets=[Q(z["caps"][str(k)]["cap"],proof["grid"]) for z in proof["adjusted"]]
            check(all(Q(x,S)<=v for x,v in zip(precise,targets,strict=True)))
            earlier,later=proof["report"][str(k)]
            check(earlier["n"]+1==later["n"] and not earlier["passed"] and later["passed"])
            check(later["n"]>=k)
            for row in (earlier,later):
                check(point(row["n"],row["c"],row["d"],records,targets)==row)
            results[k]=dict(precise=precise,n=later["n"],cut=later["c"],price=paid(later["n"]))
    check(initial==files())
    return dict(files=initial,scale=S,compiler=compiler,witness_sum=low,checked=results)


if __name__=="__main__":
    print(json.dumps(run(*(Path(x).read_bytes() for x in sys.argv[1:3])),indent=2,sort_keys=True))
