"""Function-preserving direct-head follow-up; predeclared exploratory reuse."""
import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np

import core
from run_study import arrays, save, sha, SEEDS

HERE = Path(__file__).resolve().parent


def full_directions(x, text, y, w):
    new = y < 36
    z, keys = x @ w, text @ w
    keys /= np.linalg.norm(keys, axis=1, keepdims=True)
    target = np.linalg.norm(z[new], axis=1, keepdims=True) * keys[y[new]] - z[new]
    gram = x[new].T @ x[new] / new.sum() + x[~new].T @ x[~new] / (~new).sum()
    ridge = .001 * np.trace(gram) / x.shape[1]
    delta = np.linalg.solve(gram + ridge * np.eye(x.shape[1]), x[new].T @ target / new.sum())
    u, s, vt = np.linalg.svd(delta, full_matrices=False)
    q = np.einsum('ir,rj->rij', u[:, :16], vt[:16])
    return q, np.einsum('r,rij->ij', s[:16], q), {'ridge': float(ridge), 'singular_values': s.tolist()}


def radius(delta, w):
    return delta * (.20 * np.linalg.norm(w) / max(np.linalg.norm(delta), 1e-30))


def all_label_gradient(x, text, y, w, parent):
    z, (u, v, an, bn) = core.scores(x, text, w, cache=True)
    g = core.softmax(z)
    g[np.arange(len(y)), y] -= 1
    new = y < 36
    g[new] /= new.sum()
    g[~new] /= (~new).sum()
    du, dv = 12 * g @ v, 12 * g.T @ u
    da = (du-u*np.sum(u*du, axis=1, keepdims=True))/an
    db = (dv-v*np.sum(v*dv, axis=1, keepdims=True))/bn
    loss = -core.logsoftmax(z)[np.arange(len(y)), y]
    delta = w-parent
    return float(loss[new].mean()+loss[~new].mean()+.001*np.sum(delta**2)), x.T@da+text.T@db+.002*delta


def gradient_check():
    rng = np.random.default_rng(30211)
    x, t, w = rng.normal(size=(60, 9)), rng.normal(size=(72, 9)), rng.normal(size=(9, 13))
    y, w0 = np.arange(60), w+.01*rng.normal(size=w.shape)
    loss, g = all_label_gradient(x,t,y,w,w0)
    errors=[]
    for _ in range(4):
        q=rng.normal(size=w.shape);q/=np.linalg.norm(q)
        fd=(all_label_gradient(x,t,y,w+1e-5*q,w0)[0]-all_label_gradient(x,t,y,w-1e-5*q,w0)[0])/2e-5
        errors.append(abs(fd-float(np.sum(g*q))))
    if max(errors)>2e-7:raise ValueError('joint gradient')
    return {'loss':loss,'fd_abs_errors':errors}


def train_bp(x, text, y, w0, basis, target_mode, prefix):
    started=time.perf_counter()
    variable=np.zeros(len(basis)) if basis is not None else w0.copy()
    m,v=np.zeros_like(variable),np.zeros_like(variable)
    reference=core.softmax(core.scores(x,text,w0))
    prefix_head=w0.copy();prefix_step=0;history=[]
    for step in range(1,129):
        w=w0+np.einsum('r,rij->ij',variable,basis) if basis is not None else variable
        if target_mode=='all_labels':
            loss,g=all_label_gradient(x,text,y,w,w0)
        else:
            loss,g=core.objective_gradient(x,text,y,w,w0,reference)
        if basis is not None:g=np.einsum('rij,ij->r',basis,g)
        m=.9*m+.1*g;v=.999*v+.001*g*g
        variable-=.003*(m/(1-.9**step))/(np.sqrt(v/(1-.999**step))+1e-8)
        if basis is not None:
            variable*=min(1.,.20*np.linalg.norm(w0)/max(np.linalg.norm(variable),1e-30))
            actual=w0+np.einsum('r,rij->ij',variable,basis)
        else:
            variable=w0+core.capped(variable-w0,w0)
            actual=variable
        elapsed=time.perf_counter()-started
        history.append({'step':step,'loss_before':loss,'elapsed_s':elapsed})
        if elapsed<=prefix:
            prefix_head=actual.copy();prefix_step=step
    return actual-w0,prefix_head-w0,history,{'actual_updates':128,'fit_s':time.perf_counter()-started,'prefix_s':prefix,'prefix_terminal_step':prefix_step}


