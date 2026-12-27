"""Leave out a full canonical address from each small reconstruction."""
from pathlib import Path
import json
import numpy as np
import torch
from owner_watch import variant
from owner_early import stats
from owner_fit import check,data,solve
from export_native import canonical,digest
from tensor_cell import OutputSpec,CellConfig,TensorCell


def one(x,y,ids,i,task,method,Observed,encoder):
    use = np.arange(8)!=i
    a,b = x[use],y[use]
    s = [sid for sid,keep in zip(ids,use,strict=True) if keep]
    if method=="direct":
        result = x@solve(a,b,task).T
        n = 0
    else:
        specs = (OutputSpec("bits","binary",12),) if task=="semantic" else tuple(
            OutputSpec(f"op{k}","multiclass",7) for k in range(4))
        targets = {"bits":b} if task=="semantic" else {f"op{k}":b[:,k] for k in range(4)}
        cfg = CellConfig("held-out-research",rank=4,input_dim=384,outputs=specs,seed=731)
        cls = Observed if method=="early" else TensorCell
        cell = cls(cfg,encoder)
        rec = cell.fit(a,targets,source_ids=s,steps=600,batch_size=32,lr=.01,seed=731,train_head=True)
        n = rec["steps"]
        check(cell.source_ids==set(s) and ids[i] not in cell.source_ids,"source isolation")
        result = cell.raw_outputs(x)
    return dict(steps=n,train=stats(result[use],b,task),test=stats(result[~use],y[~use],task),
                forecast=digest(result[i].astype("<f4").tobytes()))


def all_cases():
    variant()
    from watched_cell import TensorCell as Observed
    torch.set_num_threads(1)
    rows = {}
    for case in ("semantic0","semantic1","skill0","skill1"):
        task = case[:-1]
        doc,x,y,s = data(Path(case+".json"),task)
        panel = {}
        for method in ("direct","early","baseline"):
            obs = [one(x,y,s,i,task,method,Observed,doc["encoder_sha256"]) for i in range(8)]
            panel[method] = dict(train=sum(o["train"][2] for o in obs),records=sum(o["test"][2] for o in obs),
                                 parts=sum(o["test"][3] for o in obs),
                                 loss=sum(o["test"][0] for o in obs)/8,steps=[o["steps"] for o in obs],
                                 address0=obs[0]["forecast"],identity=digest(canonical(obs)))
        rows[case] = panel
    for t in ("semantic","skill"):
        for n in rows[t+"0"]:
            check(rows[t+"0"][n]["address0"]==rows[t+"1"][n]["address0"],"leaked correction")
    return dict(rows=rows,independent=False,torch=torch.__version__,numpy=np.__version__)


if __name__=="__main__":
    print(canonical(all_cases()).decode())
