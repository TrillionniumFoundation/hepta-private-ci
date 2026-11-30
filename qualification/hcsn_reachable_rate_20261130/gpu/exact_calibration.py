"""Calibrate actual GPU-selected checkpoint weights on a reserved training-only set."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np


ROOT=Path(__file__).resolve().parent


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main(audit,partial=False):
    sys.path.insert(0,str(audit.resolve()))
    from native_compare import EncoderAndHead,split,study,evaluate,torch
    from native_calibrate import fit_scale
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    x,y,_,_,_=study.read_inputs(audit/'native_data')
    rows=[]
    for seed in (71,137,263):
        ids,dev=split(seed,x,y)
        avail=np.setdiff1d(np.arange(len(x)),np.r_[ids.reshape(-1),dev])
        rng=np.random.default_rng(seed+91000)
        cal=np.concatenate([rng.choice(avail[y[avail].numpy()==digit],40,replace=False) for digit in range(10)])
        assert len(np.unique(cal))==400 and np.intersect1d(cal,np.r_[ids.reshape(-1),dev]).size==0
        for mode,fam in [('gate','direct'),('gate','bp'),('gate','hybrid'),('budget','bp'),('budget','hybrid')]:
            root=ROOT/'results'/f'hip-{seed}-{mode}-{fam}'
            report=json.loads((root/'result.json').read_text());best=report['selected']
            cp=root/best['file']
            if partial and (not cp.is_file() or not (root/'held.npz').is_file() or sha(root/'held.npz')!=report['held_sha256']):
                continue
            assert sha(cp)==best['sha256'] and sha(root/'held.npz')==report['held_sha256']
            start=time.perf_counter()
            model=EncoderAndHead()
            model.load_state_dict(torch.load(cp,map_location='cpu',weights_only=True))
            logits,_=evaluate(model,x[cal],y[cal])
            scale=fit_scale(logits.numpy(),y[cal].numpy())
            elapsed=time.perf_counter()-start
            with np.load(root/'held.npz',allow_pickle=False) as f:z=f['logits'];labels=f['label']
            predictions=z.argmax(1)
            zs=scale*z;zs-=zs.max(1,keepdims=True)
            nll=float(np.mean(np.log(np.exp(zs).sum(1))-zs[np.arange(len(labels)),labels]))
            assert np.array_equal(predictions,zs.argmax(1))
            rows.append(dict(seed=seed,mode=mode,family=fam,selected_step=best['step'],checkpoint=sha(cp),scale=scale,
                             unscaled_nll=report['held']['nll'],scaled_nll=nll,accuracy=report['held']['accuracy'],
                             cpu_reload_fit_seconds=elapsed,calibration_labels=400,
                             calibration_ids_sha256=hashlib.sha256(cal.astype('<i8').tobytes()).hexdigest()))
    (ROOT/('calibrated_partial.json' if partial else 'calibrated.json')).write_text(json.dumps(rows,indent=2)+'\n')
    for mode,fam in [('gate','direct'),('gate','bp'),('gate','hybrid'),('budget','bp'),('budget','hybrid')]:
        rr=[r for r in rows if (r['mode'],r['family'])==(mode,fam)]
        print(mode,fam,[round(r['scaled_nll'],6) for r in rr])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('audit',type=Path)
    p.add_argument('--partial',action='store_true')
    args=p.parse_args();main(args.audit,args.partial)
