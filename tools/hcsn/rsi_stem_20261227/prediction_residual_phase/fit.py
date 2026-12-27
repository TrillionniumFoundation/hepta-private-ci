"""Train-only blocked selection; external dev is opened after selection is saved."""
import argparse
import json
import os
from pathlib import Path
import time
import numpy as np
from common import ALPHAS, SCHEMA, Moments, decode_features, sha_file, source_hashes, validate_plan, write_json


def feature_index(root, plan, arm):
    path = Path(root)/('features_'+arm+'.json')
    index = json.loads(path.read_text())
    if not index['complete'] or index['arm']!=arm or index['plan_sha256']!=sha_file(Path(root)/'plan.json'):
        raise ValueError('incomplete or changed feature collection')
    for partition in ('train','development'):
        offset = 0
        for chunk in index['chunks']:
            if chunk['partition']!=partition:
                continue
            if chunk['start']!=offset or chunk['parent_checkpoint_sha256']!=plan['bases'][arm]['sha256']:
                raise ValueError('feature chunks are not contiguous or correctly bound')
            offset = chunk['stop']
        if offset!=plan['partitions'][partition]['windows']:
            raise ValueError('feature collection missing windows')
    return index


def data_arrays(plan, partition):
    binding = plan['partitions'][partition]
    if sha_file(binding['path'])!=binding['sha256']:
        raise ValueError('phase data changed')
    with np.load(binding['path'],allow_pickle=False) as archive:
        return {key:archive[key].copy() for key in archive.files}


def chunks(index, partition):
    for record in index['chunks']:
        if record['partition']!=partition:
            continue
        if sha_file(record['path'])!=record['sha256']:
            raise ValueError('feature chunk hash mismatch')
        with np.load(record['path'],allow_pickle=False) as archive:
            yield record, decode_features(archive), archive['parent_prediction_normalized'].copy()


def training_statistics(plan, index, data):
    """Each observation contributes to one covariance group, then groups merge."""
    width, nfolds = plan['config']['width'], len(plan['folds'])
    scale = np.asarray(plan['normalization']['feature_std'][:4])
    y = (data['next_raw'].astype(np.float64)-data['raw'][:,:-1,:4])/scale
    codes = np.zeros(y.shape[:2],np.int64)
    for fold in range(nfolds):
        codes |= data['fold_fit'][fold,:,None].astype(np.int64)*(1<<fold)
        codes |= (data['fold_validation'][fold,:,None]&~data['parent_exposed']).astype(np.int64)*(1<<(nfolds+fold))
    groups = {}
    for record,x,_ in chunks(index,'train'):
        take = slice(record['start'],record['stop'])
        code_chunk, y_chunk = codes[take], y[take]
        for code in np.unique(code_chunk):
            if int(code) not in groups:
                groups[int(code)]=Moments(width)
            group = groups[int(code)]
            mask = code_chunk==code
            group.update(x[mask],y_chunk[mask])
    total = Moments(width)
    fit, validation = [Moments(width) for _ in range(nfolds)],[Moments(width) for _ in range(nfolds)]
    for code,group in groups.items():
        total.merge(group)
        for fold in range(nfolds):
            if code & (1<<fold):
                fit[fold].merge(group)
            if code & (1<<(nfolds+fold)):
                validation[fold].merge(group)
    if total.n!=len(y)*23 or any(group.n<2 for group in fit+validation):
        raise ValueError('invalid coverage of temporal statistics')
    return total,fit,validation,dict(groups=len(groups),transition_rows=total.n)


class ErrorSums:
    def __init__(self):
        self.n=0
        self.sq=np.zeros(4)
        self.absolute=np.zeros(4)
        self.signed=np.zeros(4)

    def add(self,error):
        error=np.asarray(error,np.float64).reshape(-1,4)
        if not np.isfinite(error).all():
            raise ValueError('nonfinite evaluation error')
        self.n+=len(error)
        self.sq+=np.square(error).sum(0)
        self.absolute+=np.abs(error).sum(0)
        self.signed+=error.sum(0)

    def result(self,scale):
        return dict(transition_rows=self.n,components=self.n*4,mse=float(self.sq.sum()/self.n/4),
            per_coordinate_mse=(self.sq/self.n).tolist(),mae=float(self.absolute.sum()/self.n/4),
            bias=float(self.signed.sum()/self.n/4),raw_mse=float(np.dot(self.sq,scale**2)/self.n/4),
            raw_per_coordinate_mse=(self.sq/self.n*scale**2).tolist(),raw_units='basis_points')


