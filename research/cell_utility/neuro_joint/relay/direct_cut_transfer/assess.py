from fractions import Fraction as F
from math import factorial

from prefix import DOMAINS
from stream_owner import require
from ..direct_gain.model import forecasts,decisions,PRIMARY
from ..direct_matching.bounds import task
from ..direct_matching.run import group,inventory
from .train import SIZES,CONTEXTS,group_key


CAPS = {"4":("8","mix"),"8":("16","mix16")}
COMPARATORS = ("retain","local","foreign","constant","regression")


def predict(first,table,mode,d,t):
    if mode=="foreign":
        d = next(k for k in DOMAINS if k!=d)
        mode = "panel"
    observed,enabled = table[mode]
    keys = [group_key(mode,d,t,r["bits"]) for r in first]
    require(None not in observed and enabled<=observed,"table")
    return sum(k in observed for k in keys),[int(k in enabled) for k in keys]


def partition(archive,d,t,u,first,other):
    a,b = inventory(archive,d,t),inventory(archive,d,u)
    trial = []
    for i in range(0,len(first),4):
        src,dst = first[i:i+4],other[i:i+4]
        require(all(r["task"]==s["task"]==src[0]["task"] and r["trial"]==s["trial"]==j
                    for j,(r,s) in enumerate(zip(src,dst,strict=True))),"ordered")
        left,right = group(src,a)["text"],group(dst,b)["text"]
        coding = {}
        encode = lambda seq:[None if s is None else coding.setdefault(s,len(coding)) for s in seq]
        trial.append((encode(left),encode(right),[r["success"] for r in src],[r["success"] for r in dst]))
    return trial


def evaluate(blocks,seen,choices):
    n = len(choices)
    require(n==4*len(blocks),"selection size")
    low = high = actual = base = alt = fixed = maximum = switches = flipped = lost = 0
    a0 = a1 = b0 = b1 = impossible = affected = 0
    mean = F(0)
    for i,(left,right,y,z) in enumerate(blocks):
        g = choices[4*i:4*i+4]
        raw = task([0]*4,[0]*4,g,y,z)
        audit = task(left,right,g,y,z)
        h = raw["hist"]
        require(sum(h.values())==factorial(4),"assignments")
        low += min(h)
        high += max(h)
        mean += F(sum(k*v for k,v in h.items()),24)
        actual += raw["observed"]
        base += sum(y)
        alt += sum(z)
        switches += sum(g)
        flipped += sum(s and v>u for s,u,v in zip(g,y,z,strict=True))
        lost += sum(s and v<u for s,u,v in zip(g,y,z,strict=True))
        fixed += audit["fixed"]
        maximum += audit["maximum"]
        impossible += int(not audit["feasible"])
        affected += sum(g)*int(not audit["feasible"])
        a0 += audit["identity"][0]
        a1 += audit["identity"][1]
        b0 += audit["partial"][0]
        b1 += audit["partial"][1]
    require(low<=actual<=high and low<=mean<=high and actual==10*(flipped-lost)-switches,"net")
    return dict(n=n,seen=seen,switches=switches,current=base,alternate=alt,wins=flipped,losses=lost,
                cost_units=switches,actual=actual,low=low,high=high,mean=float(mean),net=actual/(10*n),
                robust=low/(10*n),fixed=fixed,maximum=maximum,identity_bounds=[a0,a1],
                maximum_bounds=[b0,b1],impossible=impossible,affected=affected)


def panel(archive,d,t,u,first,other,tables,old,ceiling,previous):
    planned = {cap:{mode:predict(first,tables[cap],mode,d,t) for mode in (*CONTEXTS,"foreign")}
               for cap in SIZES}
    ref = decisions(forecasts(first,old),old,PRIMARY)
    blocks = partition(archive,d,t,u,first,other)
    scores = {cap:{mode:evaluate(blocks,*v) for mode,v in methods.items()} for cap,methods in planned.items()}
    bound = ceiling["certificate"]["units"]
    require(all(s["low"]<=bound for choices in scores.values() for s in choices.values()),"hindsight")
    head = {}
    for cap,(equal,model) in CAPS.items():
        main = scores[cap]["teacher"]
        direct = evaluate(blocks,None,ref[model].ravel().tolist())
        require(direct["low"]<=bound and abs(direct["net"]-previous[model]["net_gain"])<1.e-13,
                "direct baseline")
        references = dict(retain=0,local=scores[equal]["panel"]["low"],foreign=scores[equal]["foreign"]["low"],
                          constant=scores[cap]["teacher_constant"]["low"],regression=direct["low"])
        gap = {k:main["low"]-v for k,v in references.items()}
        head[cap] = dict(regression=direct,differences=gap,passed=min(gap.values())>0)
    return dict(scores=scores,matched=head,ceiling=bound)
