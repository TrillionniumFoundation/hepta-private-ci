"""Lock the six four-generation learners, external calls and maps. No C argument."""
from hashlib import sha256
from itertools import product
from pathlib import Path
import sys

import numpy as np

from fremont_daily import IMAGE,NAMES,engine,optimize
from lineage_arithmetic import load
from lineage_rule import GRID,output,predict,ratio,unit
from lineage_source import GEN,check,digest,wire
from nyc_source import SITES,events,manifest
from nyc_update import INDEX,apply,learning,session

SUPPORT=list(product(range(24),range(2),range(2),range(2)))
HERE=Path(__file__).resolve().parent
SOURCES=("lineage_source.py","lineage_rule.py","lineage_arithmetic.py","lineage_native.json",
         "linratio.hepta","linloss.hepta","fremont_daily.py","fremont_reference.py",
         "nyc_update.py","nyc_lock.py","nyc_source.py")


def mapping(model,weights,rate=ratio):
    rows=[output(predict(model,k,rate),k[2],k[3],weights) for k in SUPPORT]
    return {k:digest([r[k] for r in rows]) for k in rows[0]}


def baseline(groups,module,case):
    visited=[]
    def measure(n,i):
        j=NAMES.index(n)
        visited.append(i)
        return sum((p[j]-1024*y)**2 for p,y in groups[i])
    if case["empty"]:
        return NAMES[0],NAMES[0],None,dict(external=[0,0],new=[0,0],within=False)
    winner,record=optimize(module,2026,NAMES[0],measure,"E")
    paid={(i,j):q for i,j,q in case["trace"]}
    check(visited==[i for _,indices,_ in record["trace"] for i in indices])
    check(all(paid[i,NAMES.index(n)]==q for n,idx,values in record["trace"]
              for i,q in zip(idx,values,strict=True)))
    ranked=min(record["accepted"],key=lambda n:sum(record["panel"][n]))
    calls=len(visited)
    reads=sum(len(groups[i]) for i in visited)
    extra=sum(len(groups[i]) for i,j,q in case["trace"])
    check(extra==6*sum(map(len,groups)))
    return winner,ranked,record,dict(external=[calls,reads],new=[60,extra],
                                     within=calls>=60 and reads>=extra)


def freeze(folder,wheel,native,dest):
    registry=manifest(folder,"AB")
    module=engine(wheel)
    keep,rate,penalty=load(native)
    check(keep)
    files={}
    cover=budget=True
    probes=0
    dest.mkdir(mode=0o700)
    for site in SITES:
        log=[]
        live=learning()
        other=learning()
        replay=[]
        for g in GEN:
            part=events(folder,site,g)
            check(set(part)=={"A","B"})
            model,groups,case=session(part)
            model2,groups2,case2=session(part,rate,penalty)
            check(model2==model and groups==groups2)
            check(case["folds"]==case2["folds"] and case["trace"]==case2["trace"])
            for k in ("used","train","inner"):
                check(np.array_equal(case[k],case2[k]))
            bank,idx=apply(live,case)
            check((bank,idx)==apply(other,case2))
            winner,ranked,engine_trace,charge=baseline(groups,module,case)
            members={k:INDEX[unit(k,NAMES)] for k in NAMES}
            idx.update(members,E=members[winner],R=members[ranked])
            weights={k:GRID[j] for k,j in idx.items()}
            stamps=mapping(model,weights)
            check(stamps==mapping(model,weights,rate))
            total={k:[len(day) for day in block] for k,block in part.items()}
            valid=all(min(v)>0 and sum(v)>=(252 if k=="A" else 378) for k,v in total.items())
            cover&=valid and not case["empty"]
            budget&=charge["within"]
            for hist,prior,expected in replay:
                for j in (bank["new"]["previous"],bank["new"]["center"]):
                    w=GRID[int(prior[j])]
                    check(mapping(hist,{"new":w})["new"]==expected)
                    probes+=len(SUPPORT)
            replay.append((model,case["used"],stamps["new"]))
            log.append(dict(site=site,g=g,ab=digest(part),daily=total,blocks=list(map(len,groups)),
                            valid=valid,empty=case["empty"],actual=engine_trace,paid=charge,
                            questions=case["trace"],folds=case["folds"],bank=bank,choice=idx,maps=stamps))
        file=f"nyc_{site}.json"
        raw=wire(log)
        with (dest/file).open("xb") as f:
            f.write(raw)
        files[file]=[len(raw),sha256(raw).hexdigest()]
    pins={p:sha256((HERE/p).read_bytes()).hexdigest() for p in SOURCES}
    lock=dict(modules=pins,registry=registry,wheel=IMAGE,files=files,coverage=cover,
              within=budget,probes=probes,names=NAMES)
    with (dest/"nyc_lock.json").open("xb") as f:
        f.write(wire(lock))
    return lock


if __name__=="__main__":
    sys.stdout.buffer.write(wire(freeze(*map(Path,sys.argv[1:]))))
