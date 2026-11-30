"""Exact no-old-example class updates with changing or fixed shared Gaussian covariance."""
import argparse
import json
from pathlib import Path
from time import perf_counter
import numpy as np
from scipy.linalg import solve
from sklearn.covariance import oas
from sport import PriceTable,Wire,packet,moments
from fast_inverse import FastWire


def summary_for_class(x):
    mean=x.mean(0);xc=x-mean
    return len(x),mean,xc.T@xc


def shrunk(scatter,n):
    emp=scatter/n;p=len(emp)
    mu=np.trace(emp)/p
    alpha=np.mean(emp**2)
    den=(n+1)*(alpha-mu**2/p)
    shrink=1 if den==0 else min(1,(alpha+mu**2)/den)
    return (1-shrink)*emp+shrink*mu*np.eye(p)


def lda(cov,means):
    W=solve(cov,means.T,assume_a='pos')
    return np.vstack([W,-.5*np.sum(W*means.T,axis=0)])


def compile_to_wire(U,ids,C):
    M=U@C[ids]
    alpha=4/np.max(6*abs(M[:-1]).sum(0)+abs(M[-1]))
    return M*alpha,alpha


def ratio(pred,y,mask):
    if not np.any(mask):
        return None
    return float(np.mean(pred[mask]==y[mask]))


