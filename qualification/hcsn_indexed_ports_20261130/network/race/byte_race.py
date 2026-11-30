"""Stable relative-probability inversion for a full byte vocabulary competing to spike first."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
import numpy as np
from scipy.special import log_ndtr,logsumexp
from race import Race

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent.parent/'lamperti/byte_tree/scale'))
from scale import model

def log_geometry(r,u):
    low=-12.-u.max();high=5.-u.min()
    l=.5*(high+low)+.5*(high-low)*r.nodes;w=.5*(high-low)*r.weights
    a=l[:,None]+u;t=np.exp(a);s=np.sqrt(t)
    lh=-.5*np.log(2*np.pi)-.5*a-(1-t)**2/(2*t)
    n=log_ndtr((1-t)/s);b=2+log_ndtr((-1-t)/s)
    ls=n+np.log(-np.expm1(np.minimum(b-n,-1e-14)))
    logs=ls.sum(1);hz=lh-ls
    contributions=np.log(w)[:,None]+logs[:,None]+hz
    lp=logsumexp(contributions,axis=0)
    posterior=np.exp(contributions-lp)
    J=-posterior.T@np.exp(hz)
    np.fill_diagonal(J,0.);np.fill_diagonal(J,-J.sum(1))
    mean=np.exp(low)+np.dot(w,np.exp(l+logs))
    return lp,J,mean

def invert_relative(r,p):
    k=len(p);anchor=int(np.argmax(p));inds=np.arange(k)!=anchor
    logp=np.log(p);target=(logp-logp[anchor])[inds];u=np.zeros(k);trace=[]
    for it in range(60):
        lp,j,m=log_geometry(r,u);delta=(lp-lp[anchor])[inds]-target
        err=float(np.max(abs(delta)));trace.append(err)
        if err<2e-10:return u,trace
        du=np.zeros(k);du[inds]=np.linalg.solve((j-j[anchor])[inds][:,inds],delta)
        largest=np.max(abs(du))
        if largest>1.5:du*=1.5/largest
        for k0 in range(16):
            un=u-du*2**(-k0);next_lp,_,_=log_geometry(r,un)
            residual=(next_lp-next_lp[anchor])[inds]-target
            if np.linalg.norm(residual)<np.linalg.norm(delta):u=un;break
        else:raise ArithmeticError(('relative inverse stalled',trace))
    raise ArithmeticError(('relative inverse budget',trace))

def source(args):
    base=args.data/str(args.seed);dev=json.loads(base.with_suffix('.dev.json').read_bytes())
    assert hashlib.sha256(base.with_suffix('.npz').read_bytes()).hexdigest()==dev['checkpoint_sha256']
    src=np.load(base.with_suffix('.npz'));n=len(src['keys']);c=np.zeros(256*n,dtype=np.uint32);c[src['indices']]=src['counts'];c=c.reshape(n,256)
    best=dev['selected'];p=model(c,src['levels'],src['parents'],best['smoothing'],best['strength'])
    counts=c.sum(1).astype('i8');indices=np.arange(1,n)
    order=indices[np.lexsort((indices,-counts[1:]))];mid=len(order)//2
    chosen=np.r_[0,order[:5],order[mid-2:mid+3],order[-5:]]
    assert len(np.unique(chosen))==16
    return chosen,p[chosen],counts[chosen]

def fit(a):
    table=json.loads(a.table.read_bytes());r=Race(table,256);verify=Race(table,512)
    chosen,ps,counts=source(a);rows=[];walls=[];raw=[]
    for group,p,n in zip(chosen,ps,counts):
        tick=time.perf_counter()
        try:
            u0,route=r.invert(p);l0,_,_=log_geometry(verify,u0)
            old=dict(max_abs_probability=float(abs(np.exp(l0)-p).max()),max_abs_log_ratio=float(abs(l0-np.log(p)).max()),steps=len(route)-1)
        except (ArithmeticError,np.linalg.LinAlgError) as e:old=dict(error=str(e.args[0])[:160])
        old['seconds']=time.perf_counter()-tick
        tick=time.perf_counter();u,history=invert_relative(r,p);lp,j,m=log_geometry(r,u)
        w=[]
        for delay in [.05,.1]:
            z=np.exp(-u/2)*np.sqrt(delay/m);x=r.inverse_z(z)
            if not np.all(np.isfinite(x)):raise ValueError('requested physical clock exceeds price-table domain')
            w.append(r.V/(1+x))
        solve=time.perf_counter()-tick
        certified=[]
        for b in w:
            recovered=r.cell.z(r.V/b-1)
            l2,_,mm=log_geometry(verify,-2*np.log(recovered))
            certified.append(dict(max_abs_log_ratio=float(abs(l2-np.log(p)).max()),max_probability_error=float(abs(np.exp(l2)-p).max()),
                                  sum_error=float(abs(np.exp(l2).sum()-1)),mean_time=float(mm)))
        arrays=np.array(w);walls.append(arrays);raw.append(p)
        rows.append(dict(group=int(group),training_visits=int(n),smallest_training_probability=float(p.min()),
                         largest_training_probability=float(p.max()),ordinary_absolute_solver=old,log_odds_solver_steps=len(history)-1,
                         seconds=solve,independent_reprice=certified,wall_range=[float(arrays.min()),float(arrays.max())]))
    dest=a.out/f'{a.seed}.byte_walls.npz';np.savez_compressed(dest,rows=chosen,wall=walls,training_probability=raw)
    (a.out/f'{a.seed}.byte_dev.json').write_text(json.dumps(dict(seed=a.seed,groups=rows,sha256=hashlib.sha256(dest.read_bytes()).hexdigest()),indent=2)+'\n')

def test(a):
    table=json.loads(a.table.read_bytes());r=Race(table,512)
    dest=a.out/f'{a.seed}.byte_walls.npz';dev=json.loads((a.out/f'{a.seed}.byte_dev.json').read_bytes())
    assert dev['sha256']==hashlib.sha256(dest.read_bytes()).hexdigest()
    bank=np.load(dest);ids=np.fromfile(a.data/f'{a.seed}.test.index',dtype='<u4')
    y=np.fromfile(a.data/'test.bin',dtype='u1')[1:1+len(ids)]
    strong=[];ordinary=[];wins=[];routes=[]
    for j,group in enumerate(bank['rows']):
        where=np.flatnonzero(ids==group);label=y[where];z=r.cell.z(r.V/bank['wall'][j,0]-1)
        lp,_,_=log_geometry(r,-2*np.log(z))
        strong.extend(lp[label]);ordinary.extend(np.log(bank['training_probability'][j,label]));routes.append(len(where))
        if j==0:
            rng=np.random.default_rng(a.seed);count=np.zeros(256,dtype=int);delay=0.
            for k in range(16):
                t=rng.wald(1,1,size=(4096,256))*z**2;count+=np.bincount(t.argmin(1),minlength=256);delay+=t.min(1).sum()
            wins=dict(samples=int(count.sum()),winners_observed=int((count>0).sum()),total_classes=256,mean_delay=delay/count.sum(),
                      counts=count.tolist())
    strong=np.asarray(strong);ordinary=np.asarray(ordinary);total=len(strong)
    assert total>0
    report=dict(seed=a.seed,total_held_corpus=len(ids),conditioned_on_registered_groups=total,coverage=total/len(ids),
                samples_by_group=routes,expected_BPB_from_actual_walls=float(-strong.mean()/np.log(2)),
                reference_BPB=float(-ordinary.mean()/np.log(2)),max_observed_token_logprob_error=float(abs(strong-ordinary).max()),
                root_first_spike_trials=wins)
    (a.out/f'{a.seed}.byte_test.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for val in ['data','table','out']:p.add_argument(val,type=Path)
    p.add_argument('seed',type=int);p.add_argument('stage',choices=['fit','test'])
    a=p.parse_args();a.out.mkdir(exist_ok=True,parents=True);(fit if a.stage=='fit' else test)(a)