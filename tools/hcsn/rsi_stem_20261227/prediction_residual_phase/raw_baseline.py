"""Independent causal raw-input residual baseline, frozen before dev evaluation."""
import argparse
import json
from pathlib import Path
import time
import numpy as np
from common import ALPHAS, SCHEMA, Moments, sha_file, validate_plan, write_json
from fit import data_arrays, ErrorSums


def arrays(data,norm):
    mean,std=np.asarray(norm['feature_mean']),np.asarray(norm['feature_std'])
    x=np.clip((data['raw'].astype(np.float64)-mean)/std,-norm['input_clip_abs'],norm['input_clip_abs']).astype(np.float32)[:,:-1]
    y=(data['next_raw'].astype(np.float64)-data['raw'][:,:-1,:4])/std[:4]
    return x,y


def run(args):
    root=Path(args.output)
    plan=validate_plan(root)
    folder=root/'raw_input_baseline'
    started=time.perf_counter()
    train=data_arrays(plan,'train')
    x,y=arrays(train,plan['normalization'])
    combined={}
    folds=[]
    for fold in range(len(plan['folds'])):
        fit_mask=train['fold_fit'][fold]
        val_mask=train['fold_validation'][fold,:,None]&~train['parent_exposed']
        fm,vm=Moments(8),Moments(8)
        fm.update(x[fit_mask].reshape(-1,8),y[fit_mask].reshape(-1,4))
        vm.update(x[val_mask],y[val_mask])
        scores={name:vm.score(head) for name,head in fm.heads().items()}
        for name,sse in scores.items():
            item=combined.setdefault(name,dict(sse=np.zeros(4),rows=0))
            item['sse']+=sse
            item['rows']+=vm.n
        folds.append(dict(fold=fold+1,fit_rows=fm.n,validation_rows=vm.n,
            scores={name:float(sse.sum()/vm.n/4) for name,sse in scores.items()}))
    scores={name:dict(mse=float(value['sse'].sum()/value['rows']/4),rows=value['rows']) for name,value in combined.items()}
    selected=min(scores,key=lambda name:scores[name]['mse'])
    total=Moments(8)
    total.update(x.reshape(-1,8),y.reshape(-1,4))
    w,b=total.heads()[selected]
    selection=dict(schema=SCHEMA,baseline='causal_current_input8_residual',selected=selected,
        candidate_scores=scores,folds=folds,ridge_alphas=list(ALPHAS),train_rows=total.n,
        parent_plan_sha256=sha_file(root/'plan.json'),baseline_source_sha256=sha_file(__file__),
        feature_definition='same eight current observed inputs, parent train normalization and clipping; no HCSN hidden state',
        decoder='unclipped current_raw[:4] + parent_train_std[:4] * residual',
        external_development_used_for_selection=False,external_test_used=False)
    write_json(folder/'selection.json',selection)
    np.savez_compressed(folder/'head.npz',weight=w.T,bias=b,selection_sha256=np.asarray(sha_file(folder/'selection.json')))
    metrics={}
    for partition,data in [('train',train),('development',data_arrays(plan,'development'))]:
        features,target=arrays(data,plan['normalization'])
        residual=features@w+b
        sums=ErrorSums()
        sums.add(residual.astype(np.float64)-target)
        metrics[partition]=sums.result(np.asarray(plan['normalization']['feature_std'][:4]))
    report=dict(schema=SCHEMA,baseline='causal_current_input8_residual',selected=selected,parameters=int(w.size+b.size),
        selection_sha256=sha_file(folder/'selection.json'),source_sha256=sha_file(__file__),metrics=metrics,
        external_development_used_for_selection=False,external_test_used=False,seconds=time.perf_counter()-started)
    write_json(folder/'report.json',report)
    print(json.dumps(report),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',required=True)
    run(p.parse_args())
