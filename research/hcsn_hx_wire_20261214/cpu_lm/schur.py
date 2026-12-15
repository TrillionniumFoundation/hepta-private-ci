"""Eliminate vocabulary blocks, apply a damped Fisher operator without assembling it."""
from pathlib import Path
from time import process_time, perf_counter
import json
import sys

from train import Kernel, read, data, np, V, D, T, B, evaluate
from scipy.sparse.linalg import LinearOperator, cg
from decode import Decoder
from fisher import initialize, observations, system, edit, RHO, STEPS


def stats(op, p, rows):
    if np.any(p["w"]):
        raise ValueError("the anchor must have zero feedback")
    s = np.tanh(p["e"])
    slope = 1-s*s
    link = p["h"]
    q = s@link+p["b"]
    q -= q.max(1,keepdims=True)
    np.exp(q,out=q)
    q /= q.sum(1,keepdims=True)
    mu = q@link.T
    fisher = np.empty((V,D,D))
    for b in range(V):
        center = slope[b,:,None]*(link-mu[b,:,None])
        fisher[b] = (center*q[b])@center.T
    freq = np.zeros(V)
    total = np.zeros((V,D))
    gram = np.zeros_like(fisher)
    ge, gw = np.zeros((V,D)), np.zeros((D,D))
    for j in range(0,len(rows),B):
        x = rows[j:j+B]
        token = np.ascontiguousarray(x[:,:T])
        m, _, _ = Kernel.move(op,"hx",p["e"][token],p["w"])
        m[:,1:] = m[:,:-1].copy()
        m[:,0] = 0
        # No per-context by target pair accumulator is necessary.
        residual = np.ascontiguousarray(slope[token]*(mu[token]-link.T[x[:,1:]]))
        ge += op.scatter(token,residual)
        state = m.reshape(-1,D)
        gw += state.T@residual.reshape(-1,D)
        total += op.scatter(token,m)
        ids = token.ravel()
        freq += np.bincount(ids,minlength=V)
        order = np.argsort(ids,kind="stable")
        matrices = state[order]
        ends = np.cumsum(np.bincount(ids,minlength=V))
        for b,(a,z) in enumerate(zip(np.r_[0,ends[:-1]],ends)):
            g = matrices[a:z]
            gram[b] += g.T@g
    n = float(freq.sum())
    return freq/n,total/n,gram/n,ge/n,gw/n,fisher


def eliminate(freq,total,gram,ge,gw,curv,ridge=RHO):
    """Solve the Schur system by diagonally preconditioned conjugate gradients."""
    if ridge <= 0:
        raise ValueError("strictly positive damping is required")
    eye = np.eye(D)
    blocks = freq[:,None,None]*curv+ridge*eye
    # Apply the inverses of V independent D-by-D blocks to multiple RHS.
    x = np.linalg.solve(blocks,curv)
    middle = curv@x
    t = total[:,:,None]
    rhs = -gw+np.sum(t*(ge[:,None,:]@x),axis=0)

    def action(v):
        w = v.reshape(D,D)
        a = gram@w@curv
        b = t*((total@w)[:,None,:]@middle)
        return (ridge*w+(a-b).sum(0)).ravel()

    diagonal = (ridge + np.diagonal(gram,axis1=1,axis2=2).T @ np.diagonal(curv,axis1=1,axis2=2)
                - (total**2).T @ np.diagonal(middle,axis1=1,axis2=2)).ravel()
    if diagonal.min()<=0:
        raise ValueError("Schur diagonal")
    shape = (D*D,D*D)
    S = LinearOperator(shape,matvec=action,dtype=float)
    M = LinearOperator(shape,matvec=lambda v:v/diagonal,dtype=float)
    history = []
    w,info = cg(S,rhs.ravel(),M=M,rtol=1e-11,atol=0.,maxiter=8*D*D,
                callback=lambda _:history.append(None))
    if info:
        raise ArithmeticError(("CG did not converge",info))
    w = w.reshape(D,D)
    e = np.linalg.solve(blocks,-ge[:,:,None]-curv@(total@w)[:,:,None])[:,:,0]
    d = np.vstack((e,w))
    # Full joint residual without materializing the full linear system.
    re = ge+ridge*e+((freq[:,None]*e+total@w)[:,None,:]@curv)[:,0,:]
    rw = gw+ridge*w+((gram@w+t*e[:,None,:])@curv).sum(0)
    residual = float(np.linalg.norm(np.vstack((re,rw))))
    return d,dict(iterations=len(history),residual=residual,linear_error_bound=residual/ridge)


def run(op,rows,valid,test):
    cpu,wall=process_time(),perf_counter()
    p=initialize(rows)
    moments=stats(op,p,rows)
    d,log=eliminate(*moments)
    valid_scores=[]
    for scale in STEPS:
        z,_=evaluate(op,"decode",edit(p,scale*d),valid)
        valid_scores.append(float(z.mean()))
    choice=STEPS[int(np.argmin(valid_scores))]
    fitted=edit(p,choice*d)
    elapsed=[process_time()-cpu,perf_counter()-wall]
    z,_=evaluate(op,"decode",fitted,test)
    log.update(valid=valid_scores,chosen=choice,test=float(z.mean()),
               moment_bytes=sum(v.nbytes for v in moments),dense_fisher_bytes=8*d.size**2,
               schur_dimension=D*D,dense_dimension=d.size)
    return d,log,elapsed


def main(path):
    x,valid,test,parts=read(path)
    rows=data.windows(x)
    op=Decoder()
    anchor=initialize(rows)
    A,g=system(anchor,observations(op,anchor,rows))
    dense=np.linalg.solve(A+RHO*np.eye(len(A)),-g.ravel()).reshape(g.shape)
    del A,g
    times=[]
    for i in range(3):
        d,metrics,elapsed=run(op,rows,valid,test)
        if i and metrics!=prior:
            raise ValueError("nonrepeating matrix-free solution")
        times.append(elapsed)
        prior=metrics
    gap=float(np.linalg.norm(d-dense))
    if not gap<1e-8 or gap>metrics["linear_error_bound"]+1e-10:
        raise ValueError((gap,metrics))
    print(json.dumps(dict(hash=data.HASH,parts=parts,train_tokens=len(rows)*T,
                          test_tokens=len(test)*T,ridge=RHO,update_l2_difference=gap,
                          metrics=metrics,times=times),indent=2,allow_nan=False))


if __name__=="__main__":
    main(Path(sys.argv[1]))
