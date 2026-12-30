"""Append two-language event channels without moving the role or action columns."""
import json,sys
from pathlib import Path
import numpy as np
from . import massive_cell as m,booking_events as b
from .scale_replay import require


def run(root):
    previous=json.loads((m.HERE/"scope_physical.json").read_bytes())
    role=np.array(previous["table"],dtype=np.int64)
    add=np.array(b.table(),dtype=np.int64)
    r,c=role.shape
    n,d=add.shape
    parent=np.zeros((r+n,c+d),dtype=np.int64)
    parent[:r,d:]=role
    expected=parent.copy()
    expected[r:,:d]=add
    bank=m.Bank(root,"0.1B",parent)
    def observe(target):
        decoded,err=bank.sweep()
        require(bank.actions()==bank.ref==previous["act"],"action shift")
        require(np.array_equal(decoded,target) and np.array_equal(decoded[:r,d:],role),"integer projection")
        return dict(digest=bank.digest(),error=err),decoded
    base,_=observe(parent)
    try:
        bank.writable[r:,:d]=add
        child,q=observe(expected)
        bank.writable[r:,:d]=0
        restored,_=observe(parent)
        bank.writable[r:,:d]=add
        repeated,_=observe(expected)
        require(restored==base!=child==repeated,"rollback")
        w=q[r:,:d].tolist()
        b.validate(w)
        changed=[dict(name=b.CUES[i][0],row=int(bank.cfg.width-c-d-m.act.J+j),
                       column=int(m.act.J+r+i),value=int(add[i,j])) for i,j in zip(*np.nonzero(add),strict=True)]
    finally:
        bank.writable[:]=parent
    require(bank.digest()==base["digest"],"restored")
    return dict(parent=base,child=child,restored=restored,repeated=repeated,act=bank.ref,
                preserved=[r,c],shape=list(parent.shape),table=w,updates=changed,
                tensor="blocks.0.out.weight",device_actions=0)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True))
