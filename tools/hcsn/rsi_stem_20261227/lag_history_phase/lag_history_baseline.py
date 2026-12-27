"""Exploratory causal-history control, independent of frozen HCSN scale selection."""
import argparse
import json
import os
from pathlib import Path
import sys
import time
import numpy as np

FAMILIES = {'current8':(), 'lag1':(1,), 'lag1_2_4_8_16':(1,2,4,8,16)}


def causal_features(raw, norm, offsets):
    raw = np.asarray(raw)
    if raw.ndim != 3 or raw.shape[1:] != (24,8) or not np.isfinite(raw).all():
        raise ValueError('expected finite [N,24,8] observed windows')
    mean,std = np.asarray(norm['feature_mean']),np.asarray(norm['feature_std'])
    x = np.clip((raw.astype(np.float64)-mean)/std,
        -norm['input_clip_abs'],norm['input_clip_abs']).astype(np.float32)
    t = np.arange(23)
    columns = [x[:,:23]]
    for lag in offsets:
        if not isinstance(lag,int) or lag <= 0:
            raise ValueError('lags must be strictly past observations')
        columns.append(x[:,np.maximum(t-lag,0)])
        columns.append(np.broadcast_to((t>=lag).astype(np.float32)[None,:,None],(len(x),23,1)))
    return np.concatenate(columns,axis=2)


def qualify():
    rng = np.random.default_rng(49878)
    raw = rng.normal(size=(3,24,8)).astype(np.float32)
    norm = dict(feature_mean=[0.]*8,feature_std=[1.]*8,input_clip_abs=8.)
    checks = 0
    for family,offsets in FAMILIES.items():
        x = causal_features(raw,norm,offsets)
        if x.shape != (3,23,8+9*len(offsets)):
            raise AssertionError('history feature dimension mismatch')
        for cut in range(23):
            changed = raw.copy()
            changed[:,cut+1:] = rng.normal(size=changed[:,cut+1:].shape)*100
            if not np.array_equal(causal_features(changed,norm,offsets)[:,:cut+1],x[:,:cut+1]):
                raise AssertionError('future observation changed a causal prefix')
            checks += 1
        for block,lag in enumerate(offsets):
            for t in range(23):
                begin = 8+block*9
                if not np.array_equal(x[:,t,begin:begin+8],raw[:,max(t-lag,0)]):
                    raise AssertionError('lag row is not the declared past observation')
                if not np.all(x[:,t,begin+8] == (t>=lag)):
                    raise AssertionError('past availability flag incorrect')
    return dict(passed=True,future_prefix_checks=checks,lag_columns_exact=True,
        offsets={key:list(value) for key,value in FAMILIES.items()},external_test_used=False)


def run(args):
    sys.path.insert(0,str(Path(args.phase_source).resolve()))
    from common import ALPHAS, Moments, sha_file, validate_plan, write_json
    from fit import ErrorSums, data_arrays
    root,destination = Path(args.phase),Path(args.output)
    plan = validate_plan(root)
    if (destination/'selection.json').exists():
        raise FileExistsError('history family and alpha selection already frozen')
    source_sha = sha_file(__file__)
    qualification = qualify()
    start = time.perf_counter()
    train = data_arrays(plan,'train')
    std = np.asarray(plan['normalization']['feature_std'][:4])
    y = (train['next_raw'].astype(np.float64)-train['raw'][:,:23,:4])/std
    candidates,fold_records,final_heads = {},{},{}
    for family,offsets in FAMILIES.items():
        x = causal_features(train['raw'],plan['normalization'],offsets)
        width = x.shape[-1]
        fold_records[family] = []
        for number in range(len(plan['folds'])):
            fit_mask = train['fold_fit'][number]
            val_mask = train['fold_validation'][number,:,None]&~train['parent_exposed']
            fm,vm = Moments(width),Moments(width)
            fm.update(x[fit_mask].reshape(-1,width),y[fit_mask].reshape(-1,4))
            vm.update(x[val_mask],y[val_mask])
            scores = {}
            for name,head in fm.heads().items():
                key = family+'/'+name
                sse = vm.score(head)
                row = candidates.setdefault(key,dict(family=family,readout=name,sse=np.zeros(4),rows=0))
                row['sse'] += sse
                row['rows'] += vm.n
                scores[name] = float(sse.sum()/vm.n/4)
            fold_records[family].append(dict(fold=number+1,fit_rows=fm.n,validation_rows=vm.n,scores=scores))
        total = Moments(width)
        total.update(x.reshape(-1,width),y.reshape(-1,4))
        final_heads[family] = total.heads()
    scores = {key:dict(family=row['family'],readout=row['readout'],mse=float(row['sse'].sum()/row['rows']/4),
        per_coordinate_mse=(row['sse']/row['rows']).tolist(),rows=row['rows']) for key,row in candidates.items()}
    selected = min(scores,key=lambda key:scores[key]['mse'])
    family,name = selected.split('/',1)
    w,b = final_heads[family][name]
    selection = dict(schema='hepta.hcsn.exploratory-causal-history-residual.v1',selected=selected,
        source_sha256=source_sha,parent_plan_sha256=sha_file(root/'plan.json'),
        dataset_sha256=plan['dataset_sha256'],normalization_digest=plan['normalization_digest'],
        candidate_scores=scores,folds=fold_records,families={key:list(value) for key,value in FAMILIES.items()},
        ridge_alphas=list(ALPHAS),selected_parameters=int(w.size+b.size),
        feature_semantics='Parent-normalized/clipped current8 and past8; earliest observation repeats before available history, with explicit availability flag.',
        decoder='unclipped current_raw[:4] + parent_train_std[:4] * residual',
        candidate_protocol_proposed_after_earlier_100m_development_findings=True,
        independent_of_frozen_scale_phase_selection=True,external_development_used_for_this_selection=False,
        external_test_used=False,selection_seconds=time.perf_counter()-start,qualification=qualification)
    write_json(destination/'selection.json',selection)
    np.savez_compressed(destination/'head.npz',weight=w.T,bias=b,offsets=np.asarray(FAMILIES[family],np.int64),
        selection_sha256=np.asarray(sha_file(destination/'selection.json')))
    metrics = {}
    # Development targets are first materialized after this exploratory selection is saved.
    for partition,data in [('train',train),('development',data_arrays(plan,'development'))]:
        features = causal_features(data['raw'],plan['normalization'],FAMILIES[family])
        target = (data['next_raw'].astype(np.float64)-data['raw'][:,:23,:4])/std
        prediction = features@w+b
        sums = ErrorSums()
        sums.add(prediction.astype(np.float64)-target)
        metrics[partition] = sums.result(std)
    report = dict(schema=selection['schema'],selected=selected,parameters=int(w.size+b.size),
        source_sha256=source_sha,selection_sha256=sha_file(destination/'selection.json'),
        metrics=metrics,elapsed_fit_and_evaluate_seconds=time.perf_counter()-start,
        candidate_protocol_proposed_after_earlier_100m_development_findings=True,
        independent_of_frozen_scale_phase_selection=True,external_development_used_for_this_selection=False,
        external_test_used=False,gpu_used=False,foundation_claim_established=False)
    write_json(destination/'report.json',report)
    print(json.dumps(report),flush=True)


if __name__=='__main__':
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--phase-source')
    p.add_argument('--phase')
    p.add_argument('--output')
    p.add_argument('--qualification-only',action='store_true')
    args = p.parse_args()
    if args.qualification_only:
        print(json.dumps(qualify()))
    else:
        if not all((args.phase_source,args.phase,args.output)):
            p.error('--phase-source --phase --output are required')
        run(args)
