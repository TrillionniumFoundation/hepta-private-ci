"""Materialize the venue editor's accepted coordinate path inside one physical 24-layer child."""
from pathlib import Path
import json,sys
import numpy as np
import booking_reg_physical as reg
import hia_child as h
from venue_sensor import FEATURES
need=h.need


def run(weights):
    prior=h.frozen("booking_reg_physical.json")
    path=h.frozen("venue_edits2.json")["outcomes"]["prior"]["path"]
    z=np.c_[np.zeros((1017,4),np.int64),reg.expected()]
    z[83:100,:4]=prior["read"]["table"]
    old=h.m.Bank(weights,h.SCALE,z)
    anchor=old.digest()
    need(anchor==prior["read"]["full"],"old role model")
    orig,_,latent=h.read(old)
    need(np.array_equal(orig,z),"old field")
    z=np.c_[np.zeros((1017,1),np.int64),z]
    bank=h.m.Bank(weights,h.SCALE,z)
    start=bank.digest()
    need(bank.cfg.width-7-z.shape[1]==57,"offset")
    focus=np.s_[100:100+len(FEATURES),0]
    child=h.fork(bank)
    log=[]
    def observe():
        q,e,l=h.read(child)
        need(child.actions()==old.ref==prior["act"],"ACT")
        need(np.array_equal(q,z) and np.array_equal(l[:,58:],latent[:,58:]),"legacy activations")
        need(np.array_equal(z,child.writable),"stored")
        return dict(full=child.digest(),rounded_error=e,read=q[focus].tolist())
    baseline=observe()
    need(baseline["full"]==start and not any(baseline["read"]),"blank")
    z[focus]=child.writable[focus]=path[0]["w"]
    first=observe()
    log.append(first)
    reverse=[]
    for a,b in zip(path,path[1:]):
        row=a["edit"]
        j=FEATURES.index(row["field"])
        need(child.writable[100+j,0]==row["before"] and -12<=row["after"]<=12,"precondition")
        need(sum(u!=v for u,v in zip(a["w"],b["w"],strict=True))==1,"single edit")
        child.writable[100+j,0]=z[100+j,0]=row["after"]
        reverse.append([57,107+j,row["after"],row["before"]])
        state=observe()
        need(state["read"]==b["w"],"edit observable")
        log.append(state)
    replay=child.digest()
    for j,(r,c,updated,prior_value) in enumerate(reversed(reverse)):
        need(child.w[h.TENSOR][r,c]==updated,"reverse observed value")
        child.w[h.TENSOR][r,c]=z[c-7,0]=prior_value
        need(child.digest()==log[-2-j]["full"],"digest rollback")
    need(observe()==first,"initialization")
    child.writable[focus]=z[focus]=0
    need(observe()==baseline,"blank again")
    child.writable[focus]=z[focus]=log[-1]["read"]
    need(observe()==log[-1] and child.digest()==replay,"recreate")
    need(old.digest()==anchor and bank.digest()==start,"parent changed")
    return dict(parent=anchor,blank=baseline,act=old.ref,path=log,
                coordinates_row_column_new_old=reverse,shape=list(z.shape),actions=0,
                rollbacks=len(reverse),full_sweeps=len(path)+5)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True))
