"""Explicit residual decoder and independent prediction-only artifact materialization."""
import argparse
import json
import os
from pathlib import Path
import sys
import numpy as np
import torch
from common import SCHEMA, decode_features, json_digest, pinned_checkpoint, sha_file, source_hashes, tensor_hash, validate_plan, write_json

DECODER = dict(mode='known_current_plus_normalized_increment',
    current_fields=['relative_bid_bps','relative_ask_bps','relative_mid_bps','spread_bps'],
    current_source='unclipped raw observed event, same window anchor as targets',
    increment_units='parent training feature standard deviations',
    raw_units='basis_points',raw_rule='current_raw + feature_std[:4] * increment_normalized',
    normalized_rule='(current_raw-feature_mean[:4])/feature_std[:4] + increment_normalized',
    zero_increment_is_exact_raw_persistence=True,level_head_compatible=False)


class FloatReadout(torch.nn.Linear):
    """FP32 readout keeps small residuals separate from low-precision body state."""
    def forward(self, inputs):
        return torch.nn.functional.linear(inputs.float(),self.weight,self.bias)


def decode(current_raw, increment, normalization):
    current = torch.as_tensor(current_raw,device=increment.device,dtype=torch.float64)
    if current.shape!=increment.shape or current.shape[-1]!=4:
        raise ValueError('current and increment coordinates must match exactly')
    if not torch.isfinite(current).all() or not torch.isfinite(increment).all():
        raise ValueError('nonfinite decoder input')
    scale=torch.as_tensor(normalization['feature_std'][:4],device=current.device,dtype=torch.float64)
    mean=torch.as_tensor(normalization['feature_mean'][:4],device=current.device,dtype=torch.float64)
    delta=increment.to(torch.float64)
    return current+scale*delta,(current-mean)/scale+delta


class ResidualRuntime:
    def __init__(self,checkpoint,expected_sha256,frozen_source,device='cpu'):
        artifact,self.binding=pinned_checkpoint(checkpoint,expected_sha256)
        if artifact.get('version')!=SCHEMA or artifact.get('decoder')!=DECODER:
            raise ValueError('only the explicit increment-head schema is supported')
        if 'trainer' in artifact or 'contract' in artifact:
            raise ValueError('residual artifacts must not masquerade as v1 resumable campaigns')
        self.normalization=artifact['normalization']
        if json_digest(self.normalization)!=artifact['lineage']['normalization_digest']:
            raise ValueError('artifact normalization mismatch')
        source=Path(frozen_source)
        for name,expected in artifact['parent_model_source_hashes'].items():
            if sha_file(source/name)!=expected:
                raise ValueError('frozen model source changed')
        sys.path.insert(0,str(source.resolve()))
        from config import HCSNConfig
        from model import HCSNStem
        self.device=torch.device(device)
        self.body_dtype=getattr(torch,artifact['body_dtype'])
        self.model=HCSNStem(HCSNConfig(**artifact['config']),device='meta',dtype=self.body_dtype)
        self.model.heads['prediction']=FloatReadout(artifact['config']['width'],4,bias=True,device='meta',dtype=torch.float32)
        state=artifact['model']
        if any(state[name].dtype!=torch.float32 for name in ('heads.prediction.weight','heads.prediction.bias')):
            raise ValueError('residual head must be materialized FP32')
        self.model.load_state_dict(state,strict=True,assign=True)
        self.model.eval().requires_grad_(False).to(self.device)

    @torch.no_grad()
    def __call__(self,raw_events,state=None):
        raw=torch.as_tensor(raw_events,dtype=torch.float64,device=self.device)
        if raw.ndim!=3 or raw.shape[-1]!=8 or not torch.isfinite(raw).all():
            raise ValueError('expected finite raw observed [batch,time,8]')
        mean=torch.as_tensor(self.normalization['feature_mean'],dtype=torch.float64,device=self.device)
        scale=torch.as_tensor(self.normalization['feature_std'],dtype=torch.float64,device=self.device)
        clip=self.normalization['input_clip_abs']
        inputs=((raw-mean)/scale).clamp(-clip,clip).float().to(self.body_dtype)
        output=self.model(inputs,state=state)
        increment=output['heads']['prediction']
        predicted_raw,predicted_normalized=decode(raw[:,:,:4],increment,self.normalization)
        return dict(prediction_raw=predicted_raw,prediction_normalized=predicted_normalized,
            prediction_increment_normalized=increment,hidden=output['hidden'],state=output['state'],
            drive_normalized=output['heads']['drive'],value_normalized=output['heads']['value'],decoder=DECODER)


