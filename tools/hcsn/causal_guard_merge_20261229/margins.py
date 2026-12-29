"""Finite margin restrictions and exact dyadic certificates for two physical FP32 fields."""
import numpy as np
from collect import require


def restrict(x,original,change,p):
    # Preserve the older protected span explicitly, including the last coordinate.
    def null(a):
        a = a-(a@p)@p.T
        a[:,-1] = 0
        return a
    x = x.astype("d")
    best = original.argmax(1)
    gaps = original[np.arange(len(x)),best,None]-original
    all_rows = null(x)
    start = null(change.copy())
    out = start.copy()
    mask = np.zeros((len(x),4),bool)
    log = []
    rank = 0
    for _ in range(3*len(x)+1):
        increment = x@out.T
        pair_change = increment[np.arange(len(x)),best,None]-increment
        loss = pair_change < -.5*gaps
        add = loss&~mask
        if not np.any(add):
            break
        mask |= add
        i,j = np.nonzero(mask)
        directions = np.eye(4)[best[i]]-np.eye(4)[j]
        g = (directions[:,:,None]*all_rows[i,None,:]).reshape(len(i),-1)
        sizes = np.linalg.norm(g,axis=1)
        nonzero = sizes>1e-14
        g = g[nonzero]/sizes[nonzero,None]
        if len(g):
            _,s,v = np.linalg.svd(g,full_matrices=False)
            rank = int((s>s[0]*1e-10).sum())
            v = v[:rank]
            y = start.ravel()
            out = (y-(y@v.T)@v).reshape(start.shape)
            out = null(out)
        log.append(dict(added=int(add.sum()),total=len(i),rank=rank,
                        negligible=int((~nonzero).sum())))
    else:
        raise ArithmeticError("active set did not stabilize")
    return out,dict(rounds=log,remaining_strict_half_margin_violations=int(loss.sum()),
                 minimum_projected_gap=float(np.min(np.where(
                     np.arange(4)[None]==best[:,None],np.inf,gaps+pair_change))),
                 prior_distance=float(np.linalg.norm(out-change)),active=int(mask.sum()),rank=rank)


def integral(row):
    # Every FP32 number is a multiple of 2^-149.
    require(row.dtype==np.float32 and np.isfinite(row).all() and np.abs(row).max()<1e10,"finite FP32 range")
    out = []
    for raw in row.view(np.uint32):
        v = int(raw)
        exp = v>>23&255
        mant = v&0x7fffff
        n = (mant|0x800000)<<(exp-1) if exp else mant
        out.append(-n if v>>31 else n)
    return out


def margins(x,best,w):
    # Conditional forward-error model. IEEE nearest rounding, no input flushing,
    # no overflow, at most 2d rounded operations per path. Extra allowance for underflow.
    width = x.shape[1]
    n = 2*width
    den = (1<<24)-n
    require(den>0 and w.shape==(4,width),"dot dimension")
    weights = [integral(row) for row in w]
    scale = 1<<149
    # Two dot products. Divide by (1-n*2^-24), account for absolute error 2^-126 per operation.
    underflow = 2*n*(1<<24)*(1<<(298-126))
    cache = {}
    output = []
    for row,p in zip(x,best,strict=True):
        v = integral(row)
        limit = 0
        for j in range(4):
            if j==p:
                continue
            key = (p,j)
            if key not in cache:
                a,b = weights[p],weights[j]
                diff = [l-r for l,r in zip(a,b)]
                size = [abs(l)+abs(r) for l,r in zip(a,b)]
                slope = scale*(den*sum(map(abs,diff))+n*sum(size))
                cache[key] = diff,size,slope
            diff,size,slope = cache[key]
            exact = sum(t*z for t,z in zip(v,diff))
            mag = sum(abs(t)*z for t,z in zip(v,size))
            margin = den*exact-n*mag-underflow
            k = next((i for i in range(41) if margin*(1<<i)>slope),41)
            limit = max(limit,k)
        output.append(limit)
    return np.asarray(output)


def certificate(x,old,base,w):
    p = old.argmax(1)
    levels = np.maximum(margins(x,p,base),margins(x,p,w))
    return dict(rows=len(p),positive=int((levels<=40).sum()),k_or_41=levels.tolist(),
                counts_at_least={str(k):int((levels<=k).sum()) for k in (8,12,16,20,24,32,40)})


def external_witness(x,k,foreign,old,w):
    # Post hoc only. Exclude the bias and the row spaces of both protection sets.
    a = np.vstack((x,k,np.eye(1,x.shape[1],x.shape[1]-1))).astype("d")
    q,_ = np.linalg.qr(a.T,mode="reduced")
    for i,u in enumerate(foreign.astype("d")):
        v = u-q@(q.T@u)
        length = float(np.linalg.norm(v))
        if length<=1e-8:
            continue
        v /= length
        p,j = np.argsort(-old[i],kind="stable")[:2]
        alpha = (old[i,p]-old[i,j]+.02)/(2*(v@u))
        direction = np.eye(4)[j]-np.eye(4)[p]
        delta = alpha*direction[:,None]*v
        return (w+delta).astype("f"),dict(index=i,pair=[int(p),int(j)],orthogonal_length=length,
                nominal_shift=float(2*alpha*(v@u)),norm=float(np.linalg.norm(delta)),
                support_leakage_64=float(np.max(np.abs(a@delta.T))))
    return None,dict(index=None)