def validate_protocol(p):
    for name,h in p['source_sha256'].items():
        if sha(HERE/name)!=h:raise ValueError(('source changed',name))


def fit(p,out):
    validate_protocol(p);out.mkdir(exist_ok=False)
    save(out/'NUMERICAL.json',gradient_check())
    rows={};weights={};deltas={};began=time.perf_counter()
    for seed in SEEDS:
        started=time.perf_counter()
        d=arrays(seed,'basis.npz',p)
        x,t,w,dev=[d[k].astype('float64') for k in ('train','text','W0','dev')]
        y,dy=d['train_y'],d['dev_y']
        parent=core.scores(x,t,w)
        setup=time.perf_counter();q,frozen,spectral=full_directions(x,t,y,w)
        setup_s=time.perf_counter()-setup
        probe=time.perf_counter();j,eps=core.forward_probe(x,t,w,q);probe_s=time.perf_counter()-probe
        core_start=time.perf_counter();raw=core.secant_delta(j,parent,y,q,'secant');solver_s=time.perf_counter()-core_start
        initial={'full_raw':core.capped(raw,w),'full_radius':radius(raw,w),
                 'unprotected_radius':radius(core.secant_delta(j,parent,y,q,'unprotected'),w),
                 'wrong_radius':radius(core.secant_delta(j,parent,y,q,'wrong_target'),w),
                 'frozen_full_radius':radius(frozen,w)}
        rng=np.random.default_rng(629173+seed);initial['random_full_radius']=radius(rng.normal(size=w.shape),w)
        null_start=time.perf_counter();nq,_,_,_=core.directions(x,t,y,w)
        nj,_=core.forward_probe(x,t,w,nq)
        nraw=core.secant_delta(nj,parent,y,nq,'secant')
        initial['null_radius']=radius(nraw,w);null_total_s=time.perf_counter()-null_start
        trace={};prefix=None
        def select(arm,delta,extra):
            tick=time.perf_counter()
            candidates=[('keep',w)]+[(f'scale{s:g}',w+s*delta) for s in (.25,.5,1.)]
            selected,decision=core.choose(dev,t,dy,w,candidates)
            elapsed=time.perf_counter()-tick
            decision.update(extra);decision['selection_s']=elapsed
            decision['text_max_abs_delta_after_f32']=float(np.max(np.abs(t@(selected.astype('float64')-w))))
            trace[arm]=decision;weights[f'{seed}/{arm}']=selected;deltas[f'{seed}/{arm}']=delta.astype('float64')
            return elapsed
        for arm,delta in initial.items():
            seconds=select(arm,delta,{'basis_s':setup_s,'probe_s':probe_s,'solver_s':solver_s,'null_recomputed_s':null_total_s if arm=='null_radius' else 0.})
            if arm=='full_radius':prefix=setup_s+probe_s+solver_s+seconds
        for label,basis,mode in [('bp_full_function',None,'retention_kl'),('bp_subspace_function',q,'retention_kl'),('bp_full_joint_labels',None,'all_labels')]:
            full,terminal,history,cost=train_bp(x,t,y,w,basis,mode,prefix)
            select(label,full,{**cost,'scope':'128 actual gradient steps then4 common dev scales'})
            select(label+'_prefix',terminal,{**cost,'scope':'one actual measured optimizer prefix then4 common dev scales; not full-process time matching'})
            save(out/f'TRACE_{seed}_{label}.json',history)
        weights[f'{seed}/parent']=w.astype('float32')
        trace['parent']={'name':'keep','index':0,'parent':core.metrics(core.scores(dev,t,w),dy)}
        rows[str(seed)]={'methods':trace,'probe_epsilon':eps,'full_spectral':spectral,'parent_wall_s':time.perf_counter()-started,'prefix_budget_s':prefix}
        print(json.dumps({'seed':seed,'wall_s':rows[str(seed)]['parent_wall_s'],'dev_choices':{a:r['name'] for a,r in trace.items()}}),flush=True)
    np.savez_compressed(out/'SELECTED_HEADS.npz',**weights)
    np.savez_compressed(out/'RAW_DELTAS.npz',**deltas)
    save(out/'SELECTION.json',{'protocol_sha256':sha(HERE/'ROUND2_PROTOCOL.json'),'heads_sha256':sha(out/'SELECTED_HEADS.npz'),'deltas_sha256':sha(out/'RAW_DELTAS.npz'),'parents':rows,'held_decoded':False,'finish_unix_ns':time.time_ns(),'total_wall_s':time.perf_counter()-began})


