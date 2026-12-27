"""Hold out stable pairs for stacking. Only cohort-excluded sums are modeled downstream."""
import numpy as np
from .archive import need
from .events import identity
from .stack import basis,design,equation,readout,stamp,stats
from .lexical import compact,restore
from .nested import source


def groups(keys):
    members = set(keys)
    need(bool(members) and all(type(p) is int and 0<=p<8 and p^1 in members for p in members),
         "suppress incomplete group")
    return sorted({p//2 for p in members})


def check(z,h,k,msg):
    whole = (*z[:-1],z[-1]//2)
    for g in groups(msg):
        need(np.array_equal(msg[2*g]+msg[2*g+1],stats(whole,k,h,g)),"pair statistics")


def core(z,h,a,k,msg,project=None):
    total = sum(msg.values())
    rows,pooled = [],[]
    up = down = 0
    gs = groups(msg)
    need(len(gs)>=3,"at least three groups")
    for g in gs:
        p = 2*g
        packet = compact(total-msg[p]-msg[p+1])
        down += 2*len(packet)
        blocks = []
        labels = []
        for j in (p,p+1):
            w = basis(restore(packet,len(total)),z[1],k)
            d = source(z,h,a,j,w)
            if project is not None:
                project(d)
            v = d.get("transform",design)(w,d["signal"],d["pos"],d["prev"],*d["hist"].T,"main")
            item = equation(v,d["y"],k)
            up += item[2]
            rows.append(item)
            blocks.append(v)
            labels.append(d["y"])
        pooled.append(equation(np.concatenate(blocks),np.concatenate(labels),k))
    r = readout(rows)
    alt = readout(pooled)
    w = basis(total,z[1],k)
    err = float(abs(r-alt).max())
    need(err<1e-8,"pooled")
    return w,r,dict(tag=stamp(w,r),eq_up=up,train_down=down,pooled_err=err,
                    readout=r.nbytes,total_input=identity(total))


def calibrate(curves,negatives):
    """Each curve starts at -infinity, and holds to the next breakpoint."""
    need(negatives>0 and curves,"empty")
    x = np.unique(np.concatenate([f for f,c in curves]))
    need(x[0]==-np.inf and np.isfinite(x[1:]).all(),"endpoints")
    tally = np.zeros((len(x),4),np.int64)
    for f,c in curves:
        need(f[0]==-np.inf and np.all(f[1:]>f[:-1]),"interval order")
        tally += c[np.searchsorted(f,x,side="right")-1]
    ok = np.flatnonzero(10*tally[:,2]<=negatives)
    need(len(ok)>0,"at least abstention")
    order = np.lexsort((ok,tally[ok,2],-tally[ok,1],-tally[ok,0]))
    i = int(ok[order[0]])
    return float(x[i]),tally[i].tolist(),len(x),len(ok),identity(x,tally)