def materialize(args):
    torch.set_num_threads(args.cpu_threads)
    root=Path(args.output)
    plan=validate_plan(root)
    folder=root/'fit'/args.arm
    selection=json.loads((folder/'selection.json').read_text())
    report=json.loads((folder/'report.json').read_text())
    if selection['plan_sha256']!=sha_file(root/'plan.json') or report['selection_sha256']!=sha_file(folder/'selection.json'):
        raise ValueError('selection binding changed')
    patch_path=folder/'head_patch.npz'
    if sha_file(patch_path)!=report['patch_sha256']:
        raise ValueError('head patch changed')
    with np.load(patch_path,allow_pickle=False) as patch:
        if str(patch['selection_sha256'])!=report['selection_sha256']:
            raise ValueError('patch refers to another selection')
        proposed={name:torch.from_numpy(patch[key].copy()) for name,key in
            [('heads.prediction.weight','weight'),('heads.prediction.bias','bias')]}
    binding=plan['bases'][args.arm]
    base,_=pinned_checkpoint(binding['path'],binding['sha256'])
    if base['normalization']!=plan['normalization'] or base['config']!=plan['config']:
        raise ValueError('parent normalization/config mismatch')
    patched=dict(base['model'])
    changes={}
    for name,value in proposed.items():
        before=base['model'][name]
        if value.dtype!=torch.float32 or value.shape!=before.shape or not torch.isfinite(value).all():
            raise ValueError('invalid prediction patch')
        patched[name]=value
        changes[name]=dict(elements=value.numel(),changed_numeric_elements=int((value.double()!=before.double()).sum()),
            before_dtype=str(before.dtype),after_dtype=str(value.dtype),before_sha256=tensor_hash(before),after_sha256=tensor_hash(value))
    others=[name for name in patched if name not in changes]
    lineage=dict(parent_checkpoint=binding,arm=args.arm,selected=selection['selected'],
        selection_sha256=report['selection_sha256'],patch_sha256=report['patch_sha256'],
        normalization_digest=plan['normalization_digest'],changed_tensors=changes,other_tensors_unchanged=len(others),
        existing_campaign_resume_compatible=False,external_test_used=False,phase_sources=source_hashes())
    artifact=dict(version=SCHEMA,config=base['config'],model=patched,body_dtype=plan['body_dtype'],
        normalization=base['normalization'],decoder=DECODER,lineage=lineage,
        parent_model_source_hashes=plan['frozen_source_hashes'],dataset_sha256=plan['dataset_sha256'])
    output=folder/'residual_model.pt'
    if output.exists():
        raise FileExistsError(str(output))
    with open(output,'xb') as stream:
        torch.save(artifact,stream)
        stream.flush()
        os.fsync(stream.fileno())
    saved,bound=pinned_checkpoint(output,sha_file(output))
    if any(not torch.equal(saved['model'][name],base['model'][name]) or saved['model'][name].dtype!=base['model'][name].dtype for name in others):
        raise AssertionError('non-prediction tensor changed in materialized checkpoint')
    runtime=ResidualRuntime(output,bound['sha256'],plan['frozen_source'],args.verify_device)
    with np.load(plan['partitions']['development']['path'],allow_pickle=False) as data:
        raw=data['raw'][:args.verify_windows].copy()
    index=json.loads((root/('features_'+args.arm+'.json')).read_text())
    first=next(row for row in index['chunks'] if row['partition']=='development')
    if len(raw)!=first['batch_size'] and len(raw)!=plan['partitions']['development']['windows']:
        raise ValueError('verification geometry must match first collected batch')
    with np.load(first['path'],allow_pickle=False) as chunk:
        expected=decode_features(chunk)[:len(raw)]
    actual=runtime(raw)
    hidden_error=float(np.abs(actual['hidden'][:,:-1].float().cpu().numpy()-expected).max())
    if hidden_error!=0:
        raise AssertionError('runtime changed frozen hidden features')
    raw_tensor=torch.as_tensor(raw[:,:,:4],dtype=torch.float64,device=runtime.device)
    zero=torch.zeros_like(actual['prediction_increment_normalized'])
    exact_persistence=torch.equal(decode(raw_tensor,zero,plan['normalization'])[0],raw_tensor)
    if not exact_persistence:
        raise AssertionError('zero residual decoder is not exact raw persistence')
    verification=dict(schema=SCHEMA,artifact=bound,arm=args.arm,selected=selection['selected'],
        changes=changes,non_prediction_tensors_bitwise_unchanged=len(others),decoder=DECODER,
        reloaded_runtime_hidden_max_abs_difference=hidden_error,zero_decoder_exact_raw_persistence=exact_persistence,
        verification_windows=len(raw),verify_device=args.verify_device,external_test_used=False,
        old_campaign_resume_rejected_by_schema=True)
    write_json(folder/'materialization.json',verification)
    print(json.dumps(verification),flush=True)


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True)
    parser.add_argument('--arm',choices=('all','initial_body'),required=True)
    parser.add_argument('--cpu-threads',type=int,default=2)
    parser.add_argument('--verify-device',default='cpu')
    parser.add_argument('--verify-windows',type=int,default=8)
    materialize(parser.parse_args())
