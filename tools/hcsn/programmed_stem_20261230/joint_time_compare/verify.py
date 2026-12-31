"""Check the exported receipts without recompiling code or loading the physical weights."""
from pathlib import Path
from fractions import Fraction as F
from statistics import median
from math import factorial
import hashlib,json,sys
D=Path(__file__).resolve().parent

def check(b):
    if not b:raise ValueError("consistency check")

def cubic_ceiling():
    # Rational endpoint sign isolation; a positive Taylor partial sum is
    # a lower bound for exp(a), hence an upper bound for exp(-x) on [a,b].
    upper=F(0)
    for i in (7600383,76216907,265169299,651013409):
        a=F(i,10**8);b=a+F(1,10**8)
        p=lambda x:1-15*x+25*x*x-10*x**3+x**4
        check(p(a)*p(b)<0)
        lo=a+6*a**3-7*b*b-b**4
        hi=b+6*b**3-7*a*a-a**4
        upper+=max(abs(lo),abs(hi))/sum(a**k/factorial(k) for k in range(33))
    check(upper<F(226,100))
    # Upper bound on ln(2) from exp(0.693148)>2.
    h=F(693148,10**6)
    check(sum(h**k/factorial(k) for k in range(20))>2)
    real=F(448,1000)*F(226,100)*(14*h/31)**4/24
    u=F(1,2**24)
    fp=real+2*(40*u+65536*u*u)+(512+20)*u
    check(fp<F(442,10**6))
    return dict(positive_upper=float(upper),real_upper=float(real),f32_conditional_upper=float(fp))

def identity():
    found=set()
    for line in (D/"REVIEW.sha256").read_text().splitlines():
        pin,name=line.split()
        p=D/name
        check(p.parent==D and not p.is_symlink() and name not in found)
        check(hashlib.sha256(p.read_bytes()).hexdigest()==pin)
        found.add(name)
    return len(found)

def verify_times(samples):
    check(len(samples)==7 and all(len(z)==2 and min(z)>0 for z in samples))
    return median(sum(z) for z in samples)

def report():
    count=identity()
    z,t,s,c=[json.loads((D/(name+".json")).read_text()) for name in
             ("RESULTS","TIMES","SUPPLEMENT","CANDIDATE")]
    replay=json.loads((D/"RECHECK.json").read_text())
    for k,data in zip(("bench","supplement","candidate"),(z,s,c)):
        raw=json.dumps(without_timing(data),sort_keys=True,separators=(",",":"),allow_nan=False).encode()
        check(replay[k]["original"]==hashlib.sha256(raw).hexdigest()==replay[k]["replayed"])
    check(z["queries"]==129 and z["repeats"]==7)
    result=dict(artifacts=count,ceiling=cubic_ceiling(),cases={})
    for prec in ("f32","f64"):
        stats={}
        def add(name,r):
            total=stats.setdefault(name,[0,0])
            total[0]+=r["violations"]
            total[1]=max(total[1],r["worst"])
            check((r["worst"]<=.001)==r["passes"]==(r["violations"]==0))
        groups=z["methods"][prec]
        newer=c["replicas"][prec]
        check(len(groups)==7 and set(groups)==set(newer["methods"]))
        for key,group in groups.items():
            add("dense",group["literal"])
            for name,r in group["methods"].items():
                check(verify_times(t[prec][key][name])==r["total_ns"])
                add(name,r)
            for name,r in newer["methods"][key].items():
                check(verify_times(r["ns"])==r["median_ns"])
                check(r["worst"]<newer["ceiling"]["conditional_uniform_ceiling"])
                add(name,r)
        for case in s["one_query"][prec]:
            for row in case["methods"].values():
                check(verify_times(row["ns"])==row["median_ns"])
        for name,r in s["audited"][prec].items():
            check([r["failures"],r["worst"]]==stats[name])
        result["cases"][prec]=stats
    return result

def without_timing(obj):
    if isinstance(obj,list):return [without_timing(v) for v in obj]
    if not isinstance(obj,dict):return obj
    return {k:without_timing(v) for k,v in obj.items()
            if k not in {"times","ns","numpy","python"} and not k.endswith("_ns")}

if __name__=="__main__":
    out=report()
    if len(sys.argv)>1:
        check(len(sys.argv)==4)
        for n,path in zip(("RESULTS","SUPPLEMENT","CANDIDATE"),sys.argv[1:]):
            got=json.loads(Path(path).read_text())
            if n=="RESULTS":got=got["results"]
            expected=json.loads((D/(n+".json")).read_text())
            check(without_timing(got)==without_timing(expected))
        out["exact_nontiming_match"]=True
    print(json.dumps(out,sort_keys=True,separators=(",",":")))
