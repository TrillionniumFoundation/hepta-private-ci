"""Episodic association changes on frozen speech and image scores."""
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

import numpy as np

HERE=Path(__file__).resolve().parent
UP=HERE.parents[1]/'hcsn_reachable_rate_20261130'
sys.path.insert(0,str(UP/'state'))
from pricing import Contract,Prices

ARMS=['american_put','off','american_put_rbf71','off_rbf71','attention71']
MODS=['speech','vision']
LAMBDA=.1
EYE=np.eye(10)

def unit(x):
    x=x.astype(np.float64)
    x=x-x.mean(1)[:,None]
    return x/np.linalg.norm(x,axis=1)[:,None]

def prepare(src):
    hashes=json.loads((UP/'dual/reference/results.json').read_text())['prediction_sha256']
    features={};labels={};used={}
    for modal in MODS:
        for arm in ARMS+['labels']:
            k=f'{modal}_{arm}'
            f=src/(k+'.npy')
            digest=sha256(f.read_bytes()).hexdigest()
            if digest!=hashes[f.name]:
                raise ValueError('parent score integrity mismatch '+k)
            used[f.name]=digest
            dest=labels if arm=='labels' else features
            dest[k]=np.load(f,allow_pickle=False)
    np.savez_compressed(HERE/'parent_outputs.npz',**features)
    np.savez_compressed(HERE/'scoring_labels.npz',**labels)
    (HERE/'parents.json').write_text(json.dumps(used,indent=2)+'\n')

def fit(k,y):
    gram=k.T@k+LAMBDA*EYE
    return np.linalg.solve(gram,k.T@y),gram

def vote(k,y,q):
    counts=np.zeros((10,10))
    np.add.at(counts,k.argmax(1),y)
    return counts[q.argmax(1)]

def measures(old_pred,new_score,truth,changed):
    pred=new_score.argmax(1)
    mask=(~changed)&(old_pred==truth)
    return [np.mean(pred==truth),np.mean(pred[changed]==truth[changed]),
            np.mean(pred[~changed]==truth[~changed]),np.sum(mask&(pred!=truth)),np.sum(mask)]

def reroll(k,q,labs,actual,perm,change,rot,number):
    y=EYE[perm[labs]]
    revised=perm.copy()
    revised[change]=perm[rot]
    move=np.isin(labs,change)
    newy=EYE[revised[labs]]
    newtruth=revised[actual]
    changed=np.isin(actual,change)
    w,g=fit(k,y)
    oldridge=q@w
    written=w+np.linalg.solve(g,k[move].T@(newy[move]-y[move]))
    full,_=fit(k,newy)
    after=q@written
    # Global permutations require only the old-to-new dictionary exposed by the addresses.
    old_to_new=np.arange(10)
    old_to_new[y[move].argmax(1)]=newy[move].argmax(1)
    remapped=np.empty_like(oldridge)
    remapped[:,old_to_new]=oldridge
    if np.max(np.abs(after-remapped))>5e-13:
        raise ArithmeticError('global token relabeling and physical readout differ')
    if not np.allclose(full,written,rtol=1e-12,atol=1e-12):
        raise ArithmeticError('addressed write and batch refit disagree')
    appended,_=fit(np.concatenate((k,k[move])),np.concatenate((y,newy[move])))
    logits=q@k.T/.1
    scaled=np.exp(logits-logits.max(1)[:,None])
    weights=scaled/scaled.sum(1)[:,None]
    scale=np.sqrt(number)/(2*np.sqrt(LAMBDA))
    z=after/scale
    if abs(z).max()>1+1e-14:
        raise ArithmeticError('wire outside fixed analytic bound')
    # He–Xiong contracts scale in all currency terms. Relative log wall equals .45*z.
    wall=.45*z
    oldwall=.45*oldridge/scale
    rows={}
    for name,old,current in [('ridge',oldridge,after),('token_map',oldridge,remapped),('append',oldridge,q@appended),
                  ('attention',weights@y,weights@newy),('vote',vote(k,y,q),vote(k,newy,q))]:
        rows[name]=[float(np.mean(old.argmax(1)==perm[actual])),*measures(old.argmax(1),current,newtruth,changed)]
    for bits in (4,8,16):
        top=2**(bits-1)-1
        code=np.rint(wall/.45*top)
        prior=np.rint(oldwall/.45*top)
        rows[f'wire{bits}']=[float(np.mean(prior.argmax(1)==perm[actual])),*measures(prior.argmax(1),code,newtruth,changed)]
    return rows,float(np.max(np.abs(q@full-after))),float(np.linalg.cond(g))

