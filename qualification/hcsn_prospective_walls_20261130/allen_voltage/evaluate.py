"""Score frozen current-driven voltage traces, their literal free-wall crossings, and pairwise evidence."""
import argparse
import collections
import itertools
import json
import os
from pathlib import Path

for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[k]='1'
import numpy as np
from model import ARMS, ROOT, Native, filter_design, read_data, sha


def match(events, targets):
    j = k = matched = 0
    while j < len(events) and k < len(targets):
        delta = events[j] - targets[k]
        if delta < -2:
            j += 1
        elif delta > 2:
            k += 1
        else:
            j += 1; k += 1; matched += 1
    return matched


def event_result(p, y, m):
    return dict(predicted=p, observed=y, matched=m, precision=m/p if p else 0., recall=m/y if y else 0., f1=2*m/(p+y) if p+y else 0.)


def metrics(data, y, pressure=None, u0=None):
    persons=collections.defaultdict(lambda:collections.defaultdict(lambda:[0,0.]))
    events=collections.defaultdict(lambda:[0,0,0]); waveform=(y-data.response)**2
    for (i,(a,b)) in enumerate(zip(data.edges[:-1],data.edges[1:])):
        donor,_,_,kind = data.sweeps[i]; mask=data.mask[a:b]; after=np.arange(b-a)>=10
        masks={'subthreshold':mask,'all':after,'stim_active':mask & (abs(data.current[a:b])>.2),kind:mask}
        for key,include in masks.items():
            v=persons[donor][key];v[0]+=int(include.sum());v[1]+=float(waveform[a:b][include].sum())
        if pressure is not None:
            u=pressure[a:b];pred=np.flatnonzero((np.r_[u0,u[:-1]]<0)&(u>=0)&after)
            n=data.spikes[a:b];ix=np.flatnonzero((n>0)&after);true=np.repeat(ix,n[ix]);m=match(pred,true)
            acc=events[donor];acc[0]+=len(pred);acc[1]+=len(true);acc[2]+=m
    indiv={d:{k:dict(bins=n,rmse=np.sqrt(s/n) if n else None) for k,(n,s) in scopes.items()} for d,scopes in persons.items()}
    out={k:float(np.mean([v[k]['rmse'] for v in indiv.values() if k in v and v[k]['rmse'] is not None])) for k in ('subthreshold','all','stim_active','Noise 1','Noise 2','Long Square') if any(k in v for v in indiv.values())}
    total={k:int(sum(v.get(k,{}).get('bins',0) for v in indiv.values())) for k in out}
    return dict(mean_donor_rmse_mV=out,bins=total,individual=indiv,events=event_result(*(sum(v[i] for v in events.values()) for i in range(3))) if events else None,
                events_by_donor={d:event_result(*v) for d,v in events.items()})


def paired(data,other):
    d=np.array([row['subthreshold']['rmse']-other[k]['subthreshold']['rmse'] for k,row in data.items()]);n=len(d)
    signs=(np.arange(1<<n)[:,None]>>np.arange(n))%2*2.-1
    left=(d.sum()-d)/(n-1);ratio=float(np.mean(abs(signs@d/n)>=abs(d.mean())-1e-12));
    return dict(donors=n,difference_mean_mV=float(d.mean()),physical_lower=int((d<0).sum()),exact_sign_flip_p=ratio,
               leave_one_out_mean_range_mV=[float(left.min()),float(left.max())])


def run(which):
    spec=json.loads((ROOT/'seal.json').read_text())
    for f,h in spec['bound_files'].items():
        if sha(ROOT/f)!=h:raise ValueError('frozen source changed: '+f)
    data=read_data(which);k=Native();rows={};refinement={}; selected={}
    for arm in ARMS:
        p=np.array(spec['physical'][arm]['params']); selected[arm]=p.tolist();base_y=None
        by_step={}
        for sub in (2,4,8):
            v,_,y,u=k.compute(data,arm,p,substeps=sub)
            m=metrics(data,y,u,p[4]);key=f'{arm}:{sub}'
            by_step[str(sub)]={'aggregates':m['mean_donor_rmse_mV'],'events':m['events'], 'weighted_mse':v}
            if base_y is None:
                base_y=y.copy();rows[arm]=m
            else:
                by_step[str(sub)]['max_voltage_change_mV_from_primary']=float(np.max(abs(y-base_y)))
                by_step[str(sub)]['rms_voltage_change_mV_from_primary']=float(np.sqrt(data.weights@((y-base_y)**2)))
        refinement[arm]=by_step
    for arm in ('rc','history'):
        r=spec['controls'][arm];rows[arm]=metrics(data,filter_design(data,r['tau'])@np.array(r['coeff']))
    rows['constant_rest']=metrics(data,np.zeros_like(data.response))
    results=dict(split=which,seal_sha256=sha(ROOT/'seal.json'),source_sha256=sha(ROOT/f"{'external' if which=='external' else 'development'}-sources.json"),
        baseline_range_mV=[min(data.baseline),max(data.baseline)],sweeps=len(data.sweeps),bins=len(data.response),models=rows,refined=refinement,
        paired={a:paired(rows['full']['individual'],rows[a]['individual']) for a in ('history','generic','off_put','rc')})
    (ROOT/f'{which}-evaluation.json').write_text(json.dumps(results,indent=2,allow_nan=False)+'\n')
    print(which,{a:r['mean_donor_rmse_mV']['subthreshold'] for a,r in rows.items()},results['paired'],flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('role',choices=('dev','external'));run(parser.parse_args().role)
