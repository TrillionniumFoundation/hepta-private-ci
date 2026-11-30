"""Recompute quality and compare all final state tensors to their original initialization."""
from pathlib import Path
import argparse
import hashlib
import json
import sys

import numpy as np
from scipy.special import logsumexp
import torch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import train

def main():
    ap=argparse.ArgumentParser()
    for key in ('stage','train','test','out'):ap.add_argument('--'+key,type=Path,required=True)
    args=ap.parse_args();sys.path.insert(0,str(args.stage))
    torch.set_num_threads(1)
    xy=train.get_data(args.train,args.test)
    clocks=json.loads((args.out/'clocks.json').read_text())
    rows=[]
    all_errors=[]
    for seed in [41,83,127]:
        for arm in ['banded','cache']:
            r=json.loads((args.out/f'{seed}-{arm}.json').read_text())
            for ref in r['sets'].values():
                z=np.array(ref['logits']);y=np.array(ref['labels'])
                nll=float(np.mean(logsumexp(z,axis=1)-z[np.arange(len(y)),y]))
                assert int(np.sum(z.argmax(1)==y))==ref['correct']
                all_errors.append(abs(nll-ref['nll']))
            weights=args.out/f'{seed}-{arm}.pt'
            assert hashlib.sha256(weights.read_bytes()).hexdigest()==r['weights_sha256']
            cache=train.TransportCache(np.linspace(.015,1.30,12),.1,args.stage/'batched_action.c') if arm=='cache' else None
            model=train.make_model(seed,cache)
            model.load_state_dict(torch.load(weights,weights_only=True))
            repeated=train.evaluate(model,xy[2])
            err=float(abs(np.array(repeated['logits'])-r['sets']['held']['logits']).max())
            assert err<1e-12
            assert all(v>0 for v in r['max_change_by_tensor'].values())
            held=r['sets']['held']
            rows.append(dict(seed=seed,method=arm,correct=held['correct'],nll=held['nll'],
                       dev_correct=r['sets']['dev']['correct'],dev_nll=r['sets']['dev']['nll'],
                       process_seconds=next(x['process_seconds'] for x in clocks if x['seed']==seed and x['arm']==arm),
                       fit_seconds=r['fit_seconds'],changed_trainable_tensors=len(r['max_change_by_tensor']),
                       maximum_replay_logit_error=err))
    assert max(all_errors)<1e-12
    print(json.dumps(dict(rows=rows,independent_nll_max_error=max(all_errors)),indent=2))
if __name__=='__main__':main()