def confirm(p,out):
    validate_protocol(p);seal=json.loads((out/'SELECTION.json').read_text())
    if seal['protocol_sha256']!=sha(HERE/'ROUND2_PROTOCOL.json') or seal['heads_sha256']!=sha(out/'SELECTED_HEADS.npz'):raise ValueError('seal')
    rows={};pred={};losses={};started=time.perf_counter();actors0=None
    with np.load(out/'SELECTED_HEADS.npz',allow_pickle=False) as heads:
        for seed in SEEDS:
            d=arrays(seed,'held.npz',p);x,t=[d[k].astype('float64') for k in ('held','text')];y=d['held_y']
            actors=np.array([str(v).split('_')[0] for v in d['held_ids']])
            if actors0 is not None and not np.array_equal(actors,actors0):raise ValueError('misaligned held')
            actors0=actors
            parent=core.metrics(core.scores(x,t,heads[f'{seed}/parent'].astype('float64')),y)
            for arm,choice in seal['parents'][str(seed)]['methods'].items():
                z=core.scores(x,t,heads[f'{seed}/{arm}'].astype('float64'));m=core.metrics(z,y)
                devpass=arm!='parent' and choice['candidates'][choice['index']]['quality_pass']
                rows[f'{seed}/{arm}']={'metrics':m,'parent':parent,'dev_pass':devpass,'held_pass':core.quality_pass(m,parent),'joint_pass':bool(devpass and core.quality_pass(m,parent)),'selection':choice['name']}
                pred[f'{seed}/{arm}']=z;losses[seed,arm]=-core.logsoftmax(z)[np.arange(len(y)),y]
    np.savez_compressed(out/'HELD_SCORES.npz',**pred,ids=d['held_ids'],labels=y)
    arms=tuple(seal['parents']['137']['methods']);summary={}
    for arm in arms:
        summary[arm]={'joint_passes':sum(rows[f'{s}/{arm}']['joint_pass'] for s in SEEDS),'mean':{g:{v:float(np.mean([rows[f'{s}/{arm}']['metrics'][g][v] for s in SEEDS])) for v in ('nll','top1')} for g in ('new','old','all')}}
    unique=np.unique(actors);draws=np.random.default_rng(229711).integers(len(unique),size=(4000,len(unique)));contrasts={}
    for arm in arms:
        if arm=='full_radius':continue
        delta=np.mean([losses[s,'full_radius']-losses[s,arm] for s in SEEDS],axis=0);contrasts[arm]={}
        for group,mask in {'new':y<36,'old':y>=36,'all':np.ones(len(y),dtype=bool)}.items():
            n=np.array([np.sum(mask&(actors==a)) for a in unique]);total=np.array([np.sum(delta[mask&(actors==a)]) for a in unique]);boot=total[draws].sum(1)/n[draws].sum(1)
            contrasts[arm][group]={'mean':float(delta[mask].mean()),'percentile95':np.quantile(boot,[.025,.975]).tolist()}
    result={'summary':summary,'rows':rows,'full_radius_minus_nll':contrasts,'selection_sha256':sha(out/'SELECTION.json'),'scores_sha256':sha(out/'HELD_SCORES.npz'),'new_blind_external_test':False,'equal_quality_speedup_claim':False,'confirmation_wall_s':time.perf_counter()-started,'source_scope':'read-only cached features from three exact existing731168-parameter HCSNparents; original72labels; actual head weights stored; no full encoder rerun'}
    save(out/'RESULTS.json',result);print(json.dumps(summary,indent=1),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('mode',choices=('fit','confirm','numerical'));parser.add_argument('--out',type=Path,required=True);a=parser.parse_args()
    p=json.loads((HERE/'ROUND2_PROTOCOL.json').read_text())
    if a.mode=='fit':fit(p,a.out)
    elif a.mode=='confirm':confirm(p,a.out)
    else:print(json.dumps(gradient_check()))
