"""Materialize the replayed edit path in the CPU 0.1B network. All writes are RAM-only."""
from pathlib import Path
import sys,json
import numpy as np
from . import massive_cell as m,turn_patch as p
from .scale_replay import require


def run(weights):
    parent=json.loads((m.HERE/"turn_patch_physical.json").read_bytes())
    previous=json.loads((m.HERE/"turn_transaction_selected.json").read_bytes())
    resolution=json.loads((m.HERE/"turn_resolved.json").read_bytes())["adapted"]
    log=dict(path=previous["path"][:-1]+resolution["path"]+[dict(start=resolution["selected"])],
             selected=resolution["selected"])
    initial=p.mask_for(parent["table"])
    old=np.array(p.table_for(initial),dtype=np.int64)
    bank=m.Bank(weights,"0.1B",old)
    initial_digest=bank.digest()
    def observe(bits):
        q,e=bank.sweep()
        require(p.mask_for(q.tolist())==bits and np.array_equal(q,p.table_for(bits)),"decoder")
        require(bank.actions()==bank.ref,"other role drift")
        return dict(mask=bits,sha=bank.digest(),error=e)
    first=observe(initial)
    require(first==parent["trajectory"][-1]["child"] and bank.ref==parent["act"],"parent")
    trajectory=[]
    i0=len(p.v2.WEIGHTS)
    def edit(mask,step):
        i=step["selected"]
        new=mask|(1<<i)
        require(mask==step["start"] and new==step["after"] and mask!=new,"not one coordinate")
        before=bank.digest()
        require(bank.writable[i0+i,i]==0,"occupied")
        bank.writable[i0+i,i]=10
        applied=observe(new)
        bank.writable[i0+i,i]=0
        undo=observe(mask)
        bank.writable[i0+i,i]=10
        repeat=observe(new)
        require(before==undo["sha"]!=applied["sha"] and applied==repeat,"rollback")
        return new,dict(event=p.NAMES[i],row=int(bank.cfg.width-old.shape[1]-m.act.J+i),
                        column=int(m.act.J+i0+i),before=before,child=applied,restored=undo,replayed=repeat)
    mask=initial
    try:
        for step in log["path"][:-1]:
            mask,receipt=edit(mask,step)
            trajectory.append(receipt)
        require(mask==log["selected"]==log["path"][-1]["start"],"final mask")
        table,err=bank.sweep()
        require(np.array_equal(table,p.table_for(mask)),"table")
    finally:
        bank.writable[:]=old
    last=observe(initial)
    require(initial_digest==last["sha"] and last==first,"rollback all")
    return dict(table=table.tolist(),shape=list(table.shape),mask=mask,act=bank.ref,
        tensor="blocks.0.out.weight",scale="0.1B",base=first,restored=last,trajectory=trajectory,
        edits=len(trajectory),active=int(np.count_nonzero(table)),device_actions=0)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True))
