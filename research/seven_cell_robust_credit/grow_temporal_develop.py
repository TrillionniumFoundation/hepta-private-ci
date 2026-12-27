"""Already revealed Fremont development stress test. No new-site data are used."""
from pathlib import Path
import sys

from deferred_check import wire
from fremont_reference import YEARS,amount,direct
from grow_temporal import present,predict,panel,synthesize
from grow_numeric import Machine
from grow_learn import batch
from grow_search import decide
from hour_develop import settle,totals
from hour_numeric import Kernel
from retention_search import engine
from scale_audit import check
from settle_split_check import digest


def inputs(root,year,phase):
    rows = sorted(t for g in direct(root,year,phase)[0] for t in g)
    return [(s,x) for s,x,y in rows],{t[0]:amount(t) for t in rows}


def block(root,years,program,base,api,module):
    ids = [str(y) for y in years]
    train = {k:panel(*inputs(root,int(k),"B"),base) for k in ids}
    paths,certificate = synthesize(program,train,api)
    root_route = api.compile([])
    table,fixed = {},{}
    actions = {}
    for k in ids:
        req,truth = inputs(root,int(k),"C")
        days = present(req,train[k]["cut"],base)
        picked = [predict(api,route,weights[k],days) for route,weights,_ in paths]
        table[k] = [settle(truth,t) for t in picked]
        fixed[k] = [settle(truth,predict(api,root_route,batch(root_route,train[k]["full"]),days,m)) for m in range(6)]
        actions[k] = [digest(wire(t)) for t in picked]
    choice,_ = decide(module,table,ids[:2],ids[2:],years[0])
    result = dict(fixed=fixed,program=program,cert=digest(wire(certificate)),actions=digest(wire(actions)),
                  audit=certificate["search"],
                  variants=certificate["candidates"],search=choice,table=table,
                  unique=[len(set(actions[t])) for t in ids])
    return result


def run(root,gepa,hour,native):
    base,api,module = Kernel(hour),Machine(native),engine(gepa)
    try:
        out = {}
        for name in ("E","H","B"):
            p = []
            path = []
            results = []
            for start in range(2013,2025,3):
                item = block(root,range(start,start+3),p,base,api,module)
                chosen = item["search"][name] if name!="B" else 1
                p = item["variants"][chosen]["program"]
                path.append(item)
                results.extend(row[0] for row in item["table"].values())
            check(len(results)==len(YEARS))
            out[name] = dict(blocks=path,total=totals(results))
        return dict(series=out,native=[base.calls,api.calls])
    finally:
        api.close()
        base.close()


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
