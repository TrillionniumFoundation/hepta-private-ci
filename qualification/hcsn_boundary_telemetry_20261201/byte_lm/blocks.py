"""Paired fixed-seed block analysis of already sealed evaluations."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
import torch
from experiment import ARMS,SEEDS,split,eval_nll,sha
from language import load_fused,ByteModel


def compute(args):
    load_fused(args.lib);torch.set_num_threads(1);torch.set_num_interop_threads(1)
    _,_,test=split(args.input.read_bytes())
    summary=json.loads((args.study/'test.json').read_text());assert len(summary['models'])==15
    budgets=('equal_tokens','equal_wall');sums={};starts=np.arange(0,len(test)-1,1024)
    n=np.diff(np.r_[starts,len(test)-1])
    for m in summary['models']:
        name=m['arm'];seed=m['seed']
        record=json.loads((args.study/'runs'/f'{seed}-{name}.json').read_bytes())
        model=ByteModel(name).eval()
        for bud in budgets:
            step=str(m['selected'][bud]);info=record['state_files'][step];p=args.study/'states'/info['filename']
            assert sha(p)==info['sha256']
            with np.load(p,allow_pickle=False) as z: model.load_state_dict({k:torch.from_numpy(z[k]) for k in z.files})
            losses,_=eval_nll(model,test)
            assert hashlib.sha256(losses.astype('<f4').tobytes()).hexdigest()==m['checkpoints'][step]['losses_sha256_f32']
            sums[name,seed,bud]=np.add.reduceat(losses.astype('float64')/np.log(2),starts)
    rng=np.random.default_rng(120163)
    resampling=rng.integers(len(n),size=(30000,len(n)))
    denom=n[resampling].sum(axis=1);results={}
    for bud in budgets:
        for name in ARMS[1:]:
            differences=np.stack([sums['native-phase',seed,bud]-sums[name,seed,bud] for seed in SEEDS])
            delta=differences.mean(0)
            boot=delta[resampling].sum(axis=1)/denom
            results[bud+'/'+name]=dict(seed_bpc_gaps=(differences.sum(1)/n.sum()).tolist(),
                estimated_bpc_gap=float(delta.sum()/n.sum()),family95_block_sensitivity=np.quantile(boot,[.003125,.996875]).tolist(),
                count_native_lower_blocks=int(np.sum(delta<0)))
    return dict(protocol_sha256=sha(Path(__file__).with_name('BLOCKS.md')),targets=int(n.sum()),
                block_sizes=n.tolist(),conditional_seed_panel=SEEDS,contrasts=results,
                block_bitloss_sums={'/'.join(map(str,k)):v.tolist() for k,v in sums.items()})


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('input','study','lib','output'):p.add_argument(k,type=Path)
    args=p.parse_args();args.output.write_text(json.dumps(compute(args),indent=2)+'\n')
