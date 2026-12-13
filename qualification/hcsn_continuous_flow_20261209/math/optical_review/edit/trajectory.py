"""Count unique histories before the class-specific batch is available."""
from pathlib import Path
import os
if __name__=='__main__':
    os.sched_setaffinity(0,{2})
os.environ['OPENBLAS_NUM_THREADS']='1'
import json
import hashlib
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
read=lambda name:json.loads((HERE/name).read_text())


def count():
    r=read('CPU.json')
    checked=read('RESULT.json')
    pred=HERE/'HELD.npz'
    assert hashlib.sha256(pred.read_bytes()).hexdigest()==r['held_sha']==checked['held_sha']
    files=dict(np.load(pred,allow_pickle=False))
    raw=files['labels']
    updates=0
    full=0
    for f in r['folds']:
        for j,t in enumerate(f['steps'][:-1]):
            full+=50*f['steps'][j+1]['n_train']
            updates+=10*t['n_train']+50*f['batches'][j+1]
    result=dict(full_design_entries=full,edited_design_entries=updates,
                saved_design_fraction=1-updates/full,
                before_batch_fields=['n','start_ok','at_arrival_minus_one_ok','lost','gained',
                                     'ever_lost','ever_changed','net_during_arrival','net_after_arrival'],
                per_arm={})
    for arm in r['arms']:
        result['per_arm'][arm]={}
        for mode_idx,mode in enumerate(['edit','head']):
            per=np.zeros((5,9),np.int64)
            last=np.zeros(6,np.int64)
            for f in r['folds']:
                lo=f['start']
                y=raw[lo:lo+f['n']]
                prefix=f"{f['seed']}_{lo}"
                trace=np.stack([files[f'{prefix}_{step}_{arm}'][mode_idx] for step in range(6)])
                ok=trace==y
                for j in range(5):
                    mask=y//2==j
                    base=ok[0,mask]
                    pre=ok[j,mask]
                    n_ok=ok[j+1,mask].sum()
                    n_end=ok[5,mask].sum()
                    per[j]+=np.array([mask.sum(),base.sum(),pre.sum(),(base&~pre).sum(),(~base&pre).sum(),
                         (ok[:j,mask]&~ok[1:j+1,mask]).any(0).sum(),
                         (trace[:j,mask]!=trace[1:j+1,mask]).any(0).sum(),n_ok-pre.sum(),n_end-n_ok])
                last+=f['steps'][-1]['models'][arm][mode]['vs_initial']
            agg=per.sum(0)
            assert agg[2]-agg[1]+agg[7]+agg[8]==last[2]-last[1]
            assert agg[2]-agg[1]==agg[4]-agg[3]
            trans=checked['arms'][arm][mode]['transitions']
            for delta,k in [(agg[2]-agg[1],'future'),(agg[7],'arriving'),(agg[8],'previous')]:
                assert delta==trans[k]['gained']-trans[k]['lost']
            timing=checked['provider']['arms'][arm]
            result['per_arm'][arm][mode]=dict(before_batch=per.tolist(),sum_all_pairs=agg.tolist(),
              final_vs_initial=last.tolist(),mean_start_plus_five_ms=timing['initial_ms']['mean']+
              5*timing[mode+'_ms']['mean'])
    return result


if __name__=='__main__':
    res=count()
    with Path(sys.argv[1]).open('x') as f:
        json.dump(res,f,indent=2)