def main():
    if len(sys.argv)>1:
        prepare(Path(sys.argv[1]))
    with np.load(HERE/'parent_outputs.npz') as f:
        features={k:unit(f[k]) for k in f}
    with np.load(HERE/'scoring_labels.npz') as f:
        labels={modal:f[modal+'_labels'] for modal in MODS}
    by_class={modal:[np.flatnonzero(labels[modal]==i) for i in range(10)] for modal in MODS}
    all_scores={};worst_diff=0.
    rng=np.random.default_rng(863021)
    for episode in range(240):
        perm=rng.permutation(10)
        change=rng.choice(10,3,replace=False)
        rot=np.roll(change,1)
        support={m:np.array([rng.choice(ix,4,replace=False) for ix in by_class[m]]) for m in MODS}
        probes={m:np.concatenate([rng.choice(ix,12,replace=False) for ix in by_class[m]]) for m in MODS}
        for support_mod,query_mod in [MODS,MODS[::-1]]:
            query=probes[query_mod]
            for number in (1,4):
                ix=support[support_mod][:,:number].ravel()
                for arm in ARMS:
                    k=features[support_mod+'_'+arm][ix]
                    q=features[query_mod+'_'+arm][query]
                    # Assignment labels are used by the benchmark constructor to construct y.
                    result,err,cond=reroll(k,q,labels[support_mod][ix],labels[query_mod][query],perm,change,rot,number)
                    worst_diff=max(worst_diff,err)
                    key=f'{arm}/{support_mod}-to-{query_mod}/{number}'
                    entries=all_scores.setdefault(key,{'condition':[]})
                    entries['condition'].append(cond)
                    for m,score in result.items():
                        entries.setdefault(m,[]).append(score)
    np.savez_compressed(HERE/'episode_outcomes.npz',**{k+'/'+m:np.asarray(rows) for k,scores in all_scores.items() for m,rows in scores.items()})
    summaries={}
    for k,scores in all_scores.items():
        summaries[k]={'max_condition':max(scores['condition'])}
        for m,rows in scores.items():
            if m=='condition':
                continue
            a=np.array(rows)
            summaries[k][m]=dict(before=float(a[:,0].mean()),after=float(a[:,1].mean()),
                moved=float(a[:,2].mean()),fixed=float(a[:,3].mean()),old_correct_lost=float(a[:,4].sum()/a[:,5].sum()),
                losses=int(a[:,4].sum()),old_correct=int(a[:,5].sum()))
        d=np.array(scores['ridge'])[:,1]-np.array(scores['attention'])[:,1]
        boot=np.random.default_rng(6812).choice(d,size=(5000,len(d)),replace=True).mean(1)
        summaries[k]['ridge_minus_attention_95']=np.quantile(boot,[.025,.975]).tolist()
    law=Contract();base=Prices(law).boundary
    errors=[]
    for shift in np.linspace(-.45,.45,25):
        f=np.exp(shift)
        p=Prices(replace(law,coupon=law.coupon*f,principal=law.principal*f))
        errors.append(abs(np.log(p.boundary/base)-shift))
    record=dict(episodes=240,analytic_update_max_difference=worst_diff,max_repriced_log_wall_error=max(errors),scores=summaries)
    (HERE/'results.json').write_text(json.dumps(record,indent=2)+'\n')
    for k,r in summaries.items():
        if '/speech-to-vision/' in k:
            print(k,*[round(r[m]['after'],5) for m in ('ridge','append','attention','vote','wire4')])
if __name__=='__main__':
    main()
