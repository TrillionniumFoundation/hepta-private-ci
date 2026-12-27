"""Isolated Value-head calibration; never mutates frozen campaign v1 sources.

collect: fixed checkpoint hidden features, train/development terminal rows only.
fit: train-only chronological selection, then external development evaluation.
apply: exact-parent-bound patch into a distinct model artifact, never v1 resume.
"""
from __future__ import annotations
import argparse,hashlib,json,os,sys,time
from pathlib import Path
import numpy as np
from value_role_ridge import ScalarHead,select_from_training,regression_metrics,DEFAULT_ALPHAS

SCHEMA='hepta.hcsn.stem.value-role-calibration.v1'

def sha_file(path):
    digest=hashlib.sha256()
    with open(path,'rb') as stream:
        for block in iter(lambda:stream.read(8*1024*1024),b''):digest.update(block)
    return digest.hexdigest()

def digest_json(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def write_json(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():raise FileExistsError(str(path))
    temp=path.with_name(path.name+'.tmp.'+str(os.getpid()))
    with open(temp,'w') as stream:
        json.dump(value,stream,ensure_ascii=False,indent=2,allow_nan=False);stream.write('\n');stream.flush();os.fsync(stream.fileno())
    os.replace(temp,path)

def phase_sources():
    root=Path(__file__).parent
    return {name:sha_file(root/name) for name in ('value_role_phase.py','value_role_ridge.py')}

def tensor_hash(tensor):
    import torch
    tensor=tensor.detach().cpu().contiguous()
    metadata=json.dumps({'shape':list(tensor.shape),'dtype':str(tensor.dtype)},sort_keys=True).encode()
    return hashlib.sha256(metadata+tensor.reshape(-1).view(torch.uint8).numpy().tobytes()).hexdigest()

def load_checkpoint(path,expected):
    import torch
    with open(path,'rb') as stream:
        digest=hashlib.sha256()
        for block in iter(lambda:stream.read(8*1024*1024),b''):digest.update(block)
        actual=digest.hexdigest();size=stream.tell()
        if actual!=expected:raise ValueError('base checkpoint SHA mismatch')
        stream.seek(0);checkpoint=torch.load(stream,map_location='cpu',weights_only=True)
    return checkpoint,dict(path=str(Path(path).resolve()),sha256=actual,bytes=size)

def collect(args):
    import torch
    torch.set_num_threads(args.cpu_threads)
    if Path(args.output).suffix!='.npz' or Path(args.output).exists():raise ValueError('feature output needs a new .npz path')
    base,binding=load_checkpoint(args.checkpoint,args.checkpoint_sha256)
    source=Path(args.frozen_source).resolve()
    for name,expected in base['contract']['source_hashes'].items():
        if sha_file(source/name)!=expected:raise ValueError('frozen source mismatch: '+name)
    dataset_sha=sha_file(args.dataset)
    if dataset_sha!=base['contract']['dataset_sha256']:raise ValueError('dataset changed from parent checkpoint')
    normalization=base['normalization']
    if digest_json(normalization)!=base['contract']['normalization_digest']:raise ValueError('parent normalization mismatch')
    with np.load(args.dataset,allow_pickle=False) as source_data:
        raw=source_data['events_raw'].astype(np.float64)
        mask=source_data['value_mask'];values=source_data['value_usd']
        train=np.asarray(source_data['train_indices'],dtype=np.int64)
        development=np.asarray(source_data['development_indices'],dtype=np.int64)
        if set(train.tolist())&set(development.tolist()):raise ValueError('partition overlap')
        train_terminal=train[mask[train].any(axis=1)]
        development_terminal=development[mask[development].any(axis=1)]
        ids=np.r_[train_terminal,development_terminal]
        if np.any(mask[ids,:-1]) or not np.all(mask[ids,-1]):raise ValueError('expected final-event terminal targets')
        targets_usd=values[ids,-1,0].astype(np.float64)
        observation_start=source_data['observed_at_ms'][ids,0].copy()
        observation_end=source_data['observed_at_ms'][ids,-1].copy()
        episode_id=source_data['episode_id'][ids].copy()
        request_time=source_data['request_started_at_ms'][ids].copy()
    if digest_json(train.tolist())!=normalization['train_indices_sha256']:raise ValueError('training split changed')
    mean=np.asarray(normalization['feature_mean']);std=np.asarray(normalization['feature_std'])
    normalized=np.clip((raw[ids]-mean)/std,-normalization['input_clip_abs'],normalization['input_clip_abs']).astype(np.float32)
    exposed=set(int(key) for key in base['presentations'])|set(int(i) for i in base.get('guard_indices',[]))
    exposed_mask=np.asarray([int(i) in exposed for i in ids],dtype=bool)
    old_weight=base['model']['heads.value.weight'].detach().cpu().clone()
    old_bias=base['model']['heads.value.bias'].detach().cpu().clone()
    if old_weight.shape[0]!=1 or old_bias.shape!=(1,):raise ValueError('Value role must be scalar')
    metadata=dict(schema=SCHEMA,phase='fixed_feature_collection',base_checkpoint=binding,
        dataset=dict(path=str(Path(args.dataset).resolve()),sha256=dataset_sha),
        base_contract=base['contract'],normalization=normalization,normalization_digest=base['contract']['normalization_digest'],
        base_head_hashes={'heads.value.weight':tensor_hash(old_weight),'heads.value.bias':tensor_hash(old_bias)},
        phase_source_hashes=phase_sources(),training_terminal_records=len(train_terminal),development_terminal_records=len(development_terminal),
        external_test_collected=False,selected_action_scope='observed behavior condition only; not an action training label',
        target_units='IB PAPER observed roundtrip USD after reported commissions',
        exposure_note='Internal head-validation excludes directly consumed parent Value labels; parent shared normalization and representation remain fixed research artifacts.',
        parent_training_steps=int(base['trainer']['steps']),parent_guard_indices=base.get('guard_indices',[]),
        retrospective_only=True,terminal_observed_at_missing=True)
    sys.path.insert(0,str(source))
    from config import HCSNConfig
    from model import HCSNStem
    dtype=getattr(torch,base['contract']['dtype']);device=torch.device(args.device)
    if device.type=='cuda' and not torch.cuda.is_available():raise RuntimeError('requested GPU unavailable')
    model=HCSNStem(HCSNConfig(**base['config']),device='cpu',dtype=dtype)
    model.load_state_dict(base['model'],strict=True);del base
    model.eval()
    for parameter in model.parameters():parameter.requires_grad_(False)
    model.to(device)
    metadata['collection_batch_size']=args.batch_size
    metadata['collection_cpu_threads']=args.cpu_threads
    metadata['scan_mode']=model.config.scan_mode
    features=np.empty((len(ids),old_weight.shape[1]),np.float32)
    original_output=np.empty(len(ids),np.float32)
    if device.type=='cuda':torch.cuda.synchronize(device)
    started=time.perf_counter()
    with torch.no_grad():
        for offset in range(0,len(ids),args.batch_size):
            x=torch.as_tensor(normalized[offset:offset+args.batch_size],device=device,dtype=dtype)
            output=model(x)
            features[offset:offset+len(x)]=output['hidden'][:,-1].float().cpu().numpy()
            original_output[offset:offset+len(x)]=output['heads']['value'][:,-1,0].float().cpu().numpy()
    metadata.update(device=str(device),device_name=torch.cuda.get_device_name(device) if device.type=='cuda' else 'cpu',
        torch_version=str(torch.__version__),feature_seconds=time.perf_counter()-started)
    path=Path(args.output);path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():raise FileExistsError(str(path))
    np.savez_compressed(path,features=features,targets_usd=targets_usd,global_indices=ids,episode_id=episode_id,
        observation_start=observation_start,observation_end=observation_end,request_time=request_time,
        partition=np.r_[np.zeros(len(train_terminal),np.int64),np.ones(len(development_terminal),np.int64)],
        parent_direct_value_exposure=exposed_mask,base_value_normalized=original_output,
        original_weight=old_weight.float().numpy(),original_bias=old_bias.float().numpy(),
        metadata_json=np.asarray(json.dumps(metadata,sort_keys=True,allow_nan=False)))
    receipt=dict(**metadata,feature_archive=dict(path=str(path.resolve()),sha256=sha_file(path),bytes=path.stat().st_size))
    write_json(path.with_suffix('.manifest.json'),receipt)
    print(json.dumps(dict(event='features_collected',archive=receipt['feature_archive'],train=len(train_terminal),development=len(development_terminal),seconds=metadata['feature_seconds'])),flush=True)
    return receipt

def fit(args):
    archive=Path(args.features)
    with np.load(archive,allow_pickle=False) as source:
        metadata=json.loads(str(source['metadata_json']))
        if metadata['schema']!=SCHEMA or metadata['external_test_collected'] is not False:
            raise ValueError('unexpected feature archive or test data included')
        x=source['features'].astype(np.float64);y=source['targets_usd'].astype(np.float64)
        partition=source['partition'];start=source['observation_start'];end=source['observation_end']
        exposed=source['parent_direct_value_exposure'];indices=source['global_indices']
        original_weight=source['original_weight'].astype(np.float64).reshape(-1)
        original_bias=float(source['original_bias'].reshape(-1)[0])
        actual_base_normalized=source['base_value_normalized'].astype(np.float64)
    if not np.isin(partition,[0,1]).all():raise ValueError('only training and development partitions allowed')
    train=np.flatnonzero(partition==0);development=np.flatnonzero(partition==1)
    normalization=metadata['normalization'];unit_scale=normalization['value_std_usd'];unit_mean=normalization['value_mean_usd']
    prior=ScalarHead(original_weight*unit_scale,original_bias*unit_scale+unit_mean,'parent')
    head,selection=select_from_training(x[train],y[train],start[train],end[train],prior=prior,
        excluded_validation=exposed[train],alphas=args.alphas,fold_count=args.folds)
    selection.update(schema=SCHEMA,base_checkpoint=metadata['base_checkpoint'],
        feature_archive=dict(path=str(archive.resolve()),sha256=sha_file(archive)),
        training_global_indices=indices[train].tolist(),collection_source_hashes=metadata['phase_source_hashes'],
        fitting_source_hashes=phase_sources(),normalization_digest=metadata['normalization_digest'])
    out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    write_json(out/'selection.json',selection)
    selection_sha=sha_file(out/'selection.json')
    if head.family=='no_change':
        weight_normalized=original_weight.copy();bias_normalized=original_bias
    else:
        weight_normalized=head.weight/unit_scale;bias_normalized=(head.bias-unit_mean)/unit_scale
    patch_metadata=dict(schema=SCHEMA,phase='value_head_patch',selected=selection['selected'],
        selection_sha256=selection_sha,base_checkpoint=metadata['base_checkpoint'],
        dataset=metadata['dataset'],normalization=normalization,normalization_digest=metadata['normalization_digest'],
        base_head_hashes=metadata['base_head_hashes'],base_contract=metadata['base_contract'],
        feature_archive=selection['feature_archive'],fitting_source_hashes=phase_sources(),
        updated_tensor_names=['heads.value.weight','heads.value.bias'],units=metadata['target_units'],
        parent_direct_label_exposure_excluded_from_inner_validation=True,
        shared_parent_normalization_fixed=True,retrospective_only=True,external_test_used=False)
    patch=out/'value_head_patch.npz'
    if patch.exists():raise FileExistsError(str(patch))
    np.savez_compressed(patch,weight=weight_normalized[None],bias=np.asarray([bias_normalized]),
        metadata_json=np.asarray(json.dumps(patch_metadata,sort_keys=True,allow_nan=False)))
    # No external development prediction is evaluated until selection is saved.
    external=None
    if len(development):
        actual_parent=actual_base_normalized[development]*unit_scale+unit_mean
        external=dict(partition='retrospective_development',used_for_selection=False,
            selected_fp64_head=regression_metrics(head.predict(x[development]),y[development]),
            parent_materialized_head=regression_metrics(actual_parent,y[development]),
            parent_fp64_linear_reconstruction=regression_metrics(prior.predict(x[development]),y[development]),
            training_mean=regression_metrics(np.full(len(development),float(y[train].mean())),y[development]))
    report=dict(schema=SCHEMA,status='fit_complete',selection=selection['selected'],
        selection_sha256=selection_sha,external_development=external,
        training_metrics=selection['final_training_metrics'],
        patch=dict(path=str(patch.resolve()),sha256=sha_file(patch),bytes=patch.stat().st_size),
        model_weights_changed=False,materialization_required=True,
        claim='A conditional Value-role calibration candidate, not a new foundation capability result.')
    write_json(out/'fit_report.json',report)
    print(json.dumps(report,allow_nan=False),flush=True)
    return report

def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    collection=sub.add_parser('collect');collection.add_argument('--checkpoint',required=True)
    collection.add_argument('--checkpoint-sha256',required=True);collection.add_argument('--dataset',required=True)
    collection.add_argument('--frozen-source',required=True);collection.add_argument('--output',required=True)
    collection.add_argument('--device',default='cuda');collection.add_argument('--batch-size',type=int,default=8)
    collection.add_argument('--cpu-threads',type=int,default=2)
    fitting=sub.add_parser('fit');fitting.add_argument('--features',required=True);fitting.add_argument('--output',required=True)
    fitting.add_argument('--alphas',type=float,nargs='+',default=list(DEFAULT_ALPHAS));fitting.add_argument('--folds',type=int,default=3)
    applying=sub.add_parser('apply');applying.add_argument('--checkpoint',required=True);applying.add_argument('--patch',required=True)
    applying.add_argument('--features',required=True);applying.add_argument('--output',required=True)
    applying.add_argument('--cpu-threads',type=int,default=2)
    args=parser.parse_args()
    if getattr(args,'cpu_threads',1)<1 or getattr(args,'batch_size',1)<1 or getattr(args,'folds',1)<1:parser.error('positive count required')
    return {'collect':collect,'fit':fit,'apply':apply}[args.command](args)

def apply(args):
    import torch
    torch.set_num_threads(args.cpu_threads)
    with np.load(args.patch,allow_pickle=False) as patch:
        metadata=json.loads(str(patch['metadata_json']))
        weight,bias=patch['weight'].copy(),patch['bias'].copy()
    if metadata['schema']!=SCHEMA:raise ValueError('unexpected patch schema')
    base,binding=load_checkpoint(args.checkpoint,metadata['base_checkpoint']['sha256'])
    if base['contract']!=metadata['base_contract']:raise ValueError('base contract mismatch')
    if digest_json(base['normalization'])!=metadata['normalization_digest']:raise ValueError('normalization mismatch')
    parent_state=base['model'];patched_state=dict(parent_state);changes={}
    for name,array in [('heads.value.weight',weight),('heads.value.bias',bias)]:
        original=parent_state[name]
        if tensor_hash(original)!=metadata['base_head_hashes'][name]:raise ValueError('parent Value head mismatch')
        proposed=torch.as_tensor(array).to(dtype=original.dtype,device='cpu')
        if proposed.shape!=original.shape or not torch.isfinite(proposed.float()).all():raise ValueError('invalid head patch')
        changed=int(torch.count_nonzero(proposed!=original))
        patched_state[name]=proposed
        changes[name]=dict(elements=original.numel(),changed_elements=changed,parent_sha256=tensor_hash(original),
            patched_sha256=tensor_hash(proposed),max_abs_change=float((proposed.float()-original.float()).abs().max()))
    others=[name for name in parent_state if name not in changes]
    if not all(patched_state[name] is parent_state[name] for name in others):raise AssertionError('unexpected body/head mutation')
    feature_path=Path(args.features)
    if sha_file(feature_path)!=metadata['feature_archive']['sha256']:raise ValueError('feature archive changed')
    with np.load(feature_path,allow_pickle=False) as features:
        x=torch.from_numpy(features['features']).to(patched_state['heads.value.weight'].dtype)
        y=features['targets_usd'].astype(np.float64);partition=features['partition']
        original_gpu_values=features['base_value_normalized'].astype(np.float64)
    with torch.no_grad():
        prediction=torch.nn.functional.linear(x,patched_state['heads.value.weight'],patched_state['heads.value.bias']).float().numpy().reshape(-1)
        original_cpu=torch.nn.functional.linear(x,parent_state['heads.value.weight'],parent_state['heads.value.bias']).float().numpy().reshape(-1)
    norm=base['normalization'];scale=norm['value_std_usd'];mean=norm['value_mean_usd']
    metrics={}
    for name,code in [('train',0),('retrospective_development',1)]:
        ids=np.flatnonzero(partition==code)
        if len(ids):metrics[name]=dict(patched_materialized_head_cpu=regression_metrics(prediction[ids]*scale+mean,y[ids]),
            parent_materialized_gpu_from_collection=regression_metrics(original_gpu_values[ids]*scale+mean,y[ids]),
            parent_recomputed_cpu=regression_metrics(original_cpu[ids]*scale+mean,y[ids]))
    lineage=dict(schema=SCHEMA,phase='materialized_value_head_calibration',parent_checkpoint=binding,
        patch=dict(path=str(Path(args.patch).resolve()),sha256=sha_file(args.patch)),
        selection=metadata['selected'],selection_sha256=metadata['selection_sha256'],
        source_hashes=phase_sources(),normalization_digest=metadata['normalization_digest'],
        changed_tensors=changes,other_tensors_unchanged=len(others),
        existing_campaign_resume_compatible=False,external_test_used=False,
        prior_training_steps=int(base['trainer']['steps']))
    result=dict(version=SCHEMA,model=patched_state,config=base['config'],normalization=base['normalization'],
        dataset_binding=metadata['dataset'],lineage=lineage,
        parent_model_source_hashes=base['contract']['source_hashes'],materialized_role_metrics=metrics)
    output=Path(args.output);output.parent.mkdir(parents=True,exist_ok=True)
    if output.exists():raise FileExistsError(str(output))
    temporary=output.with_name(output.name+'.tmp.'+str(os.getpid()))
    with open(temporary,'wb') as stream:torch.save(result,stream);stream.flush();os.fsync(stream.fileno())
    os.replace(temporary,output)
    report=dict(schema=SCHEMA,status='materialized',checkpoint=dict(path=str(output.resolve()),sha256=sha_file(output),bytes=output.stat().st_size),
        lineage=lineage,metrics=metrics,parent_gpu_vs_cpu_prediction_max_abs_normalized=float(np.max(np.abs(original_cpu-original_gpu_values))),
        selected_head_actual_changed_elements=sum(value['changed_elements'] for value in changes.values()),
        frozen_body_and_other_heads=True,evaluation='fixed collected hidden features; patched low-precision head executed on CPU; full runtime admission is separate')
    write_json(output.with_suffix('.report.json'),report)
    print(json.dumps(report,allow_nan=False),flush=True)
    return report

if __name__=='__main__':main()
