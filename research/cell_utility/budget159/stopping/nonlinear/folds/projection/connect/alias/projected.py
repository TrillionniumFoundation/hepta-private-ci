"""Identify which gains come from observing extra bits, not the proof algorithm."""
import json
from pathlib import Path
import sys
import numpy as np
from conflicts import history,require
from panel import HERE,assignment,sha,write
sys.path.insert(0,str(HERE))
from study import make
from verify import verify
from trial import load_data,verified


def compare(root):
    verified(root)
    from compact import batch,features
    from prefix import DOMAINS,BASE
    ref = HERE.parents[2]
    locks = json.loads((ref/"folds.json").read_bytes())
    old = json.loads((ref/"ceiling/ceilings.json").read_bytes())
    full = json.loads((HERE/"alias.json").read_bytes())
    pins = {k:sha(HERE/k) for k in ("projected.py","alias.json","../../../folds.json",
                                     "../../../ceiling/ceilings.json","verify.py")}
    report = dict(pins=pins)
    for d in DOMAINS:
        raw,n,_ = load_data(root,d)
        rows = []
        for i in range(5):
            phase = assignment(n,i)[raw.group]
            chosen = locks[d][i]["columns"]
            require(chosen==features(raw.subset((phase==0)&(raw.source<2)&raw.success)))
            p = raw.subset((phase==2)&raw.success)
            table = batch(p,chosen)
            order = np.lexsort((np.arange(len(p.y)),p.trial,p.group,p.source))
            table = table.subset(np.argsort(order))
            require(np.array_equal(table.x[:,:-1],p.x[:,chosen]))
            tags = np.column_stack((p.source,p.group,p.trial))
            require(np.array_equal(tags,np.column_stack((table.teacher,table.group,table.trial))))
            require(np.array_equal(p.y,table.y))
            group = np.unique(tags,axis=0,return_inverse=True)[1].ravel()
            for depth,tag in enumerate(("current","previous","third"),1):
                keys = history(table.x[:,:-1],group,depth)
                new = history(p.x[:,1:BASE],group,depth)
                require(len(set(new))==len(set(zip(keys,new))))
                prior = next(r["unrestricted"] for r in full["cases"] if
                             (r["domain"],r["depth"],r["fold"])==(d,depth,i))
                row = (keys,group,p.y)
                record = make(row,False)
                verify(row,record,False)
                if depth<=2:
                    stored = old[d][i][tag]
                    require(stored["lower"]==stored["upper"]==record["full"])
                    require(stored["internal"]==record["self_inconsistent"])
                    require(stored["edges"]==record["edges"])
                require(prior["full"]>=record["full"] and prior["expected"]>=record["expected"])
                rows.append(dict(fold=i,depth=depth,small=record["full"],large=prior["full"],
                        small_steps=record["expected"],large_steps=prior["expected"],
                        small_internal=record["self_inconsistent"],large_internal=prior["self_inconsistent"]))
        report[d] = rows
        for t in (1,2,3):
            print(d,t,{k:sum(z[k] for z in rows if z["depth"]==t)
                       for k in rows[0] if k not in ("fold","depth")},flush=True)
    return report


if __name__=="__main__":
    root = Path(sys.argv[1]).resolve()
    write(root/"projected.json",compare(root))
