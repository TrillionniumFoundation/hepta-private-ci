"""Load an actual edited HCSN checkpoint into the strict Cell research bridge.

Single-event execution is a distinct numerical profile. BF16 batched/streamed
outputs need not be bitwise equal. No missing action or calibration is invented.
"""
from __future__ import annotations
from dataclasses import asdict
import copy,hashlib,inspect,json,math,os
from pathlib import Path
import numpy as np
import torch
import config as config_module
import model as model_module
from config import HCSNConfig
from model import HCSNStem
from runtime_contract import (ContractError,FeatureBinding,EventScope,EventEnvelope,
    SharedStemSession,export_representation,quantize_q24,Q24)

SCHEMA='hepta.hcsn.trained-checkpoint-runtime.v1'
HEADS={'drive':dict(dim=4,kind='mse'),'prediction':dict(dim=4,kind='mse'),'value':dict(dim=1,kind='mse')}
RAW_FIELDS=('bid_relative_first_bps','ask_relative_first_bps','mid_relative_first_bps',
            'spread_bps','log1p_delta_seconds','age_seconds','selected_side_final_only','selected_action_known_final_only')

def digest_json(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def hash_file(path):
    digest=hashlib.sha256()
    with open(path,'rb') as stream:
        for block in iter(lambda:stream.read(8*1024*1024),b''):digest.update(block)
    return digest.hexdigest()

def hash_tensor(value):
    value=value.detach().cpu().contiguous()
    digest=hashlib.sha256(json.dumps({'shape':list(value.shape),'dtype':str(value.dtype)},sort_keys=True).encode())
    digest.update(value.reshape(-1).view(torch.uint8).numpy().tobytes())
    return digest.hexdigest()

def read_checkpoint(path,expected_sha256=None):
    # Hash and deserialize the same open file, even if last.pt is atomically replaced.
    with open(path,'rb') as stream:
        before=os.fstat(stream.fileno());digest=hashlib.sha256()
        for block in iter(lambda:stream.read(8*1024*1024),b''):digest.update(block)
        actual=digest.hexdigest()
        if expected_sha256 is not None and actual!=expected_sha256:raise ContractError('checkpoint file hash mismatch')
        stream.seek(0);checkpoint=torch.load(stream,map_location='cpu',weights_only=True)
        after=os.fstat(stream.fileno())
        if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):raise ContractError('checkpoint changed during loading')
    return checkpoint,actual,before.st_size

def execution_profile(model,*,chunk_size=1,scan_mode='parallel'):
    parameter=next(model.parameters());device=parameter.device
    return dict(schema='hepta.hcsn.execution-profile.v1',batch_size=1,chunk_size=chunk_size,
        scan_mode=scan_mode,dtype=str(parameter.dtype),state_dtype='torch.float32',
        torch_version=str(torch.__version__),device_type=device.type,device=str(device),
        device_name=torch.cuda.get_device_name(device) if device.type=='cuda' else 'CPU',
        hip_version=str(torch.version.hip),cuda_version=str(torch.version.cuda),
        deterministic_algorithms=torch.are_deterministic_algorithms_enabled(),
        float32_matmul_precision=torch.get_float32_matmul_precision(),
        cpu_threads=torch.get_num_threads(),
        cuda_matmul_allow_tf32=bool(torch.backends.cuda.matmul.allow_tf32),
        input_profile='raw-f32/train-f64-normalization/clamp8/f32/nearest-even-q24/trained-dtype',
        bitwise_equivalence_across_profiles=False)

