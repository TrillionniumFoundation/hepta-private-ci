"""Check the stated write scope against the real delay branch and an unrestricted counterexample."""
import sys,json
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import meta_hybrid as q
from meta_hybrid import need,h,WRITE,CARRIER
from meta_ready import add_ready

def scoped(cell,changes):
    # Indices are (input address, coefficient row), both zero-based.
    seen=set()
    for i,j,old,v in changes:
        need(all(type(t) is int for t in (i,j,old,v)),'integer')
        need(0<=i<1017 and 0<=j<34 and (i,j) not in seen,'scope')
        seen.add((i,j))
        limit=6 if j<2 else 10 if j<29 else 12
        need(0<=v<=limit and cell.writable[i,j]==old,'precondition')
    before=cell.digest()
    for i,j,old,v in changes:
        cell.writable[i,j]=v
    return before,[(i,j,v,old) for i,j,old,v in reversed(changes)]

def run(root,final):
    np.seterr(over='raise',invalid='raise')
    mother,t,z,ref=q.base(root,final)
    child,_=q.program(mother)
    add_ready(child)
    prior=child.digest()
    # A numeric domain guard, not a semantic acceptance test.
    tests=[[(0,j,int(z[0,j]),0)] for j in [-1,34,1008,1016]]
    tests+=[[(0,0,int(z[0,0]),1),(0,0,int(z[0,0]),2)],[(0,1,15,1)],[(0,1,3,7)],
            [(0,4,int(z[0,4]),11)],[(0,30,int(z[0,30]),13)],[(0,0,True,1)]]
    for bad in tests:
        try:
            scoped(child,bad)
        except (ValueError,AssertionError,RuntimeError):
            need(child.digest()==prior,'atomic reject')
            continue
        raise ValueError('guard')
    # Vary every mutable row and address simultaneously. Do not use syntactically bad
    # fields for an action. This intentionally stresses only the numeric invariant.
    changes=[(i,j,int(z[i,j]),v-int(z[i,j])) for i in range(1017)
             for j,v in enumerate([6]*2+[10]*27+[12]*5)]
    saved,undo=scoped(child,changes)
    now,err,y=h.read(child)
    need(np.array_equal(z[:,34:],now[:,34:]) and q.bits(ref[:,34:],y[:,34:])==0,'protected')
    need(child.actions()==t['act'],'actions')
    count=int((z!=now).sum())
    scoped(child,undo)
    need(child.digest()==saved==prior,'restore')
    # Independent one-address witness for the unscoped comparison.
    values=np.rint(-mother.initial[0]/mother.unit)
    values[CARRIER]=12
    need(abs(values).max()<=12,'bound')
    def force(parent):
        clone=h.fork(parent)
        clone.writable[:]=0
        clone.writable[0]=values
        a=h.m.dense_history(clone.w,clone.cfg,clone.x[:1,None])[:,0]
        u=(a[0,:1017].astype(float)-mother.initial[0])/mother.unit
        return dict(wrong=int((np.rint(u)!=values).sum()),peak=float(abs(u-values).max()),
                    shifts=(np.rint(u)-values)[WRITE].astype(int).tolist())
    original=force(mother)
    modified=force(child)
    need(original['wrong']==0 and modified['wrong']>0,'witness')
    return dict(parent=prior,rejected=len(tests),edits=len(changes),changed=count,
                err=err,protected=int(now[:,34:].size),f32_delta=0,restored=True,
                original=original,unscoped=modified)

if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True))
