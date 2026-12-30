"""Expand the existing alarm readout and replay the whole accepted path on the 0.1B role."""
from pathlib import Path
import sys,json
import numpy as np
from . import massive_cell as m,scope_role as role,scope_select as selector
from .scale_replay import require


def build(root):
    orig=json.loads((m.HERE/"turn_resolve_physical.json").read_bytes())
    log=json.loads((m.HERE/"scope_selected.json").read_bytes())
    first=log["fixed"]
    table=np.asarray(role.table(first),dtype=np.int64)
    n,w=np.array(orig["table"]).shape
    d=len(role.EXTRA)
    require(table.shape==(n+d,w+d) and table[:n,d:].tolist()==orig["table"],"parent")
    require(first==selector.BASE and not table[:n,:d].any() and not table[n:,d:].any(),"old addresses")
    bank=m.Bank(root,"0.1B",table)
    def read(mask):
        raw,err=bank.sweep()
        require(role.extract(raw.tolist())==mask,"table")
        require(bank.actions()==bank.ref==orig["act"],"act readout")
        return dict(summary=bank.digest(),error=err,mask=mask),raw.tolist()
    base,_=read(first)
    mask=first
    path=[]
    try:
        for row in log["edits"]:
            i=row["index"]
            require(row["start"]==mask and mask|(1<<i)==row["after"] and i in selector.IDS,"transition")
            require(bank.writable[n+i,i]==0,"vacant")
            before=bank.digest()
            v=role.EXTRA[i][1]
            bank.writable[n+i,i]=v
            after,_=read(row["after"])
            bank.writable[n+i,i]=0
            undo,_=read(mask)
            bank.writable[n+i,i]=v
            replay,_=read(row["after"])
            require(undo["summary"]==before!=after["summary"] and replay==after,"restore")
            path.append(dict(event=row["name"],index=i,value=v,
                row=bank.cfg.width-table.shape[1]-m.act.J+i,column=m.act.J+n+i,
                before=before,updated=after,rollback=undo,replay=replay))
            mask=row["after"]
        require(mask==log["primary"],"end")
        record,final=read(mask)
        bank.writable[:]=role.table(role.ALL)
        full,_=read(role.ALL)
        bank.writable[:]=final
        require(read(mask)[0]==record,"recovery")
    finally:
        bank.writable[:]=table
    require(read(first)[0]==base,"overall restore")
    return dict(base=base,act=bank.ref,tensor="blocks.0.out.weight",shape=list(table.shape),parent_entries=n*w,
                events=n+d,edits=path,record=record,full=full,table=final,restored=base,device_actions=0)


if __name__=="__main__":
    print(json.dumps(build(Path(sys.argv[1])),sort_keys=True))
