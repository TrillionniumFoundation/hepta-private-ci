"""Evaluate the public line law through finite polynomials, not through simulator or state transitions."""
from fractions import Fraction as F
from hashlib import sha256
import json
from math import comb
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

HERE=Path(__file__).parent
NAMES=("gpt","claude","o4","mix0","mix1","mix2")


def check(v):
    if not v:
        raise ValueError("prior law check failed")


def weights(n):
    # Select k weak events, then i that support the ground truth.
    d={i:F(0) for i in range(-n,n+1)}
    for k in range(n+1):
        for i in range(k+1):
            d[2*i-k]+=F(comb(n,k)*comb(k,i)*3**i*2**(n-k),8**n)
    check(sum(d.values())==F(3,4)**n)
    check(all(d[v]==d[-v]*3**v for v in range(n+1)))
    return d


def estimate(d,bias):
    failure=sum(p*(2 if k+bias<0 else 1 if k+bias==0 else 0) for k,p in d.items())
    return F(5,8)-failure/8


def verify_terms(k,ref):
    d=weights(k)
    expected={b:estimate(d,b) for b in (-1,0,1)}
    check(all(F(ref["vote"][str(b)])==x for b,x in expected.items()))
    yes=(d[0]+d.get(-1,0))/8
    no=(d[0]+d.get(1,0))/8
    check(yes==expected[1]-expected[0]==F(ref["plus"]))
    check(no==expected[0]-expected[-1]==F(ref["minus"]))
    check(F(ref["proof_only"])==F(5,8)-F(3,4)**k/8)
    check(F(ref["undecided"])==d[0])
    return expected


def mean(x):
    return sum(x)/len(x)


def check_methods(mode,scores,table,cues):
    def label(name,j):
        teacher=cues[name]["counts"][j]
        pred=(teacher["positive"]>teacher["negative"])-(teacher["positive"]<teacher["negative"])
        return pred*(1 if j<2 else -1)*{"aligned":1,"inverted":-1,"unregistered":0}[mode]
    def matrix(name,k):
        return mean([table[k][label(name,j)] for j in range(4)])
    def mixture(k):
        return mean([matrix(name,k) for name in NAMES[3:]])
    for t,record in enumerate(scores["rounds"]):
        r={name:matrix(name,3*t) for name in NAMES}
        r.update(mixed=mixture(3*t),local=mixture(t),frozen=mixture(0),
            prior_free=table[3*t][0],local_free=table[t][0],quantity=F(1,2),
            proof=F(5,8)-F(3,4)**(3*t)/8,oracle=F(5,8))
        check({k:F(v) for k,v in record.items()}==r)
    for k,v in scores["overall"].items():
        check(F(v)==mean([F(item[k]) for item in scores["rounds"]]))


def verify_costs(prices,panel):
    for key,row in prices["charge"].items():
        def diff(k):
            x=panel[k]["overall"]
            return 12*(F(x["mixed"])-F(x[key]))
        a,b=diff("aligned"),diff("inverted")
        check(a==F(row["aligned_per_group"]) and b==F(row["inverted_per_group"]))
        if a!=b:
            r=F(row["root"])
            check((1-r)*a+r*b==0)
        if key=="prior_free":
            for group,cost in (("strict_if_sourced",F(235,50)),("strict_if_full_walk",F(997,50))):
                n=row[group]
                check((n-1)*a<=cost<n*a)
        if key=="local":
            check(F(row["sync_price"])*18==a)


def run():
    tick=process_time_ns(),perf_counter_ns()
    source=(HERE/"law.json").read_bytes()
    ref=json.loads(source)
    for path,k in ref["files"].items():
        check(sha256((HERE/path).read_bytes()).hexdigest()==k)
    trained=json.loads((HERE.parent/"student_teacher_crossblind/trained.json").read_bytes())
    table={j:verify_terms(j,ref["steps"][str(j)]) for j in range(10)}
    for mode,summary in ref["panel"].items():
        check_methods(mode,summary,table,trained["models"])
    verify_costs(ref["prices"],ref["panel"])
    ans=dict(input=sha256(source).hexdigest(),rounds=4,panels=3,cases=len(table),
             prior_free=[str(table[3*t][0]) for t in range(4)])
    return ans,dict(total=[process_time_ns()-tick[0],perf_counter_ns()-tick[1]])


if __name__=="__main__":
    check(len(sys.argv)==2)
    report,clock=run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(clock,sort_keys=True,indent=2),file=f)
    print(json.dumps(report,sort_keys=True,indent=2))
