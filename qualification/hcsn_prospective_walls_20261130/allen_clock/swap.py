"""Cross two frozen Allen native encoders with the two frozen head sources."""
import argparse
import hashlib
from pathlib import Path
import shutil
import sys
import tempfile
import time
import numpy as np
from scipy.special import expit
import replay_cost
import study

def main():
    p=argparse.ArgumentParser();p.add_argument('--base',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--channels',action='store_true');a=p.parse_args();e=a.base/'ephys';f=a.base/'ephys-followup'
    seal=study.read(a.out/'seal.json');up=study.read(f/'results/native-fit.json')
    src=['american_put','no_put_force']
    assert study.sha(f/'results/native-heads.npz')==seal['upstream_heads_sha256']
    assert study.sha(f/'results/native-held.npz')==seal['prior_held_predictions_sha256']
    assert study.sha(f/'native.cpp')==up['kernel_source'] and study.sha(f/'contract.npz')==up['contract']
    co=study.read(e/'data/cohort.json');ws=dict(np.load(f/'results/native-heads.npz'))
    with np.load(e/'results/weights.npz') as weights:mu,sd=weights['mean'],weights['scale']
    blocks,y,g=study.layout(a.base,'held')
    sys.path.insert(0,str(e));s=replay_cost.load_module('old_ephys_score',e/'score.py')
    inputs=[]
    for rec in co['selected']:
        if rec['split']!='held':continue
        npz=e/'data'/f"{rec['donor']}-{rec['specimen']}.npz"
        with np.load(npz) as d:
            for i,x in enumerate(rec['sweeps']):
                cov,_=s.features(d[f'current{i}'].astype(float),d[f'counts{i}'])
                inputs.append(np.ascontiguousarray(np.clip((cov-mu)/sd,-8,8)))
    xb=np.vstack(inputs);assert len(xb)==len(y)
    enc={};clock={}
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        for name in ('kernel.py','native.cpp','contract.npz'):shutil.copyfile(f/name,tmp/name)
        kernel=replay_cost.load_module('swap_native_time_kernel',tmp/'kernel.py').Kernel()
        for encoder in src:
            t=time.perf_counter();enc[encoder]=np.vstack([kernel(x,encoder) for x in inputs]);clock[encoder]=time.perf_counter()-t
    out=[];by={};diagonal={};swaps={}
    with np.load(f/'results/native-held.npz') as archived:
        for mode in study.MODES:
            for encoder in src:
                for head in src:
                    tag=head+'_'+mode;norm=(enc[encoder]-ws[head+'/mean'])/ws[head+'/sd']
                    hidden=np.clip(norm,-8,8)
                    design=np.column_stack([np.ones(len(xb)),hidden,xb] if mode=='augment' else [np.ones(len(xb)),hidden])
                    prob=np.clip(expit(design@ws[tag]),1e-9,1-1e-9)
                    if head==encoder:
                        err=float(abs(prob-archived[tag]).max());assert err<1e-11;diagonal[tag]=err
                    cfg=seal['methods'][tag]
                    for state,al,be in [('raw',0.,1.),('calibrated',cfg['alpha'],cfg['beta'])]:
                        h=np.exp(al+be*study.log_hazard(prob))
                        ds=study.summarize(h,y,blocks,40)
                        name=(mode,encoder,head,state);by[name]=ds
                        out.append(dict(mode=mode,encoder=encoder,head=head,clock=state,
                            summary={k:float(np.mean([v[k] for v in ds.values()])) for k in ('nll','cdf_mse')},
                            head_projection_features_clipped=float(np.mean(abs(norm)>8)),
                            raw_prediction_sha256=hashlib.sha256(prob.astype('<f8').tobytes()).hexdigest()))
            for state in ('raw','calibrated'):
                for head in src:
                    aa=by[mode,src[0],head,state];bb=by[mode,src[1],head,state]
                    swaps[mode+'-'+state+'-'+head+'-head']={k:study.paired(aa,bb,k) for k in ('nll','cdf_mse')}
    study.dump(a.out/'swap.json',dict(held_sweeps=len(inputs),n_bins=len(y),encoder_seconds=clock,
        matching_diagonal_probability_errors=diagonal,raw_networks_evaluated=8,optimizer_steps=0,
        arms=out,full_encoder_minus_force_off_with_same_head=swaps))
    if a.channels:
        from channels import explain
        explain(enc,xb,ws,seal,y,blocks,swaps,a.out/'channels.json')
if __name__=='__main__':main()
