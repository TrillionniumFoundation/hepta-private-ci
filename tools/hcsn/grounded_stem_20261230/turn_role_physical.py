"""Add new role features while retaining the complete calendar-v1 logical block."""
import json,sys
from pathlib import Path
import numpy as np
from . import massive_cell as m, turn_roles as r
from .scale_replay import require


def run(weights):
    v=json.loads((m.HERE/"turn_physical.json").read_bytes())
    parent=np.array(v["table"],dtype=np.int64)
    new=np.array(r.table(),dtype=np.int64)
    old=np.zeros_like(new)
    old[:len(parent),-parent.shape[1]:]=parent
    k=len(parent)
    j=new.shape[1]-parent.shape[1]
    require(not (old[:k]!=new[:k]).any() and not new[k:,j:].any(),"leak")
    bank=m.Bank(weights,"0.1B",old)
    first=bank.digest()
    start,e0=bank.sweep()
    require(np.array_equal(start,old) and bank.actions()==bank.ref,"start")
    def observe(expected):
        q,e=bank.sweep()
        require(np.array_equal(q,expected) and bank.actions()==bank.ref,"edit")
        return q,e,bank.digest()
    try:
        bank.writable[k:,:j]=new[k:,:j]
        raw,e1,child=observe(new)
        bank.writable[k:,:j]=0
        undo,e2,prev=observe(old)
        bank.writable[k:,:j]=new[k:,:j]
        again,e3,repeat=observe(new)
        require(first==prev!=child==repeat and np.array_equal(raw,again),"transaction")
    finally:
        bank.writable[:]=old
    return dict(base=first,child=child,restored=prev,replay=repeat,
                act=bank.ref,table=raw.tolist(),shape=list(raw.shape),columns=j,prior=k,
                previous_sha=m.c.fingerprint(raw[:k,j:]),delta=int(np.count_nonzero(new-old)),
                off_block=int(np.count_nonzero(new[:k,:j])+np.count_nonzero(new[k:,j:])),
                error=max(e0,e1,e2,e3),device_actions=0)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True))
