"""Globally least training-output drift for gallery-independent target directions."""
import json
from pathlib import Path
import numpy as np
from scipy.linalg import cho_solve, solve_triangular
import hashlib
from time import perf_counter

HERE=Path(__file__).resolve().parent


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def fit(x, raw, target, H):
    # Only the eight selected directions enter the fit. No gallery candidate is an argument.
    direction=target/np.linalg.norm(target,axis=1,keepdims=True)
    floor=.05*np.linalg.norm(raw,axis=1)
    X=solve_triangular(np.linalg.cholesky(H),x.T,lower=True).T
    G=X@X.T
    metric=np.linalg.solve(G,np.eye(len(raw)))
    Q=metric*(direction@direction.T)
    b=np.sum((metric@raw)*direction,axis=1)
    feasible=None
    for active_mask in range(1<<len(raw)):
        on=(active_mask&(1<<np.arange(len(raw))))!=0
        free=~on
        scale=floor.copy()
        if free.any():
            scale[free]=np.linalg.solve(Q[np.ix_(free,free)],b[free]-Q[np.ix_(free,on)]@floor[on])
        g=Q@scale-b
        if (scale>=floor-1e-10).all() and (g[on]>=-1e-10).all():
            feasible=scale,g,on
            break
    if feasible is None:raise ArithmeticError("No positive ray solution satisfies optimality")
    s,g,on=feasible
    residual=s[:,None]*direction-raw
    lift=cho_solve((np.linalg.cholesky(H),True),x.T)@metric
    delta=(lift@residual).T
    assert abs(x@delta.T-residual).max()<1e-8
    cost=np.einsum('ij,ij->',residual,metric@residual)
    return delta,dict(chosen_to_original_norm_ratios=(s/np.linalg.norm(raw,axis=1)).tolist(),
        positive_norm_floors_active=int(on.sum()),training_raw_drift_optimum=cost,
        min_active_gradient=float(g[on].min()) if on.any() else None,
        max_free_abs_gradient=float(abs(g[~on]).max()) if (~on).any() else None)


def main():
    seal=json.loads((HERE/'expansion.json').read_text())
    heads={}
    rows={}
    for seed in (17,41,73):
        path=HERE/f'sufficient-{seed}.npz'
        assert digest(path)==seal['seeds'][str(seed)]['sufficient_sha256']
        with np.load(path) as bank:
            x=bank['edit_keys'].astype(float)
            y=bank['reference'].astype(float)
            t=bank['text'][bank['target_rows']].astype(float)
            H=bank['training_second_moment']
            start=perf_counter()
            delta,stats=fit(x,y,t,H)
            stats['solve_seconds']=perf_counter()-start
            heads[f's{seed}_ray']=(bank['parent_weight'].astype(float)+delta).astype('f4')
            rows[seed]=stats
    np.savez_compressed(HERE/'ray_heads.npz',**heads)
    (HERE/'ray_seal.json').write_text(json.dumps(dict(protocol_sha256=digest(HERE/'RAY_PROTOCOL.md'),
        source_sha256=digest(Path(__file__)),heads_sha256=digest(HERE/'ray_heads.npz'),seeds=rows),
        indent=2,allow_nan=False)+'\n')


if __name__=='__main__':main()
