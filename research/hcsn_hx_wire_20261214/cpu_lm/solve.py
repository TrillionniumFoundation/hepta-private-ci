"""No-BP conditional log-probability factorization and HX state assignment."""
import json
from pathlib import Path
import sys
from time import perf_counter, process_time

from decode import Decoder
from train import Kernel, data, read, np, T, D, V, B, evaluate, logits

ALPHA = 20.


def context(rows):
    """Context ID [previous letter or reset, current letter]."""
    now = rows[:,:T].astype(np.int64)
    prev = np.full_like(now,V)
    prev[:,1:] = now[:,:-1]
    return prev*V+now


def factor(rows, triple):
    ids = context(rows)
    idx = ids*V+rows[:,1:]
    n = np.bincount(idx.ravel(),minlength=(V+1)*V*V).reshape(V+1,V,V)
    if n.sum()!=rows.shape[0]*T:
        raise ValueError("lost or repeated targets")
    counts = n.sum(0)
    prob = (counts+.5)/(counts.sum(1,keepdims=True)+.5*V)
    if triple:
        prob = (n+ALPHA*prob)/(n.sum(2,keepdims=True)+ALPHA)
        counts = n.reshape(-1,V)
    weight = counts.sum(1)
    logits0 = np.log(prob.reshape(-1,V))
    logits0 -= logits0.mean(1,keepdims=True)
    bias = np.average(logits0,axis=0,weights=weight)
    target = logits0-bias
    _,sigma,right = np.linalg.svd(target*np.sqrt(weight[:,None]),full_matrices=False)
    modes = right[:D]
    coeff = target@modes.T
    scale = .8/np.abs(coeff).max(0)
    drive = coeff*scale
    if np.max(np.abs(drive))>=1:
        raise ValueError("infeasible inverse target")
    params=dict(b=bias,h=modes/scale[:,None])
    meta=dict(explained=float((sigma[:D]**2).sum()/(sigma**2).sum()),
              contexts=int((weight>0).sum()),max_drive=float(np.max(np.abs(drive))))
    return np.ascontiguousarray(np.arctanh(drive)),params,meta


def fit_dynamic(op, rows, pre, params):
    """Accumulate K'K and K'U in bounded memory. One pass over complete blocks."""
    gram = np.zeros((V+D,V+D))
    rhs = np.zeros((V+D,D))
    total, inverse_err, zero = 0., 0., np.zeros((D,D))
    for j in range(0,len(rows),B):
        r = rows[j:j+B]
        ids = np.ascontiguousarray(r[:,:T])
        drive = pre[context(r)]
        wire, _, _ = Kernel.move(op,"hx",drive,zero)
        value, _ = op.receive(wire)
        if np.max(np.abs(value))>=1:
            raise ValueError("unreachable teacher")
        z = np.arctanh(value)
        inverse_err = max(inverse_err,float(np.abs(z-drive).max()))
        prev = np.zeros_like(wire)
        prev[:,1:] = wire[:,:-1]
        k = prev.reshape(-1,D)
        u = z.reshape(-1,D)
        gram[:V,V:] += op.scatter(ids,prev)
        gram[V:,V:] += k.T@k
        rhs[:V] += op.scatter(ids,z)
        rhs[V:] += k.T@u
        total += (u*u).sum()
    freq = np.bincount(rows[:,:T].ravel(),minlength=V)
    gram[:V,:V] = np.diag(freq)
    gram[V:,:V] = gram[:V,V:].T
    if freq.min()==0:
        raise ValueError("unseen letter")
    theta = np.linalg.solve(gram,rhs)
    rank=int(np.linalg.matrix_rank(gram))
    if rank<V+D or inverse_err>1e-10:
        raise ValueError("singular system or mismatched inversion")
    rms=float(np.sqrt(max(0.,total-(rhs*theta).sum())/(len(rows)*T*D)))
    static = dict(**params,e=rhs[:V]/freq[:,None],w=zero)
    fitted = dict(**params,e=theta[:V],w=theta[V:])
    return fitted,static,dict(rank=rank,condition=float(np.sqrt(np.linalg.cond(gram))),
                            max_inverse_error=inverse_err,preact_rms=rms,
                            feedback_norm=float(np.linalg.norm(theta[V:],ord=2)))


def run(op, rows, valid, test, triple):
    cpu,wall = process_time(),perf_counter()
    target,params,meta = factor(rows,triple)
    if triple:
        fitted,static,metrics = fit_dynamic(op,rows,target,params)
        meta.update(metrics)
    else:
        fitted=dict(**params,e=target,w=np.zeros((D,D)))
    val, _ = evaluate(op,"decode",fitted,valid)
    meta.update(cpu_s=process_time()-cpu,wall_s=perf_counter()-wall,validation=float(val.mean()),
                params=sum(v.size for v in fitted.values()))
    z,down = evaluate(op,"decode",fitted,test)
    meta.update(test=float(z.mean()),chunks=[float(a.mean()) for a in np.array_split(z,15)],
                crossings=down)
    if triple:
        # Same assignment target and head. Remove feedback, refit only token intercepts.
        z0,_=evaluate(op,"decode",static,test)
        meta["without_feedback"]=float(z0.mean())
    else:
        a=test[:8]
        baseline=logits(op,"decode",fitted,a)[0]
        check=(np.tanh(target[a[:,:T]])@params["h"]+params["b"]).reshape(-1,V)
        meta["max_logit_error"]=float(np.abs(baseline-check).max())
        if meta["max_logit_error"]>1e-10:
            raise ValueError("low-rank bigram transfer")
    return meta


def main(path):
    x,valid,test,parts=read(path)
    rows=data.windows(x)
    op=Decoder()
    # Warm the kernels with a small training-only sample.
    evaluate(op,"decode",dict(e=np.zeros((V,D)),w=np.zeros((D,D)),
                               h=np.zeros((D,V)),b=np.zeros(V)),rows[:B])
    result=dict(hash=data.HASH,parts=parts,train_tokens=len(rows)*T,
                test_tokens=len(test)*T,trigram_pseudocount=ALPHA,
                rank_bigram=run(op,rows,valid,test,False),rank_trigram=run(op,rows,valid,test,True))
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=="__main__":
    main(Path(sys.argv[1]))
