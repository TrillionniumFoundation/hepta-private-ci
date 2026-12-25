"""All B choices from anonymous ordinal losses. Stable slot priority."""
from hashlib import sha256
from itertools import permutations
import json


def select_all(ranks,gpu):
    orders=list(permutations(range(8)))
    if gpu:
        import torch
        if not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name(0):
            raise RuntimeError("T4 requested")
        p=torch.tensor(orders,dtype=torch.long,device="cuda")
        table=torch.tensor(ranks,dtype=torch.long,device="cuda")
        prefix=(1<<p).cumsum(dim=1)
        masks=torch.cat([prefix[:,0:1]*0,prefix[:,:6],prefix[:,7:8]],dim=1)
        scores=table[:,masks]*8+torch.arange(8,device="cuda")
        best=scores.argmin(dim=2)
        rows=masks[torch.arange(len(orders),device="cuda")[None,:],best].cpu().numpy()
    else:
        import numpy as np
        p=np.asarray(orders,dtype=np.int64)
        table=np.asarray(ranks,dtype=np.int64)
        prefix=np.cumsum(1<<p,axis=1)
        masks=np.column_stack((np.zeros(len(p),dtype=np.int64),prefix[:,:6],prefix[:,-1]))
        best=np.argmin(table[:,masks],axis=2)
        rows=masks[np.arange(len(orders))[None,:],best]
    return dict(choices=int(rows.size),comparisons=int(rows.size*8),
                output=sha256(rows.astype("u1").tobytes()).hexdigest(),
                per_source=[sha256(row.astype("u1").tobytes()).hexdigest() for row in rows])


if __name__=="__main__":
    import torch
    data=select_all(RANKS,True)
    with open("orders.json","w") as f:
        json.dump(dict(device=torch.cuda.get_device_name(0),result=data),f,sort_keys=True)
    print(torch.cuda.get_device_name(0),data["comparisons"])
