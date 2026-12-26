"""One local Fisher step on actual HX token loss. No temporal backward pass."""
from pathlib import Path
import json
import sys
from time import process_time, perf_counter

from decode import Decoder
from train import Kernel, data, read, np, T, D, V, B, evaluate, loss
from solve import factor

RHO = .001
STEPS = (0.,.125,.25,.5,1.)


def observations(op, p, rows, sender='hx'):
    """Sufficient statistics at W=0. One pass with O(V D²+V² D) storage."""
    freq = np.zeros(V)
    gram = np.zeros((V,D,D))
    totals = np.zeros((V,D))
    pair = np.zeros((V,V,D+1))
    for j in range(0,len(rows),B):
        r = rows[j:j+B]
        token = r[:,:T]
        m, _, _ = Kernel.move(op,sender,p["e"][token],p["w"])
        m[:,1:] = m[:,:-1].copy()
        m[:,0] = 0
        flat = m.reshape(-1,D)
        ids = token.ravel().astype(np.int64)
        dest = r[:,1:].ravel()
        freq += np.bincount(ids,minlength=V)
        totals += op.scatter(np.ascontiguousarray(token),m)
        id2 = ids*V+dest
        pair[:,:,0] += np.bincount(id2,minlength=V*V).reshape(V,V)
        for d in range(D):
            pair[:,:,d+1] += np.bincount(id2,weights=flat[:,d],minlength=V*V).reshape(V,V)
        order = np.argsort(ids,kind="stable")
        blocks = flat[order]
        ends = np.cumsum(np.bincount(ids,minlength=V))
        for b, (a,z) in enumerate(zip(np.r_[0,ends[:-1]],ends)):
            g = blocks[a:z]
            gram[b] += g.T@g
    if freq.min()<=0 or not np.array_equal(freq,pair[:,:,0].sum(1)):
        raise ValueError("sufficient statistics count")
    return freq,totals,gram,pair


def system(p, stats):
    """Exact CE gradient at the zero feedback anchor, categorical Fisher matrix."""
    freq, totals, gram, pair = stats
    if np.any(p["w"]):
        raise ValueError("first-order reduction requires zero feedback")
    s = np.tanh(p["e"])
    logits = s@p["h"]+p["b"]
    prob = np.exp(logits-logits.max(1,keepdims=True))
    prob /= prob.sum(1,keepdims=True)
    n = (V+D)*D
    A = np.zeros((n,n))
    grad = np.zeros((V+D,D))
    for b in range(V):
        design = np.empty((1+D,1+D))
        design[0,0] = freq[b]
        design[0,1:] = design[1:,0] = totals[b]
        design[1:,1:] = gram[b]
        q = prob[b]
        link = (1-s[b]**2)[:,None]*p["h"]
        curvature = (link*q)@link.T-np.outer(link@q, link@q)
        ids = np.r_[b,V:V+D]
        columns = (D*ids[:,None]+np.arange(D)).ravel()
        A[np.ix_(columns,columns)] += np.kron(design,curvature)
        residual = design[:,0,None]*q[None,:]-pair[b].T
        grad[ids] += residual@link.T
    return A/freq.sum(), grad/freq.sum()


def verify(op, anchor, rows, sender="hx", model="decode"):
    # Use a second, independent route through the generic CE implementation.
    # This small diagnostic allows missing symbols by using randomly permuted
    # training rows covering each symbol. The full run never changes the rows.
    rng=np.random.default_rng(823)
    ix=rng.permutation(len(rows))
    n=128
    while n<len(rows) and np.unique(rows[ix[:n],:T]).size<V:
        n+=128
    block=rows[ix[:n]]
    A,g = system(anchor,observations(op,anchor,block,sender))
    direction=rng.normal(size=g.shape)
    direction/=np.linalg.norm(direction)
    def value(step):
        candidate=edit(anchor,step*direction)
        ce=np.concatenate([loss(op,model,candidate,block[j:j+B])[0]
                           for j in range(0,len(block),B)])
        return ce.mean()
    eps=2e-5
    gap=abs((value(eps)-value(-eps))/(2*eps)-(direction*g).sum())
    symmetry=np.max(np.abs(A-A.T))
    if gap>2e-8 or symmetry>1e-11:
        raise ValueError((gap,symmetry))
    return dict(rows=len(block),gradient_error=float(gap),asymmetry=float(symmetry))


def edit(anchor,delta):
    return {**anchor,"e":anchor["e"]+delta[:V],"w":delta[V:]}


def initialize(rows):
    pre, params,_=factor(rows,False)
    return dict(**params,e=pre,w=np.zeros((D,D)))


def fit(op,rows,valid,test,parts,check,sender="hx",model="decode"):
    cpu,wall=process_time(),perf_counter()
    anchor=initialize(rows)
    A,g=system(anchor,observations(op,anchor,rows,sender))
    d=np.linalg.solve(A+RHO*np.eye(len(A)),-g.ravel()).reshape(g.shape)
    scores=[]
    for scale in STEPS:
        p=edit(anchor,scale*d)
        score,_=evaluate(op,model,p,valid)
        scores.append(float(score.mean()))
    best=int(np.argmin(scores))
    fitted=edit(anchor,STEPS[best]*d)
    elapsed=process_time()-cpu,perf_counter()-wall
    z,cross=evaluate(op,model,fitted,test)
    obj=dict(hash=data.HASH,parts=parts,train_tokens=len(rows)*T,test_tokens=len(test)*T,
             params=sum(v.size for v in fitted.values()),check=check,ridge=RHO,
             scales=STEPS,valid=scores,chosen=STEPS[best],cpu_s=elapsed[0],wall_s=elapsed[1],
             slope=float(np.sum(d*g)),feedback_norm=float(np.linalg.norm(fitted["w"],2)),
             test=float(z.mean()),chunks=[float(a.mean()) for a in np.array_split(z,15)],
             crossings=cross)
    return obj


def main(path):
    x,valid,test,parts=read(path)
    rows=data.windows(x)
    op=Decoder()
    check=verify(op,initialize(rows),rows)
    obj=fit(op,rows,valid,test,parts,check)
    print(json.dumps(obj,indent=2,allow_nan=False))


if __name__=="__main__":
    main(Path(sys.argv[1]))
