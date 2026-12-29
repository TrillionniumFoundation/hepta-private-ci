"""Evaluate direct protected ACT changes under a background covariance metric."""
import argparse
import json
from pathlib import Path
import tempfile
import numpy as np
from native import Native
from program import episodes, pick
from stem import Stem, check, digest
from protected import edit


def suite(gen):
    a,c,v,t = [episodes(73111+10*gen+i,n,8) for i,n in enumerate((4,12,8,16))]
    peer = np.repeat(a[:1],4,axis=0)
    peer[:,:,8:12] = -t[:4,:,8:12]
    return np.concatenate((a,c,v,t,peer))


def solve(w,h,k,x,delta,gamma):
    # M = I + gamma X'X/n. Compute M^(-1/2) on the row space of X only.
    u, s, vt = np.linalg.svd(x.astype(np.float64),full_matrices=False)
    a = 1/np.sqrt(1+gamma*s*s/len(x))-1
    def whiten(z):
        z = z.astype(np.float64)
        return z+((z@vt.T)*a)@vt
    # Solve in double precision to avoid quantizing whitened coordinates.
    b = np.vstack((h,k)).astype(np.float64)
    rhs = np.vstack((delta,np.zeros((len(k),4))))
    z, _, rank, _ = np.linalg.lstsq(whiten(b),rhs,rcond=1e-10)
    d = whiten(z.T)
    p = (w.astype(np.float64)+d).astype(np.float32)
    stored = p.astype(np.float64)-w
    error = float(np.max(abs(b@p.T-b@w.T-rhs)))
    executed = float(np.max(abs((b.astype('f')@p.T-b.astype('f')@w.T)-rhs)))
    norm = float(np.linalg.norm(stored))
    check(np.isfinite(p).all() and max(error,executed)<2e-5,'nonfinite/inaccurate ACT update')
    if norm > 1:
        return w.copy(),dict(norm=norm, admitted=False, rejection='norm budget', rank=int(rank))
    if gamma == 0:
        q,_ = edit(w,h,h.astype('d')@w.T+delta,k,max_norm=1)
        check(np.max(abs(p-q)) < 2e-5, 'metric baseline')
    return p, dict(norm=norm,admitted=True,rank=int(rank),anchor_error=error,executed=executed)


def assess(w,p,keys,x,delta):
    metrics = {}
    for name, sl in [('selection',slice(16,24)),('evaluation',slice(24,40))]:
        pre, after = [keys[sl]@a.T for a in (w,p)]
        mask = x[sl,:,16:20].astype(bool)
        drift = abs(after-pre)
        metrics[name] = dict(mae=float(drift.mean()),max=float(drift.max()),
              flips=int((pick(pre,mask)!=pick(after,mask)).sum()))
    shifts = keys[40:,:4]@p.T-keys[40:,:4]@w.T
    metrics['peer_mae'] = float(abs(shifts-delta).mean())
    metrics['peer_target_mae'] = float(abs(shifts-delta)[:,delta!=0].mean())
    return metrics


def experiment(path,op):
    model = Stem.load(path/'weights.npz')
    x1,x2 = suite(1),suite(2)
    hx,_ = model.run(np.vstack((x1,x2)),native=op)
    first,second = np.split(hx,2)
    old = first[0,:4]
    original = model.head[20:24].copy()
    def candidates(keys,x,w,col,prior):
        delta = np.zeros((4,4))
        delta[:,col] = (.12 if col==0 else -.12)
        h = keys[0,:4]
        k = keys[1:4].reshape(-1,model.d+1)
        if prior is not None:
            k = np.vstack((k,prior))
        background = keys[4:16].reshape(-1,model.d+1)
        options = []
        for gamma in (0,10,1000):
            p,info = solve(w,h,k,background,delta,gamma)
            options.append((p,dict(strength=gamma,**info)))
        return options,delta
    choices,d1 = candidates(first,x1,original,0,None)
    losses = [float(abs(first[16:24]@p.T-first[16:24]@original.T).mean()) if info["admitted"] else float("inf") for p,info in choices]
    selected = int(np.argmin(losses)) if np.isfinite(losses).any() else 0
    learned = choices[selected][0]
    result = dict(chosen=choices[selected][1]['strength'],g1=[],g2={},parent=digest(original))
    for p,info in choices:
        result['g1'].append(dict(**info,**assess(original,p,first,x1,d1)))
    prior = np.vstack((old,first[1:4].reshape(-1,model.d+1)))
    weights = {'M1':learned,'M0':original}
    for mi,w in enumerate((original,learned)):
        options,d2 = candidates(second,x2,w,1,prior)
        for ai,index in enumerate((0,selected)):
            p, info = options[index]
            label = f'M{mi}A{ai}'
            weights[label] = p
            metrics = assess(w,p,second,x2,d2)
            common = abs(second[24:40]@p.T-second[24:40]@original.T)
            result['g2'][label] = dict(**info,**metrics,
                previous_vs_requested_max=float(abs(old@p.T-old@original.T-d1).max()),
                common_unrelated_mae=float(common.mean()),sha256=digest(p))
    result.update(native=op.report, scope='offline synthetic ACT, no release')
    with (path/'act_heads.npz').open('xb') as f:
        np.savez_compressed(f,**weights)
    check(np.array_equal(model.head[20:24],original),'uncommitted edit changed parent')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('paths',type=Path,nargs='+')
    for path in parser.parse_args().paths:
        with tempfile.TemporaryDirectory() as directory:
            result = experiment(path,Native(directory))
        with (path/'locality.json').open('x') as out:
            json.dump(result,out,indent=2,allow_nan=False)
        print(path,result['chosen'],[(r['evaluation'],r['peer_target_mae']) for r in result['g1']],flush=True)
