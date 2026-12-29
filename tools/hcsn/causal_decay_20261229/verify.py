"""Offline causal audit using direct step responses and archived CI controls."""
import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path

import numpy as np

from timeline import HERE,R,H,COLD,sha,identities,panels,ids,summary,check


def direct(prefix,times,now,rates,weights,match):
    # Superposition of step responses. No recurrent update or rounding code.
    prev=COLD
    changes=[]
    for j,value in enumerate(prefix):
        if value!=prev:
            changes.append((value-prev,now-times[j],len(prefix)-j))
        prev=value
    if not changes:
        return {}
    change,seconds,ticks=np.array(changes,dtype=float).T
    out={}
    for name,age in [('seconds',seconds),('hours',seconds/3600),('ticks',ticks)]:
        check((age>=0).all(),'negative elapsed')
        response=-np.expm1(-np.outer(age,rates))
        for key,features in (('spectrum',response@weights),('uniform',response.mean(axis=1)),
                             ('matched',-np.expm1(-age*match)),('unit',-np.expm1(-age))):
            out[key+'_'+name]=float(COLD+change@features)
    return out


def activation_check(rows,primary):
    source={s['repo']:s['events'] for s in json.loads((H/'history.json').read_bytes())} if primary else {}
    hidden=equal_t=late_targets=0
    for s in rows:
        for i,v in enumerate(s.queries):
            if primary:
                now=next(r['created_at'] for r in source[s.repo] if r['run_id']==v.target)
                # Recompute in string order, without relying on a prefix-index lookup.
                pool=[r for r in source[s.repo] if r['updated_at']<now]
                expected=sorted(pool,key=lambda z:(z['updated_at'],z['run_id']))
                check([r['run_id'] for r in expected]==list(s.run[:v.k]),'creation prefix')
                hidden+=i-len(pool)
                equal_t+=sum(r['updated_at']==now for r in source[s.repo])
                late_targets+=int(i>v.k)
            else:
                check(v.k==i+8 and v.now==s.t[v.k-1]<s.t[v.k] and v.target==s.run[v.k],
                      'immediate forecast at previous completion')
    return dict(earlier_created_not_yet_visible=hidden,
                creation_equal_updates=equal_t,targets_missing_some_earlier_observations=late_targets)


def maxdiff(left,right,tolerance,label):
    d=float(np.max(abs(left-right)))
    check(d<=tolerance,label+' '+str(d))
    return d


def tally(rows,pred,sections,primary_repos):
    # Separate scalar implementation. Group from the original stream objects.
    worst=0.
    for label,section in sections.items():
        for name,scores in pred.items():
            per_repo=defaultdict(list)
            count=failures=bad_alarm=miss=j=0
            squares=[]
            for s in rows:
                flow=[]
                costs=[]
                for v in s.queries:
                    p=float(scores[j])
                    j+=1
                    eligible=(label=='all' or (label=='early' and 0<v.k<8)
                              or (label=='cold' and not v.k) or (label=='mature' and v.k>=8)
                              or (label=='distinct' and s.repo not in primary_repos))
                    if not eligible:
                        continue
                    count+=1
                    failures+=v.truth
                    false=int(p>=1/6 and not v.truth)
                    lost=int(p<1/6 and v.truth)
                    bad_alarm+=false
                    miss+=lost
                    costs.append(false+lost*5)
                    flow.append((v.truth-p)**2)
                if flow:
                    per_repo[s.repo].append((math.fsum(flow)/len(flow),sum(costs)/len(flow)))
                    squares.extend(flow)
            def macro(i):
                return math.fsum(math.fsum(p[i] for p in items)/len(items)
                                 for items in per_repo.values())/len(per_repo)
            target=section['methods'][name]
            check((count,failures,bad_alarm,miss)==(section['count'],section['failures'],
                target['false_alarms'],target['misses']),'scalar count')
            worst=max(worst,abs(target['cost5']-macro(1)),abs(target['brier']-macro(0)),
                      abs(target['event_brier']-math.fsum(squares)/len(squares)))
    check(worst<1e-13,'scalar metrics')
    return worst


