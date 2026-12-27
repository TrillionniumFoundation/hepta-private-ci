"""Recover a global 60-class ridge head from native, disjoint Q48 statistics."""
import sys
from hashlib import sha256
import struct
import subprocess
import numpy as np
from .mass_inputs import data,admit,code,need,D,T
from .mass_direct import best
from .mass_cell import Q,q,frame,evaluate,reference,sources
from .mass_clock import solve,unit
from .mass_score import decision


def moments(root,exe):
    x,y,lang,_,f,_ = data(root,True)
    ix,t = admit(y,lang,f)
    z = q(unit(x))
    one = Q*np.eye(60,dtype="<i8")[t]
    peers = lang[ix]
    need(len(ix)==114 and set(peers)==set(range(4)),"participants")
    raw = b"MSTAT001"+b"".join(
        struct.pack("<HBB",i,lang[i],y[i])+z[i].tobytes() for i in ix)
    result = subprocess.run([exe],input=raw,stdout=subprocess.PIPE,check=True,timeout=60)
    # 114 * 2^48 < 2^55. Check high 64 bits before narrowing signed i128.
    b = np.frombuffer(result.stdout,dtype="<i8").reshape(4,15,80,65,2)
    need(np.array_equal(b[...,1],b[...,0]>>63),"signed")
    a = b[...,0]
    inputs = np.column_stack([z[ix],np.full(len(ix),Q,dtype=np.int64)])
    need(np.max(np.abs(inputs))<=Q and np.max(one)==Q,"bounded outer product")
    records = {}
    new = (np.arange(T)>=D)&(lang>=4)
    for mask in range(1,16):
        active = (mask & (1<<peers))!=0
        u,v = inputs[active],one[active]
        gram = a[:,mask-1,:65]
        rhs = a[:,mask-1,65:].reshape(60,65)
        need(np.all(gram==(u.T@u)[None]),"Gram")
        need(np.array_equal(rhs,v.T@u),"RHS")
        count = rhs[:,64]//(Q*Q)
        need(count.sum()==len(u) and np.array_equal(count,np.bincount(t[active],minlength=60)),"counts")
        # The 65th coordinate is excluded from the unknowns by the bias constraint.
        g = gram[0,:64,:64]/float(Q*Q)
        r = rhs[:,:64].T/float(Q*Q)/np.sqrt(np.maximum(1.,count))
        w = np.linalg.solve(g+.25*np.eye(64),r)
        old = solve(x[ix[active]],t[active])
        prior = best(unit(x)@old)
        pick = reference(unit(x),w).argmax(1)
        records[mask] = dict(rows=len(u),classes=int((count>0).sum()),
                            changes=int(np.sum(prior!=pick)),actions=decision(pick),
                            max_drift=float(np.abs(w-old).max()),test=int(np.sum((pick==y)&new)),
                            before=int(np.sum((prior==y)&new)),modified=int(np.sum(q(w)!=q(old))),
                            language=((pick==y)&new)[new].reshape(-1,6).sum(0).tolist())
    return dict(subsets=records,input=sha256(raw).hexdigest(),output=sha256(result.stdout).hexdigest(),
                entries=a.size,counts=np.bincount(peers).tolist()),w


def run(root,stats,cell):
    report,w = moments(root,stats)
    items = list(sources(root))
    key,z,old,y = items[0]
    items[0] = (key,z,w,y)
    out = subprocess.run([cell],input=frame(items),stdout=subprocess.PIPE,check=True,timeout=60).stdout
    full = np.frombuffer(out,dtype="<i8").reshape(14912,61)
    result = evaluate(z,w,y,full[:T])
    need(result["winners"]==report["subsets"][15]["actions"],"native reconstruction")
    report["native"]=result
    return report


if __name__=="__main__":
    print(code(run(*sys.argv[1:])))
