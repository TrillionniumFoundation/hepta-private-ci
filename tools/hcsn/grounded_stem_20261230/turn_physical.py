"""Fill and independently recover a new conversational projection from the 0.1B stem."""
import json,sys
from pathlib import Path
import numpy as np
from . import massive_cell as m, turn_events as t
from .scale_replay import require


def run(folder):
    want=np.asarray(t.table(),dtype=np.int64)
    bank=m.Bank(folder,"0.1B",np.zeros_like(want))
    old=bank.digest()
    prior,e0=bank.sweep()
    require(not prior.any(),"base")
    def check():
        q,e=bank.sweep()
        require(np.array_equal(q,want) and bank.actions()==bank.ref,"turn signals")
        return q,e,bank.digest()
    try:
        bank.writable[:]=want
        actual,e1,new=check()
        bank.writable[:]=0
        back,e2=bank.sweep()
        undo=bank.digest()
        require(undo==old!=new and not back.any(),"rollback")
        bank.writable[:]=want
        again,e3,repeat=check()
        require(new==repeat,"replay")
    finally:
        bank.writable[:]=0
    return dict(base=old,child=new,restored=undo,replay=repeat,act=bank.ref,table=actual.tolist(),
                sha=m.c.fingerprint(actual),size=list(actual.shape),delta=int(np.count_nonzero(actual)),
                error=max(e0,e1,e2,e3),device_actions=0)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True))
