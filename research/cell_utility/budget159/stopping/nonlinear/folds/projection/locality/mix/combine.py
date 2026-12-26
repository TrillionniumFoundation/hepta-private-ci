"""Propose combinations only from ten fixed fits. Certify exclusion with signed box supports."""
import json
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent),str(HERE.parents[1]/"variation")]
from box import bounds,screen
from fit import assignment,direction,fingerprint,need,sha,solve,study,tick,write
from trial import pretrained


def check(root,folder):
    train,_,data,model = study(root,folder)
    need(train==json.loads((HERE.parents[1]/"variation/var_train.json").read_bytes()))
    _,_,a,b = pretrained(folder)
    from update import null_basis
    q = null_basis(a[:64])
    files = ("box.py","combine.py","PLAN.md","../rank.py","../../variation/var_train.json")
    report = dict(pins={k:sha(HERE/k) for k in files})
    clock = {}
    for dom,(p,n,_,modes,ids,parts) in data.items():
        x,h = modes["vocab"]
        u,_ = solve(model.unembed,ids)
        report[dom],clock[dom] = [],[]
        for k,models in enumerate(parts):
            mask = assignment(n,k)[p.group]==2
            fit = (assignment(n,k)[p.group]==0)&(p.source<3)
            y = p.y[mask]
            group = np.column_stack((p.source,p.group,p.trial))[mask]
            groups = np.unique(group,axis=0,return_inverse=True)[1].ravel()
            pair,index = np.unique(np.column_stack((x[mask],h[mask])),axis=0,return_inverse=True)
            first = np.split(pair,[x.shape[1]],axis=1)
            record = train[dom]["parts"][k]["vocab"]["arms"]
            shift = record["direct"]["scale"]["multiplier"]*np.outer(direction(x[fit],q),u)
            d,c = models["vocab"]["direct"]
            need(np.array_equal(d+shift,c))
            weights = [d,models["vocab"]["bp"][0],shift]
            start = tick()
            boxes,proofs = [],[]
            for parity in (0,1):
                ix = slice(64+parity,None,2)
                box,proof = bounds(a[ix],b[ix],weights,model.unembed)
                boxes.append(box)
                proofs.append(proof)
            setup = tick()-start
            active = screen(*first,weights,model.unembed,ids,boxes)[index.ravel()]
            keep = active[np.arange(len(y)),y]
            row = dict(rows=len(y),trials=int(groups.max()+1),unique=len(pair),tools=int(np.sum(y>0)),
                       weights=list(map(fingerprint,weights)),bounds=np.array(boxes,float).tolist(),
                       proofs=proofs,any_menu=int(active.any(axis=1).sum()),correct=int(keep.sum()),
                       selected=int(np.sum(keep&(y>0))),exact=int(np.sum(np.bincount(groups,weights=~keep)==0)))
            report[dom].append(row)
            clock[dom].append(dict(setup=setup.tolist(),total=(tick()-start).tolist()))
            print(dom,k,row["any_menu"],row["correct"],np.abs(np.array(boxes,float)).max(axis=(0,2)),flush=True)
    return report,clock


if __name__=="__main__":
    root,folder = map(lambda v:Path(v).resolve(),sys.argv[1:])
    report,clock = check(root,folder)
    write(root/"signed.json",report)
    write(root/"signed_time.json",clock)
