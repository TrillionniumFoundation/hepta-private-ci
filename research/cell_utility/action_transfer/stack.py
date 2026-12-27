"""Cross-fit per-source lexical and memory features, then add local ridge equations."""
import numpy as np
from .archive import need
from .events import STEPS,identity
from .lexical import fit,local,compact,restore


def advance(last,gap,action):
    return np.where(action!=0,action,last),np.where(action!=0,0,np.minimum(3,gap+1))


def history(sizes,y,k):
    start = sizes.cumsum()-sizes
    last = np.full(len(sizes),k,np.int32)
    gap = np.full(len(sizes),3,np.int32)
    tracks = np.empty((len(y),2),np.int32)
    for j in range(max(sizes)):
        at = np.flatnonzero(sizes>j)
        row = start[at]+j
        tracks[row,0] = last[at]
        tracks[row,1] = gap[at]
        last[at],gap[at] = advance(last[at],gap[at],y[row])
    return tracks


def stats(z,k,hist,p):
    use = z[-1]==p
    last,gap = hist[use].T
    mem = np.bincount(((last*4+gap)*k+z[2][use]),minlength=(k+1)*4*k)
    return np.concatenate([local(z,use,k),mem])


def basis(total,width,k):
    cut = 4*k*(k+1)
    base = fit(total[:-cut],width,k)
    mem = total[-cut:].reshape(k+1,4,k)
    global_p = np.exp(base[2][0,0])
    by_last = mem.sum(axis=1)
    check = (by_last.sum(axis=0)+.5)/(mem.sum()+.5*k)
    need(np.max(np.abs(global_p-check))<1e-12,"same source sum")
    marginal = (by_last+16*global_p)/(by_last.sum(axis=1,keepdims=True)+16)
    conditional = (mem+16*marginal[:,None,:])/(mem.sum(axis=2,keepdims=True)+16)
    return base,np.log(conditional)


def soft(z):
    q = np.exp(z-z.max(axis=1,keepdims=True))
    return q/q.sum(axis=1,keepdims=True)


def signals(w,x,width):
    g = w[0][0]
    out = []
    start = 0
    for r in width:
        u = x[:,start:start+r]
        if not start:
            length = np.searchsorted([1,3,6,10,16,24],np.diff(u.indptr))
        out.append(u@g[start:start+r])
        start += r
    return (*out,length)


def design(w,signal,t,prev,last,gap,mode):
    raw,mem = w
    u,b,h,length = signal
    prior = raw[2][0,0]
    logt = raw[1][t,prev]
    k = logt.shape[1]
    m = mem[last,gap]
    parts = [soft(logt),np.eye(k+2)[prev],np.eye(STEPS)[t]]
    if mode!="no_memory":
        parts.extend((soft(m),np.eye(k+1)[last],np.eye(4)[gap]))
    if mode!="no_terms":
        words = .55*u+.25*b+.20*h
        parts.extend((soft(prior+.55*u),soft(prior+.25*b),soft(prior+.20*h),
                      np.eye(7)[length]))
        for a in (logt,.5*(logt+m)) if mode!="no_memory" else (logt,):
            v = a+words
            parts.extend([soft(v),soft(v/2),soft(v*2),soft(a+.5*words),
                          np.tanh((v-v[:,:1])*.25)])
    return np.column_stack([*parts,np.ones(len(t))])


def equation(x,y,k):
    g,c = x.T@x,x.T@np.eye(k)[y]
    indices = np.triu_indices(len(g))
    raw = np.concatenate((g[indices],c.ravel())).astype("<f8").tobytes()
    a = np.frombuffer(raw,"<f8")
    r = np.zeros_like(g)
    r[indices] = a[:len(indices[0])]
    r[indices[::-1]] = r[indices]
    b = a[len(indices[0]):].reshape(c.shape)
    need(np.array_equal(g,r) and np.array_equal(c,b),"triangle")
    return r,b,len(raw)


def readout(eq,penalty=8):
    g = sum(u for u,_,_ in eq)
    c = sum(v for _,v,_ in eq)
    g.flat[::len(g)+1] += penalty
    g[-1,-1] -= penalty
    return np.linalg.solve(g,c)


def packets(z,hist,k,keys):
    result = {}
    sizes = []
    for p in keys:
        a = stats(z,k,hist,p)
        b = compact(a)
        result[p] = restore(b,len(a))
        need(np.array_equal(result[p],a),"roundtrip")
        sizes.append(len(b))
    return result,sizes


def cross(z,hist,k,msg,mode):
    x,width,y,prev,t,shards = z
    eq = {}
    total = sum(msg.values())
    down = []
    for p in sorted(msg):
        stats = total if mode=="self" else total-msg[p]
        buf = compact(stats)
        fold = restore(buf,len(total))
        down.append(len(buf))
        w = basis(fold,width,k)
        use = shards==p
        s = signals(w,x[use],width)
        d = design(w,s,t[use],prev[use],*hist[use].T,mode)
        eq[p] = equation(d,y[use],k)
    return eq,down,basis(total,width,k)


def stamp(w,r):
    return identity(*w[0],w[1],r)
