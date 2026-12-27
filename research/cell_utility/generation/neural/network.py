"""Five-symbol residual MLP. Shared lookup accumulates gradients from all positions."""
import time
import numpy as np
from ..data import require,VOCAB,BOS

BATCH = 1024
EPOCHS = 12
SEEDS = (24122712,24122713,24122714)


def history(keys):
    return ((keys[:,None]>>np.array([45,36,27,18,9]))&511).astype(np.int32)


def init(seed,alphabet=VOCAB,width=24,hidden=128,dtype=np.float32):
    rng = np.random.default_rng(seed)
    def weight(a,b,std):
        return rng.normal(0.,std,size=(a,b)).astype(dtype)
    return [weight(alphabet+1,width,.2),weight(5*width,hidden,1/np.sqrt(5*width)),
            np.zeros(hidden,dtype=dtype),weight(hidden,hidden,.5/np.sqrt(hidden)),
            np.zeros(hidden,dtype=dtype),weight(hidden,alphabet,1/np.sqrt(hidden)),
            np.zeros(alphabet,dtype=dtype)]


def run(net,x,y,weights=None):
    e,a,b,c,d,f,g = net
    h = e[x].reshape(len(x),-1)
    first = np.tanh(h@a+b)
    second = np.tanh(first@c+d)+first
    scores = second@f+g
    scores -= scores.max(axis=1,keepdims=True)
    mass = np.exp(scores)
    z = mass.sum(axis=1,keepdims=True)
    rows = np.arange(len(y))
    nll = np.log(z[:,0])-scores[rows,y]
    if weights is None:
        return nll
    dy = mass/z
    dy[rows,y] -= 1
    dy *= weights[:,None]
    v = dy@f.T
    s = v*(1-(second-first)**2)
    t = (v+s@c.T)*(1-first**2)
    lookup = (t@a.T).reshape(-1,e.shape[1])
    de = np.zeros_like(e)
    np.add.at(de,x.ravel(),lookup)
    return nll,[de,h.T@t,t.sum(axis=0),first.T@s,s.sum(axis=0),second.T@dy,dy.sum(axis=0)]


def chunks(counts,limit=16):
    repeats = (counts+limit-1)//limit
    groups = np.repeat(np.arange(len(counts)),repeats)
    weights = np.full(len(groups),limit,dtype=np.int32)
    weights[np.cumsum(repeats)-1] = (counts-1)%limit+1
    require(np.array_equal(np.bincount(groups,weights=weights),counts),"chunk mass")
    return groups,weights


def score(net,x,y):
    return np.concatenate([run(net,x[j:j+4096],y[j:j+4096]).astype(np.float64)
                           for j in range(0,len(x),4096)])/np.log(2)


def prepare(table):
    ids,n = table
    x = history(ids)
    require(((x<VOCAB-1)|(x==BOS)).all(),"invalid history")
    return x,ids&511,n,*chunks(n)


def train(table,seed):
    start = time.process_time_ns()
    x,y,n,pos,weights = prepare(table)
    w = init(seed)
    m = [np.zeros_like(v) for v in w]
    v = [np.zeros_like(p) for p in w]
    rng = np.random.default_rng(seed+1000)
    size = len(pos)
    expected = n.sum()/size
    k = 0
    costs = {}
    state = {}
    ready = time.process_time_ns()
    for epoch in range(EPOCHS+1):
        step = time.process_time_ns()
        if epoch:
            lr = .004 if epoch<=8 else .001
            order = rng.permutation(size)
            for j in range(0,size,BATCH):
                ix = order[j:j+BATCH]
                batch = pos[ix]
                weight = weights[ix].astype(np.float32)/np.float32(len(batch)*expected)
                _,grad = run(w,x[batch],y[batch],weight)
                k += 1
                for q,g in enumerate(grad):
                    m[q] *= .9
                    m[q] += .1*g
                    v[q] *= .999
                    v[q] += .001*g*g
                    w[q] -= lr*(m[q]/(1-.9**k))/(np.sqrt(v[q]/(1-.999**k))+1e-8)
        finish = time.process_time_ns()
        if epoch in (0,1,4,8,12):
            current = float(n@score(w,x,y)/n.sum())
            require(np.isfinite(current) and all(p.dtype==np.float32 for p in w),"nonfinite")
            state[str(epoch)] = current
        costs[str(epoch)] = [finish-step,time.process_time_ns()-finish]
    elapsed = time.process_time_ns()-start
    return w,dict(seed=seed,passes=EPOCHS,updates=k,chunks=size,targets=int(n.sum()),
                  objective=state,widths=[list(z.shape) for z in w],parameters=sum(z.size for z in w),
                  parameter_bytes=sum(z.nbytes for z in w),optimizer_bytes=sum(z.nbytes for z in m+v),
                  layout_bytes=x.nbytes+y.nbytes+n.nbytes+pos.nbytes+weights.nbytes),dict(
                   design=ready-start,loop=sum(t[0] for t in costs.values()),
                   checks=sum(t[1] for t in costs.values()),total=elapsed,epochs=costs)
