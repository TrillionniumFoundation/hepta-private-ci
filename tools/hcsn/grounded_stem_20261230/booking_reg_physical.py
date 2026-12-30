"""Write the typed memory into the post-division bank, keeping all five earlier roles."""
from pathlib import Path
import json,sys
import numpy as np
import hia_child as h
import booking_register as gate
need=h.need


def expected():
    data=h.roles()
    z=np.zeros((1017,955),np.int64)
    for name,(n,lo,hi) in h.PLANS.items():
        if name in data:
            z[:n,15+lo:15+hi]=data[name]
    z[:66,899:]=h.frozen("scope_physical.json")["table"]
    z[66:83,:15]=h.frozen("booking_physical.json")["table"]
    return z


def build(root):
    old=h.frozen("hia_stack.json")
    z=expected()
    bank=h.m.Bank(root,"0.1B",z)
    base=old["records"]["both"]["full"]
    need(bank.digest()==base,"joint parent drift")
    q,err,l=h.read(bank)
    need(np.array_equal(q,z) and bank.actions()==old["act"],"legacy")
    w=np.array(gate.program(),dtype=np.int64)
    same=h.fork(bank)
    same.writable[83:100,:4]=w
    qq,ee,tt=h.read(same)
    expect=z.copy()
    expect[83:100,:4]=w
    need(np.array_equal(qq,expect) and same.actions()==old["act"],"first attempt")
    shift=tt[:83,62:66]-l[:83,62:66]
    prior=dict(aliases=int(np.count_nonzero(shift)),max_abs=float(abs(shift).max()),
               booking_aliases=int(np.count_nonzero(shift[66:83])),integer_changes_outside=0,
               raw_other_coordinates=int(np.count_nonzero(tt[:,66:]-l[:,66:])),full=same.digest())
    # Use dedicated output rows, preventing even fractional off-address leakage into old roles.
    z=np.c_[np.zeros((1017,4),dtype=np.int64),z]
    bank=h.m.Bank(root,"0.1B",z)
    base2=bank.digest()
    q2,e2,l2=h.read(bank)
    need(np.array_equal(q2,z) and np.array_equal(l2[:,62:],l[:,62:]),"reserve")
    r,c=w.shape
    target=np.s_[83:83+r,:c]
    goal=z.copy()
    need(not goal[target].any(),"field already occupied")
    goal[target]=w
    child=h.fork(bank)
    def observe():
        q,e,t=h.read(child)
        need(np.array_equal(q,goal) and child.actions()==old["act"],"all roles")
        observed=gate.verify(gate.immutable(q[target].tolist()))
        need(np.array_equal(t[:,62:],l[:,62:]),"protected")
        return dict(full=child.digest(),error=e,table=observed)
    child.writable[target]=w
    saved=observe()
    child.writable[target]=0
    need(bank.digest()==child.digest()==base2,"rollback")
    child.writable[target]=w
    need(observe()==saved,"replay")
    changes=[dict(row=int(58+j),col=int(7+83+i),value=int(w[i,j]))
             for i,j in zip(*np.nonzero(w),strict=True)]
    need(np.count_nonzero(child.w[h.TENSOR]!=bank.w[h.TENSOR])==len(changes),"footprint")
    return dict(initial_attempt=prior,previous=base,parent=base2,act=old["act"],tensor=h.TENSOR,coordinates=changes,read=saved,
                width=959,addresses=1017,unique_state_inputs=16,permissions=4096,
                replay=True,rollback=True,device_actions=0)


if __name__=="__main__":
    print(json.dumps(build(Path(sys.argv[1])),sort_keys=True))
