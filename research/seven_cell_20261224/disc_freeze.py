"""Use only support C outcomes, freeze all transfer actions before the final C labels."""
from itertools import combinations
from pathlib import Path
import sys

import numpy as np

from disc_data import HERE,NAMES,FINAL,check,h,js,load
from disc_fit import pins,design,observe,unrolled
from disc_rule import CREDIT,INITIAL,Update,proposals,select,index,CHOICES,STOCK

SOURCE="0f2420f184ea948345e34bd04abf070e5df727bc"
GRIDS=tuple(combinations(range(6),3))


def operators(log):
    check(pins()==log["files"],"same inputs")
    parents=[INITIAL]
    strategies=[CREDIT]
    for record in log["history"]:
        step=record["step"]
        check(list(parents[-1])==step["before"] and js(strategies[-1])==js(step["prior"]),"trace")
        scores=np.asarray(record["measures"])[:,2]
        check(step["panel"]==h(js(scores.tolist())),"score pin")
        u=unrolled(parents[-1],strategies[-1],scores,record["units"])
        check(js(u)==js([step[k] for k in ("ops","gains","rule","credit")]),"unrolled trace")
        parents.append(u[2])
        strategies.append(u[3])
    return parents,strategies


def choose(parents,policies,scores,units):
    def run(a,ops):
        return index(select(a,ops,scores))
    table=[]
    for parent in parents:
        seen=[]
        for policy in policies:
            res=run(parent,proposals(policy))
            check(res==index(unrolled(parent,policy,scores,units)[2]),"static implementation")
            seen.append(res)
        table.append(dict(hold=index(parent),cross=seen,all_six=run(parent,range(6)),
                          exact_random=[run(parent,x) for x in GRIDS]))
    offset=len(STOCK)
    return dict(rows=table,exhaustive=offset+int(np.argmax(scores[offset:])),
                cost_units=dict(hold=units,three=4*units,six=7*units,exhaustive=len(CHOICES)*units))


def transfer(folder,libs):
    history=load(HERE/"disc_fit.json")
    parents,policies=operators(history)
    api=Update(libs)
    result={}
    for name in NAMES[3:]:
        data,meta=design(api,folder,name)
        cutoff=meta["tasks"]//2
        values=observe(data,0,cutoff)
        scores=values.sum(axis=(0,1))[:,2]
        choice=choose(parents,policies,scores,cutoff*2*FINAL)
        result[name]=dict(meta=meta,support=cutoff,public=h(values.astype("<i8").tobytes()),
                          scores=scores.tolist(),choice=choice)
    return dict(source=SOURCE,archive=h((HERE/"disc_targets.json").read_bytes()),
                code={f:h((HERE/f).read_bytes()) for f in ("disc_freeze.py","disc_targets.py","disc_fit.json")},
                parents=parents,menus=[proposals(x) for x in policies],calls=api.report(),panels=result)


if __name__=="__main__":
    sys.stdout.buffer.write(js(transfer(*map(Path,sys.argv[1:]))))