def evaluate_partition(plan,index,data,partition,head,training_mean):
    import torch
    scale=np.asarray(plan['normalization']['feature_std'][:4])
    mean=np.asarray(plan['normalization']['feature_mean'][:4])
    w,b=(torch.from_numpy(np.asarray(value,np.float32)) for value in head)
    sums={name:ErrorSums() for name in ('selected_fp32_readout','zero_residual_persistence','training_mean_residual','parent_level_head')}
    max_linear_rounding_error=0.
    for record,x,parent in chunks(index,partition):
        take=slice(record['start'],record['stop'])
        current=data['raw'][take,:-1,:4].astype(np.float64)
        future=data['next_raw'][take].astype(np.float64)
        delta=(future-current)/scale
        with torch.no_grad():
            residual=torch.nn.functional.linear(torch.from_numpy(x),w.T.contiguous(),b).numpy()
        sums['selected_fp32_readout'].add(residual.astype(np.float64)-delta)
        sums['zero_residual_persistence'].add(-delta)
        sums['training_mean_residual'].add(np.asarray(training_mean,np.float32)-delta)
        sums['parent_level_head'].add(parent.astype(np.float64)-(future-mean)/scale)
        exact=x.astype(np.float64)@head[0].astype(np.float64)+head[1].astype(np.float64)
        max_linear_rounding_error=max(max_linear_rounding_error,float(np.abs(residual-exact).max()))
    return dict(metrics={name:value.result(scale) for name,value in sums.items()},
        max_fp32_matmul_vs_fp64_reconstruction_abs=max_linear_rounding_error,
        unique_timestamp_pairs=plan['partitions'][partition]['unique_timestamp_pairs'])


def fit(args):
    import torch
    torch.set_num_threads(args.cpu_threads)
    root=Path(args.output)
    plan=validate_plan(root)
    index=feature_index(root,plan,args.arm)
    destination=root/'fit'/args.arm
    if (destination/'selection.json').exists():
        raise FileExistsError('selection already frozen')
    started=time.perf_counter()
    train=data_arrays(plan,'train')
    total,fitting,validation,statistics=training_statistics(plan,index,train)
    candidates={}
    fold_records=[]
    for number,(fm,vm) in enumerate(zip(fitting,validation)):
        heads=fm.heads()
        scores={name:vm.score(head) for name,head in heads.items()}
        for name,sse in scores.items():
            entry=candidates.setdefault(name,dict(sse=np.zeros(4),rows=0))
            entry['sse']+=sse
            entry['rows']+=vm.n
        fold_records.append(dict(plan['folds'][number],fit_transition_rows=fm.n,
            validation_transition_rows=vm.n,scores={name:float(sse.sum()/vm.n/4) for name,sse in scores.items()}))
    scores={name:dict(mse=float(item['sse'].sum()/item['rows']/4),
        per_coordinate_mse=(item['sse']/item['rows']).tolist(),rows=item['rows']) for name,item in candidates.items()}
    selected=min(scores,key=lambda name:scores[name]['mse'])
    final_heads=total.heads()
    head=final_heads[selected]
    selection=dict(schema=SCHEMA,arm=args.arm,selected=selected,candidate_scores=scores,folds=fold_records,
        plan_sha256=sha_file(root/'plan.json'),feature_index_sha256=sha_file(root/('features_'+args.arm+'.json')),
        base_checkpoint=plan['bases'][args.arm],normalization_digest=plan['normalization_digest'],
        objective='mean per-component squared normalized observed increment error',
        ridge_penalty='mean squared target error plus alpha times squared standardized-feature weights; intercept unpenalized',
        ridge_alphas=list(ALPHAS),fit_precision='FP64 centered primal covariance, eigensolve; delivered head rounded FP32',
        cv_score_precision='FP64 reconstruction using delivered FP32 coefficients; actual FP32 kernel checked separately',
        selection_scope=plan['selection_scope'],parent_exposure_exclusion=plan['validation_exclusion'],
        external_development_used_for_selection=False,external_test_used=False,phase_sources=source_hashes(),
        statistics=statistics,selection_seconds=time.perf_counter()-started)
    write_json(destination/'selection.json',selection)
    np.savez_compressed(destination/'head_patch.npz',weight=head[0].T,bias=head[1],
        selection_sha256=np.asarray(sha_file(destination/'selection.json')))
    # External development targets/features are first opened after immutable selection.
    dev=data_arrays(plan,'development')
    external=evaluate_partition(plan,index,dev,'development',head,total.my)
    training=evaluate_partition(plan,index,train,'train',head,total.my)
    report=dict(schema=SCHEMA,arm=args.arm,selected=selected,selection_sha256=sha_file(destination/'selection.json'),
        patch_sha256=sha_file(destination/'head_patch.npz'),external_development=external,training=training,
        external_development_used_for_selection=False,external_test_used=False,
        base_checkpoint=plan['bases'][args.arm],feature_seconds=index['feature_seconds'],
        elapsed_fit_and_evaluate_seconds=time.perf_counter()-started,
        body_information_gain_established=False,retrospective_conditional_readout_experiment=True)
    write_json(destination/'report.json',report)
    print(json.dumps(report),flush=True)


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True)
    parser.add_argument('--arm',choices=('all','initial_body'),required=True)
    parser.add_argument('--cpu-threads',type=int,default=2)
    fit(parser.parse_args())