def verify(path,source):
    detail=json.loads((path/'results.json').read_bytes())
    check(identities()==detail['inputs'] and sha(HERE/'run.py')==detail['run_sha256'] and
          sha(HERE/'timeline.py')==detail['timeline_sha256'],'input identities')
    archived=R/'results/forecasts.npz'
    check(sha(archived)=='8436f4febae957a4ecdc0236f6b5934d8275eb00e92c71c66a5fd08ba78b9acc',
          'archived controls')
    report={'direct_step_superposition':bool(source),'input_report_sha256':sha(path/'results.json')}
    if source:
        check(sha(source)=='51dbefeffef009b093179292f4b20966025ca8ff23e9ccc821912552d5514e1b',
              'spectral fixture')
        w=json.loads(source.read_bytes())['weights']
        rates=np.array(w['rates'])
        weights=np.array(w['final_positive'])
        match=-math.log(float(weights@np.exp(-rates)))
        check(abs(match-detail['spectral']['matched_rate'])<1e-14,'matched single rate')
    a,b=panels()
    for name,rows in [('creation',a),('legacy',b)]:
        rec=detail[name]
        file=path/(name+'.npz')
        check(sha(file)==rec['artifact'],'artifact')
        idx=ids(rows)
        with np.load(file,allow_pickle=False) as saved:
            for key,z in idx.items():
                check(np.array_equal(z,saved[key]),'ID and prefix alignment '+key)
            pred={k:v for k,v in saved.items() if k not in idx}
        check(len(pred)==31 and summary(rows,idx,pred,None if name=='creation' else {s.repo for s in a})
              ==rec['results'],'reported metrics')
        result=activation_check(rows,name=='creation')
        result['scalar_metric_max_absolute']=tally(rows,pred,rec['results'],{s.repo for s in a})
        result.update(rows=len(idx['truth']),nonzero_streams=sum(sum(s.y)>0 for s in rows),
                      repos_with_any_failure=len({s.repo for s in rows if sum(s.y)>0}),
                      available_prefix_counts=dict(sorted(Counter(map(int,idx['k'])).items())))
        direct_delta=Counter()
        same_as_persist=Counter()
        j=0
        for s in rows:
            for v in s.queries:
                prefix=s.y[:v.k]
                if not prefix:
                    check(all(p[j]==COLD for p in pred.values()),'cold')
                else:
                    check(pred['persist'][j]==prefix[-1] and pred['mean'][j]==sum(prefix)/len(prefix),
                          'same-prefix control')
                    if source:
                        d=direct(prefix,s.t,v.now,rates,weights,match)
                        for k,z in d.items():
                            direct_delta[k]=max(direct_delta[k],abs(z-pred[k][j]))
                    for k in ('matched_seconds','spectrum_seconds','matched_hours','spectrum_hours'):
                        same_as_persist[k]+=int(abs(pred[k][j]-prefix[-1])<1e-10)
                j+=1
        check(not source or (len(direct_delta)==12 and max(direct_delta.values())<2e-12),
              'step response vs native')
        result['kernel_max_absolute']=dict(direct_delta)
        result['noncold_within_1e_10_of_persist']=dict(same_as_persist)
        result['formula_max_absolute']={k:maxdiff(p,.25*pred['dense']+.75*pred[k[6:]],2e-6,k)
            for k,p in pred.items() if k.startswith('blend_')}
        if name=='legacy':
            mapping={'dense':'dense','dense_ci':'dense_prior','modes4':'burst','one_burst':'single',
                     'jeffreys':'jeffreys_transition','persist':'persist','prior':'prior','laplace':'laplace',
                     'ewma':'ewma','ewma_prior':'shrunk_ewma'}
            with np.load(archived,allow_pickle=False) as old:
                check(np.array_equal(old['run_id'],idx['target']) and
                      np.array_equal(old['failure'],idx['truth']),'legacy alignment')
                result['old_predictions_max_absolute']={
                    k:maxdiff(pred[k],old[v],2e-6,k) for k,v in mapping.items()}
        report[name]=result
    return report


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('directory',type=Path)
    ap.add_argument('--source',type=Path)
    args=ap.parse_args()
    print(json.dumps(verify(args.directory,args.source),sort_keys=True,indent=2,allow_nan=False))
