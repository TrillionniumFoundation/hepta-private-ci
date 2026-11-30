"""Time frozen encoders on identical real development sweeps and reproduce the archived heads."""
import argparse
import importlib.util
import json
from pathlib import Path
import shutil
import statistics
import sys
import tempfile
import time
import numpy as np
from scipy.special import expit
import study

def load_module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod

def main():
    p=argparse.ArgumentParser();p.add_argument('--base',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();e=a.base/'ephys';follow=a.base/'ephys-followup'
    sys.path.insert(0,str(e));score=load_module('original_score',e/'score.py')
    co=study.read(e/'data/cohort.json');assert study.sha(e/'data/cohort.json')==study.COHORT
    upstream=study.read(follow/'results/native-fit.json')
    assert upstream['contract']==study.sha(follow/'contract.npz') and upstream['kernel_source']==study.sha(follow/'native.cpp')
    t=time.perf_counter()
    inputs=[]
    with np.load(e/'results/weights.npz') as z:mu=z['mean'];sd=z['scale']
    for r in co['selected']:
        if r['split']!='dev':continue
        f=e/'data'/f"{r['donor']}-{r['specimen']}.npz";assert study.sha(f)==r['compressed_sha256']
        with np.load(f) as z:
            for i,meta in enumerate(r['sweeps']):
                x,y=score.features(z[f'current{i}'].astype(float),z[f'counts{i}'])
                inputs.append(np.ascontiguousarray(np.clip((x-mu)/sd,-8,8)))
    prep=time.perf_counter()-t;xb=np.vstack(inputs)
    ws=dict(np.load(follow/'results/native-heads.npz'));pred=dict(np.load(follow/'results/native-dev.npz'))
    with tempfile.TemporaryDirectory() as path:
        tmp=Path(path)
        for name in ('kernel.py','native.cpp','contract.npz'):shutil.copyfile(follow/name,tmp/name)
        t=time.perf_counter();kernel=load_module('held_cost_kernel',tmp/'kernel.py').Kernel();setup=time.perf_counter()-t
        rows={a:[] for a in study.ARMS};mismatch={};rng=np.random.default_rng(314173)
        for repeat in range(6):
            for arm in rng.permutation(study.ARMS):
                t=time.perf_counter();h=np.vstack([kernel(x,arm) for x in inputs]);sec=time.perf_counter()-t
                if repeat:rows[arm].append(sec)
                if repeat==0:
                    h=np.clip((h-ws[arm+'/mean'])/ws[arm+'/sd'],-8,8)
                    for mode in study.MODES:
                        tag=arm+'_'+mode
                        X=np.column_stack([np.ones(len(h)),h,xb] if mode=='augment' else [np.ones(len(h)),h])
                        actual=np.clip(expit(X@ws[tag]),1e-9,1-1e-9)
                        mismatch[tag]=float(abs(actual-pred[tag]).max())
        assert max(mismatch.values())<1e-11
    study.dump(a.out,dict(sweeps=len(inputs),bins=len(xb),shared_load_causal_scaling_seconds=prep,
        independent_temp_compile_and_load_seconds=setup,per_encoder_seconds=rows,
        per_encoder_median_seconds={k:statistics.median(v) for k,v in rows.items()},
        max_abs_archived_dev_probability_error=mismatch,torch_or_optimizer_steps=0))
if __name__=='__main__':main()
