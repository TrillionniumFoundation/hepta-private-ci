"""Developer diagnostic only. The selected files were already used for comparison-mask development."""
from pathlib import Path
import argparse
import json
import math
import numpy as np
from hia import State,ARMS,load,HERE,need
from crosslex import TARGETS,LAGS,sources


def one(block,model,initial=False):
    state=State(block[:64],model)
    state.observe(block[64])
    loss=np.empty((320,len(ARMS)))
    e=gap=err=0.
    for t in range(320):
        query=state.query(initial=initial)
        all_scores=query.distribution()
        e=max(e,float(abs(all_scores.sum(axis=1)-1).max()))
        need(np.isfinite(all_scores).all() and all_scores.min()>0,'distribution')
        y=block[65+t]
        current=query.probability(y)
        gap=max(gap,float(abs(current-all_scores[:,y]).max()))
        loss[t]=-np.log(current)
        err=max(err,float(abs(loss[t]+np.log(all_scores[:,y])).max()))
        state.observe(y)
    return np.stack([loss[a:b].mean(axis=0) for a,b in TARGETS]),(e,gap,err)


def evaluate(folder,model,receipt,initial=False):
    raw=sources(folder)
    batches=[]
    reports=[]
    check=[]
    for r,blocks in raw:
        out=[]
        for b in blocks:
            means,checks=one(b,model,initial=initial)
            out.append(means)
            check.append(checks)
        m=np.stack(out)
        batches.append(m)
        reports.append(dict(file=r['file'],windows=len(blocks),
                   tail=dict(zip(ARMS,m[:,3].mean(axis=0).tolist(),strict=True)),
                   whole=dict(zip(ARMS,m[:,4].mean(axis=0).tolist(),strict=True))))
    compared=json.loads((HERE.parent/'causal_crosslex_20261229/RESULT.json').read_bytes())
    gaps=np.max(check,axis=0)
    need(gaps[0]<1e-12 and gaps[1]<1e-11 and gaps[2]<1e-9,'lazy equivalence')
    means=np.stack([a.mean(0) for a in batches])
    micro=np.concatenate(batches).mean(0)
    metrics={}
    for t,k in enumerate(LAGS):
        metrics[k]={}
        for j,arm in enumerate(ARMS):
            delta=means[:,t,0]-means[:,t,j]
            deleted=[float(np.delete(delta,i).mean()) for i in range(len(raw))]
            metrics[k][arm]=dict(nats=float(means[:,t,j].mean()),window_nats=float(micro[t,j]),
                     bpb=float(means[:,t,j].mean()/math.log(2)),mix_minus_arm=float(delta.mean()),
                     mix_wins=int((delta<0).sum()),delete_one_min=min(deleted),delete_one_max=max(deleted))
        for key in ('ppm_c','ppm_d'):
            need(abs(compared['metrics'][k][key]['file_nats']-metrics[k][key]['nats'])<1e-11,
                 'cross-experiment PPM baseline')
    if not initial:
        record=json.loads((HERE/'DEVELOPMENT.json').read_bytes())
        need(abs(metrics['all']['mix']['nats']-record['best_joint'])<1e-11,'development mixture')
    return dict(scope='development only',actions=0,authority='DENY_ALL',
                head=receipt,files=reports,windows=len(check),targets=320*len(check),metrics=metrics,
                mass_error=float(gaps[0]),target_error=float(gaps[1]),log_loss_error=float(gaps[2]))


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('dev',type=Path)
    ap.add_argument('--initial',action='store_true')
    args=ap.parse_args()
    print(json.dumps(evaluate(args.dev,*load(),initial=args.initial),sort_keys=True,indent=2,allow_nan=False))
