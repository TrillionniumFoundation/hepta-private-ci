"""Upper and lower bounds on mean-constrained selection and exact-sampling material."""
from fractions import Fraction as F
from hashlib import sha256
import os

from ..incremental.run import HERE,parse,save,models,inputs,apply,require,read,timed
from .pool import compile_laws
from .solve import solution,random_bits


def presentation(record):
    a,b,t,bounds = record
    return dict(high=a,low=b,probability=str(t),bits=random_bits(t),
                summary={k:float(v[0]) for k,v in bounds.items()},
                bounds={k:list(map(str,v)) for k,v in bounds.items()})


def run(a,assets,reverse):
    data,capture = timed(lambda:inputs(a,assets))
    (states,boxes),cost = timed(lambda:compile_laws(data))
    reports,bills = {},{}
    for method in (["all","screen"] if reverse else ["screen","all"]):
        reports[method],bills[method] = timed(lambda:solution(states,boxes,method=="screen"))
    r = reports["screen"]
    full = reports["all"]
    for key in ("pure","pure_strict","upper","strict","relaxed","crossings","high","low","equal"):
        require(r[key]==full[key],"screening mismatch "+key)
    require(r["pure_strict"]==read(HERE,"training.json")["controls"]["primary"],"original best")
    saved = {}
    for name in ("strict","relaxed"):
        a0,a1,p,_ = r[name]
        for k in ([a0,a1] if p else [a0]):
            saved[str(k)] = k
    stored,publish = timed(lambda:apply(a,assets,saved))
    pure = boxes[r["pure_strict"]]["J"]
    objective = r["strict"][-1]["J"]
    gap = r["upper"]-objective[0]
    record = {k:v for k,v in r.items() if k not in ("strict","relaxed","strongest","upper")}
    record.update(strongest=list(map(str,full["strongest"])) if full["strongest"] else None,
                  strict=presentation(r["strict"]),relaxed=presentation(r["relaxed"]),artifacts=stored,
                  reference=list(map(str,pure)),upper=str(r["upper"]),gap=str(gap),
                  minimum_gain=str(objective[0]-pure[1]),passed=bool(objective[0]>pure[1] and gap<=F(1,10**12)),
                  unseen=0,training=sha256((HERE/"training.json").read_bytes()).hexdigest())
    print(record["passed"],r["strict"][:3],float(gap),r["pruned"],flush=True)
    return record,dict(capture=capture,index=cost,write_and_replay=publish,solve=bills,reverse=reverse)


if __name__=="__main__":
    a = parse()
    with models(a) as (assets,_):
        report,clocks = run(a,assets,os.environ["ORDER"]=="reverse")
        save(a.out,"results.json",report)
        save(a.out,"times.json",clocks)