class CheckpointRuntime:
    def __init__(self,path,*,device='cpu',generation=1,expected_sha256=None,allow_qualification_checkpoint=False):
        checkpoint,file_hash,file_bytes=read_checkpoint(path,expected_sha256)
        contract=checkpoint['contract'];normalization=checkpoint['normalization']
        if contract.get('version')!='hepta.hcsn.stem.weight-edit-campaign.v1':raise ContractError('unsupported campaign schema')
        if not contract['target_scale'] and not allow_qualification_checkpoint:raise ContractError('tiny qualification checkpoint is not a target-scale runtime artifact')
        if checkpoint['config']!=contract['config']:raise ContractError('model configuration binding mismatch')
        if contract['config']['heads']!=HEADS or contract['config']['input_dim']!=8 or contract['config']['scan_mode']!='parallel':
            raise ContractError('unsupported input/head/scan profile')
        if normalization['dataset_sha256']!=contract['dataset_sha256'] or checkpoint['dataset']['sha256']!=contract['dataset_sha256']:
            raise ContractError('dataset/normalization source mismatch')
        if digest_json(normalization)!=contract['normalization_digest'] or normalization.get('fitted_partition')!='train':
            raise ContractError('train normalization binding mismatch')
        for name,module in (('model.py',model_module),('config.py',config_module)):
            if hash_file(inspect.getfile(module))!=contract['source_hashes'][name]:
                raise ContractError('running implementation differs from trained source: '+name)
        self.mean=np.asarray(normalization['feature_mean'],dtype=np.float64)
        self.std=np.asarray(normalization['feature_std'],dtype=np.float64)
        if self.mean.shape!=(8,) or self.std.shape!=(8,) or not np.isfinite(self.mean).all() or not np.isfinite(self.std).all() or (self.std<=0).any():
            raise ContractError('invalid frozen input normalization')
        if np.any(self.mean[6:]!=0) or np.any(self.std[6:]!=1) or normalization['input_clip_abs']!=8.:
            raise ContractError('indicator/clip profile changed')
        self.value_mean=float(normalization['value_mean_usd']);self.value_std=float(normalization['value_std_usd'])
        if not math.isfinite(self.value_mean) or not math.isfinite(self.value_std) or self.value_std<=0:
            raise ContractError('invalid value USD normalization')
        self.value_labels=int(normalization['training_value_components'])
        config=HCSNConfig(**contract['config']);dtype=getattr(torch,contract['dtype'])
        state=checkpoint.pop('model');tensor_manifest={};changed_tensors=0
        if int(checkpoint['trainer']['accepted_steps'])<1:raise ContractError('checkpoint has no accepted weight-edit steps')
        initial=checkpoint['initial_hashes']['tensors'];net=checkpoint.get('net_changes')
        for name,value in state.items():
            if value.dtype!=dtype or not torch.isfinite(value.float()).all():raise ContractError('invalid checkpoint tensor dtype/value')
            tensor_hash=hash_tensor(value)
            tensor_manifest[name]=dict(shape=list(value.shape),dtype=str(value.dtype),elements=value.numel(),sha256=tensor_hash)
            changed_tensors+=int(tensor_hash!=initial[name]['sha256'])
            if net is not None and tensor_hash!=net['tensors'][name]['final_sha256']:raise ContractError('final tensor evidence differs from weights')
        if not changed_tensors:raise ContractError('checkpoint still equals initial weights')
        weights_hash=digest_json(tensor_manifest)
        self.model=HCSNStem(config,device='meta',dtype=dtype)
        self.model.load_state_dict(state,strict=True,assign=True)
        self.model.to(device);self.model.eval()
        for value in self.model.parameters():value.requires_grad_(False)
        del state
        self.profile=execution_profile(self.model,chunk_size=1,scan_mode=config.scan_mode)
        self.profile_digest=digest_json(self.profile)
        self.normalization=normalization;self.normalization_digest=contract['normalization_digest']
        self.training_dataset_sha256=contract['dataset_sha256'];self.generation=generation
        input_schema=dict(schema='hepta.hcsn.quoted-event-fields.v1',fields=RAW_FIELDS,raw_dtype='float32',
                          action_timing='selected side/known only at the final observed decision event')
        output_schema=dict(schema='hepta.hcsn.domain-stem-readouts.v1',drive=4,prediction=4,value=1,
            drive_prediction_units='training-standardized relative quote/spread basis points',value_units='USD',
            normalization=self.normalization_digest,unsupported=('action','uncertainty','confidence','global-NDU'))
        runtime_sources={'checkpoint_runtime.py':hash_file(__file__),
                         'runtime_contract.py':hash_file(inspect.getfile(SharedStemSession))}
        encoder_hash=digest_json(dict(weights=weights_hash,normalization=self.normalization_digest,
            model_source=contract['source_hashes']['model.py'],runtime_sources=runtime_sources,
            profile=self.profile_digest,output_schema=output_schema))
        self.binding=FeatureBinding(encoder_digest=encoder_hash,weights_digest=weights_hash,generation=generation,
            observation_schema_digest=digest_json(input_schema),feature_schema_digest=digest_json(dict(input_schema,normalization=self.normalization_digest)),
            normalization_digest=self.normalization_digest,input_units_digest=digest_json(dict(fields=RAW_FIELDS,units=['bps']*4+['log1p_seconds','seconds','side','known'])),
            objective_digest=digest_json(dict(task='observed_reconstruction_prediction_selected_behavior_value',training_data=self.training_dataset_sha256)),
            input_width=8,output_schema_digest=digest_json(output_schema),output_width=4)
        self.session=SharedStemSession(self.model,self.binding,projection_head='drive')
        self._weight_versions=tuple((id(value),value._version) for value in self.model.parameters())
        self._model_config=asdict(config);self._observed_time=None;self._origin_observed_time=None
        self.manifest=dict(schema=SCHEMA,checkpoint_path=str(Path(path).resolve()),checkpoint_sha256=file_hash,
            checkpoint_bytes=file_bytes,weights_tensor_sha256=weights_hash,parameters=sum(p.numel() for p in self.model.parameters()),
            target_scale=contract['target_scale'],training_steps=int(checkpoint['trainer']['steps']),
            accepted_edit_steps=int(checkpoint['trainer']['accepted_steps']),changed_tensors_from_initial=changed_tensors,
            training_dataset_sha256=self.training_dataset_sha256,training_source_hashes=contract['source_hashes'],
            runtime_source_hashes=runtime_sources,
            normalization=normalization,normalization_digest=self.normalization_digest,profile=self.profile,
            profile_digest=self.profile_digest,binding=asdict(self.binding),action_and_uncertainty_trained=False,
            calibration_status='unavailable',value_scope='historical IB PAPER selected-behavior USD only',
            native_owner_admission=False,source_authentication='external owner responsibility; these hashes bind bytes only')

    def encode(self,raw_values):
        raw=np.asarray(raw_values,dtype=np.float32)
        if raw.shape!=(8,) or not np.isfinite(raw).all():raise ContractError('eight finite raw float32 event fields required')
        if raw[6] not in (-1.,0.,1.) or raw[7] not in (0.,1.) or (raw[7]==0 and raw[6]!=0):
            raise ContractError('selected side/known indicators disagree')
        normalized=(raw.astype(np.float64)-self.mean)/self.std
        clipped=np.clip(normalized,-8,8).astype(np.float32)
        q24=quantize_q24(clipped.astype(np.float64).tolist())
        return q24,dict(raw_fields=raw.astype(np.float64).tolist(),clipped_components=int(np.count_nonzero(np.abs(normalized)>8)),
            preprocessing_digest=digest_json(dict(normalization=self.normalization_digest,profile=self.profile_digest)),
            encoded_q24=list(q24))

    def new_session(self):
        """Share immutable weights but explicitly cold-start a different stream."""
        if tuple((id(value),value._version) for value in self.model.parameters())!=self._weight_versions:
            raise ContractError('loaded checkpoint weights changed; load a new artifact/generation')
        result=copy.copy(self)
        result.session=SharedStemSession(self.model,self.binding,projection_head='drive')
        result._observed_time=None;result._origin_observed_time=None
        return result

    def step(self,raw_values,*,scope:EventScope,logical_sequence:int,monotonic_micros:int,
             deadline_micros:int,source_frontier:str,ndu_snapshot_digest:str,
             observed_at_micros:int|None=None,cell_ids=('domain-cell',)):
        if tuple((id(value),value._version) for value in self.model.parameters())!=self._weight_versions:
            raise ContractError('loaded checkpoint weights changed inside a bound runtime')
        if asdict(self.model.config)!=self._model_config or execution_profile(self.model,scan_mode=self.model.config.scan_mode)!=self.profile:
            raise ContractError('runtime numerical profile changed; create a separately qualified artifact')
        values,encoding=self.encode(raw_values);raw=encoding['raw_fields']
        if raw[4]<0 or raw[5]<0:raise ContractError('observed interval/age must be nonnegative')
        origin=self._origin_observed_time
        if observed_at_micros is not None:
            if not isinstance(observed_at_micros,int) or isinstance(observed_at_micros,bool) or observed_at_micros<0:
                raise ContractError('source observed_at must be nonnegative integer microseconds')
            if self._observed_time is None:
                origin=observed_at_micros
                if abs(raw[4])>1e-6 or abs(raw[5])>1e-6:raise ContractError('cold observed window must start with zero interval and age')
            else:
                delta=(observed_at_micros-self._observed_time)/1e6
                age=(observed_at_micros-origin)/1e6
                if delta<0 or not math.isclose(raw[4],math.log1p(delta),rel_tol=2e-6,abs_tol=2e-6) or not math.isclose(raw[5],age,rel_tol=2e-6,abs_tol=1e-3):
                    raise ContractError('raw duration/age disagree with observed source timestamps')
        elif self._observed_time is not None:
            raise ContractError('source timestamps disappeared inside a validated stream')
        input_digest=digest_json(dict(schema='hepta.hcsn.research-input.v1',raw=raw,encoded_q24=list(values),
            normalization=self.normalization_digest,source_frontier=source_frontier,observed_at_micros=observed_at_micros))
        event=EventEnvelope(scope,self.binding,logical_sequence,monotonic_micros,deadline_micros,
                            source_frontier,input_digest,ndu_snapshot_digest)
        # Trial session preserves rollback if prediction fails after drive export.
        trial=copy.copy(self.session);trial.clock=copy.copy(self.session.clock)
        output=trial.forward(event,values,cell_ids)
        heads=output['heads'];representation=export_representation(heads['drive'],heads['prediction'])
        normalized_value=float(heads['value'][0])
        if not math.isfinite(normalized_value):raise ContractError('nonfinite value readout')
        value_supported=self.value_labels>0 and raw[7]==1 and raw[6] in (-1.,1.)
        value_usd=normalized_value*self.value_std+self.value_mean if value_supported else None
        if value_usd is not None and not math.isfinite(value_usd):raise ContractError('nonfinite inverse-normalized USD value')
        self.session=trial;self._observed_time=observed_at_micros;self._origin_observed_time=origin
        return dict(schema=SCHEMA,sequence=logical_sequence,generation=self.generation,
            weights_digest=self.binding.weights_digest,normalization_digest=self.normalization_digest,
            execution_profile_digest=self.profile_digest,source_frontier=source_frontier,
            input_digest=input_digest,observed_at_micros=observed_at_micros,
            source_timestamp_validated=observed_at_micros is not None,
            raw_drive=list(heads['drive']),raw_prediction=list(heads['prediction']),
            representation=asdict(representation),shared_features_q24=list(output['shared'].features_q24),
            shared_cell_count=len(output['shared'].cell_ids),
            value=dict(usd=value_usd,normalized=normalized_value if value_supported else None,
                units='USD',supported=value_supported,
                scope='historical IB PAPER selected-behavior terminal value; uncalibrated estimate',
                unavailable_reason=None if value_supported else 'no_observed_value_training_or_no_selected_behavior'),
            decision=dict(status='abstain',reason='action_and_uncertainty_heads_not_trained',
                action_proposal=None,uncertainty=None,confidence_ppm=None,calibration_status='unavailable'),
            encoding=encoding,model_latency_micros=output['model_latency_micros'],
            resident_bytes=None,transient_allocation_bytes=None,authority='advisory_only',native_owner_receipt=None)

    @torch.no_grad()
    def diagnostic_sequence(self,raw_events,*,chunk_size,scan_mode='parallel',q24_inputs=True):
        """Stateless alternate-profile measurement. Never imports its state to runtime."""
        raw=np.asarray(raw_events,dtype=np.float32)
        if raw.ndim!=2 or raw.shape[1]!=8 or len(raw)<1 or chunk_size<1:raise ContractError('invalid diagnostic sequence')
        parameter=next(self.model.parameters())
        if q24_inputs:
            normalized=np.asarray([self.encode(row)[0] for row in raw],dtype=np.float64)/Q24
        else:
            normalized=np.clip((raw.astype(np.float64)-self.mean)/self.std,-8,8).astype(np.float32)
        tensor=torch.as_tensor(normalized,device=parameter.device,dtype=parameter.dtype)[None]
        state=None;outputs={name:[] for name in HEADS}
        for start in range(0,len(raw),chunk_size):
            result=self.model(tensor[:,start:start+chunk_size],state=state,scan_mode=scan_mode)
            state=result['state']
            for name,value in result['heads'].items():outputs[name].append(value[0].float().cpu())
        combined={name:torch.cat(values).to(torch.float64).numpy() for name,values in outputs.items()}
        profile=execution_profile(self.model,chunk_size=chunk_size,scan_mode=scan_mode)
        if not q24_inputs:profile['input_profile']='training-raw-f32/train-f64-normalization/clamp8/f32/trained-dtype'
        return dict(profile=profile,profile_digest=digest_json(profile),heads=combined,
            final_state=[tuple(value.detach().float().cpu().numpy() for value in layer) for layer in state])