def experiment(X,y,sub,fold,direction,wire,fast,C):
    order=np.arange(19)[::direction];initial=order[:10]
    test=np.isin(sub,[2*fold+1,2*fold+2])
    mu,sd=moments(X[(~test)&np.isin(y,initial)])
    data=np.clip((X-mu)/sd,-6,6)
    rows=[];stored_means=[];ns=[];scatter=np.zeros((72,72));first=None;cov0=None
    for count in range(10,20):
        new=initial if count==10 else order[count-1:count]
        ids=order[:count]
        t=perf_counter()
        # The update has access to new vectors only; all older contributions are summarized.
        for cls in new:
            n,m,s=summary_for_class(data[(~test)&(y==cls)])
            ns.append(n);stored_means.append(m);scatter+=s
        sm=np.stack(stored_means);cov=shrunk(scatter,sum(ns))
        online=lda(cov,sm);M,scale=compile_to_wire(online,ids,C)
        upd=perf_counter()-t
        if count==10:
            cov0=cov.copy()
        fixed=lda(cov0,sm)
        # Full example replay is deliberately separated.
        t=perf_counter()
        train=(~test)&np.isin(y,ids);xx=data[train];yy=y[train]
        means=np.stack([xx[yy==c].mean(0) for c in ids])
        residual=np.vstack([xx[yy==c]-m for c,m in zip(ids,means)])
        replay=lda(oas(residual,assume_centered=True)[0],means)
        compile_to_wire(replay,ids,C)
        replay_time=perf_counter()-t
        ix=test&np.isin(y,ids);te=np.c_[data[ix],np.ones(ix.sum())];ye=y[ix]
        surf=packet(wire,te@M).reshape(-1,18,4)
        z,fallback=fast.inverse(surf)
        h=np.log((z-.04)/(.76-z)).reshape(len(te),72)
        recovered=h@C[ids].T/scale
        raw=te@replay;sim=te@online
        if count==10:
            first=online.copy()
        expected=ids[np.argmax(raw,axis=1)]
        pred=ids[np.argmax(recovered,axis=1)]
        frozen=ids[np.argmax(te@fixed,axis=1)]
        old=np.isin(ye,initial)
        streamed_old=ids[np.argmax(recovered[old,:10],axis=1)]
        fixed_old=ids[np.argmax((te@fixed)[old,:10],axis=1)]
        base_old=initial[np.argmax(te[old]@first,axis=1)]
        assert np.array_equal(pred,expected) and np.array_equal(fixed_old,base_old)
        err=np.ptp(recovered-raw,axis=1).max()
        assert err<1e-7
        rows.append(dict(n_classes=count,n_held=len(te),old_held=int(old.sum()),new_held=int((~old).sum()),
            seen_accuracy=ratio(pred,ye,np.ones(len(ye),bool)),old_open=ratio(pred,ye,old),new_cumulative=ratio(pred,ye,~old),
            incoming=None if count==10 else ratio(pred,ye,ye==ids[-1]),old_restricted=float(np.mean(streamed_old==ye[old])),
            fixed_seen=ratio(frozen,ye,np.ones(len(ye),bool)),fixed_old_open=ratio(frozen,ye,old),
            fixed_new_cumulative=ratio(frozen,ye,~old),fixed_old_restricted=float(np.mean(fixed_old==ye[old])),
            online_vs_buffer_max_weight_error=float(np.max(abs(online-replay))),online_vs_buffer_decision_errors=int(np.sum(pred!=expected)),
            finance_vs_buffer_max_pair_error=float(err),old_restricted_changed=int(np.sum(streamed_old!=base_old)),
            fixed_old_restricted_changed=int(np.sum(fixed_old!=base_old)),fallback_groups=fallback,
            stats_update_and_compile_seconds=upd,raw_replay_and_compile_seconds=replay_time,
            numerical_stat_bytes_packed=8*(72*73//2+count*72+count+144),
            actual_array_state_bytes_with_full_scatter=int(scatter.nbytes+sm.nbytes+8*len(ns)+mu.nbytes+sd.nbytes)))
    return rows


def main():
    ap=argparse.ArgumentParser();ap.add_argument('root',type=Path);ap.add_argument('price',type=Path)
    a=ap.parse_args();d=np.load(a.root/'panels.npz')
    wire=Wire(PriceTable(a.price.read_bytes()),True);fast=FastWire(wire)
    Q=np.linalg.qr(np.random.default_rng(81306).normal(size=(72,19)),mode='reduced')[0]
    C=(np.eye(19)-np.ones((19,19))/19)@Q.T
    rows={f'{f}_{direc}':experiment(d['X'],d['y'],d['subject'],f,direc,wire,fast,C)
          for f in range(4) for direc in (1,-1)}
    end=[r[-1] for r in rows.values()];start=[r[0] for r in rows.values()];increment=[d for r in rows.values() for d in r[1:]]
    pick=lambda obj,q:float(np.mean([d[q] for d in obj]))
    res=dict(trials=rows,summary={'end_'+k:pick(end,k) for k in ('seen_accuracy','old_open','new_cumulative','old_restricted','fixed_seen','fixed_old_open','fixed_new_cumulative','fixed_old_restricted')})
    res['summary'].update(initial_old_open=pick(start,'old_open'),old_restricted_decisions_changed=sum(v['old_restricted_changed'] for v in end),
        old_restricted_denom=sum(z['old_held'] for z in end),fixed_old_restricted_decisions_changed=sum(v['fixed_old_restricted_changed'] for v in end),
        max_held_pair_error=max(z['finance_vs_buffer_max_pair_error'] for r in rows.values() for z in r),
        max_online_weight_error=max(z['online_vs_buffer_max_weight_error'] for r in rows.values() for z in r),
        update_seconds_median=float(np.median([z['stats_update_and_compile_seconds'] for z in increment])),
        replay_seconds_median=float(np.median([z['raw_replay_and_compile_seconds'] for z in increment])),
        paired_speed_ratio_median=float(np.median([z['raw_replay_and_compile_seconds']/z['stats_update_and_compile_seconds'] for z in increment])),
        transitions=len(increment),stages=sum(map(len,rows.values())),ending_packed_bytes=end[0]['numerical_stat_bytes_packed'],
        ending_actual_dense_array_bytes=end[0]['actual_array_state_bytes_with_full_scatter'])
    (a.root/'streaming.json').write_text(json.dumps(res,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
