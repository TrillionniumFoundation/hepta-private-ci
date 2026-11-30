"""Apply the pinned old fits to a separate cohort. No optimizer and no refitting."""
import hashlib
import itertools
import json
from pathlib import Path
import sys
import time

import numpy as np
from scipy.special import expit
ROOT=Path(__file__).resolve().parent;WORK=ROOT/'working';REF=WORK/'reference';sys.path.insert(0,str(REF))
from clock import METHODS,ARMS,log_hazard,summarize,paired
from score import features
from kernel import Kernel

def hashfile(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    binding=json.loads((ROOT/'binding.json').read_text());source=json.loads((ROOT/'sources.json').read_text())['records']
    sel=[v for v in source if v['status']=='ok']
    if len(sel)<2:raise ValueError('need independent complete donors')
    assert [(r['donor'],r['specimen']) for r in source]==[tuple(k) for k in binding['frozen_candidates']]
    for q,f in [('features','score.py'),('normalization_and_glm','weights.npz'),('native_heads','native-heads.npz'),('native_cpp','native.cpp'),('contract','contract.npz'),('calibrators','calibration.json'),('window_scoring','clock.py')]:
        assert hashfile(REF/f)==binding['frozen_sha256'][q]
    weights=dict(np.load(REF/'weights.npz'));head=dict(np.load(REF/'native-heads.npz'));cal=json.loads((REF/'calibration.json').read_text())['methods']
    k=Kernel();all_rows={};counts=[];t0=time.perf_counter()
    for donor_idx,r in enumerate(sel):
        f=WORK/'data'/f"{r['donor']}-{r['specimen']}.npz";assert hashfile(f)==r['compressed_sha256']
        blocks=[];bits=[];pred={tag:[] for tag in (*METHODS,'glm')};pos=0;spikes=0
        with np.load(f,allow_pickle=False) as z:
            for i,sw in enumerate(r['sweeps']):
                cur=z[f'current{i}'].astype(float);n=z[f'counts{i}'];x,y=features(cur,n);bits.append(y);spikes+=int(n.sum())
                x=np.ascontiguousarray(np.clip((x-weights['mean'])/weights['scale'],-8,8))
                blocks.append((donor_idx,i,pos,pos+len(y),sw['stimulus']));pos+=len(y)
                pred['glm'].append(np.clip(expit(np.column_stack((np.ones(len(x)),x))@weights['logistic']),1e-9,1-1e-9))
                for arm in ARMS:
                    h=k(x,arm);h=np.clip((h-head[arm+'/mean'])/head[arm+'/sd'],-8,8)
                    for mode in ('alone','augment'):
                        tag=arm+'_'+mode
                        X=np.column_stack([np.ones(len(h)),h,x] if mode=='augment' else [np.ones(len(h)),h])
                        pred[tag].append(np.clip(expit(X@head[tag]),1e-9,1-1e-9))
        bits=np.concatenate(bits);per={}
        for tag,parts in pred.items():
            p=np.concatenate(parts);h=log_hazard(p);states=[('raw',0.,1.)]
            if tag in cal:states.append(('calibrated',cal[tag]['alpha'],cal[tag]['beta']))
            for state,alpha,beta in states:
                hazard=np.exp(alpha+beta*h)
                row=summarize(hazard,bits,blocks,40)[donor_idx]
                per[tag+'/'+state]={k:row[k] for k in ('n','hits','nll','censor_rate','cdf_mse','max_abs_cdf','discarded_bins')}
        all_rows[donor_idx]=per;counts.append(dict(sweeps=len(blocks),bins=pos,events=spikes,occupied=int(bits.sum())))
    methods={}
    for key in next(iter(all_rows.values())):
        a=[v[key] for v in all_rows.values()];methods[key]={k:float(np.mean([v[k] for v in a])) for k in ('nll','cdf_mse','max_abs_cdf','censor_rate')}
    contrasts={}
    for mode,state in itertools.product(['alone','augment'],['raw','calibrated']):
        left={d:r['american_put_'+mode+'/'+state] for d,r in all_rows.items()}
        for control in ['no_put_force','tanh']:
            right={d:r[control+'_'+mode+'/'+state] for d,r in all_rows.items()};key=mode+'/'+state+'/minus_'+control
            contrasts[key]={m:paired(left,right,m) for m in ('nll','cdf_mse')}
    extras=dict(windows=sum(v['glm/raw']['n'] for v in all_rows.values()),occupied_windows=sum(v['glm/raw']['hits'] for v in all_rows.values()))
    result=dict(available_donors=len(sel),attempted=len(source),counts=counts,**extras,aggregate=methods,contrasts=contrasts,per_donor=all_rows,
                elapsed_prediction_and_scoring_seconds=time.perf_counter()-t0,source_sha256=hashfile(ROOT/'sources.json'),fitting_updates=0)
    (ROOT/'results.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
if __name__=='__main__': main()
