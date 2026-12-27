"""Frozen-model scoring of prospective observation replay. No fitting or selection."""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import numpy as np

PROTOCOL_SHA='d644659cbff07546a43ee21eeebee605734f0810d0b58de89894be1551d1727f'
PHASE_HASHES={'common.py':'a16e1282c1747409203c6175a7a271df18e99ec6f90c9456a847842d2967591b','data.py':'6f5c32a76aca28e1986ef79fd9808a7487dd8a4acd5b82acf8dd2331ee2b15d5','fit.py':'18ea33b015c5155cde0376afa9376d90b867b3db85e152eecddeacc039ab4d67','phase.py':'0c8f7c11718db8ac06375ec466a2e2540521b1ecc0001a2d6f89556a8ff5bcc4'}
METRICS=('log_MSE','log_MAE','Brier','binary_log_loss_nats','request_group_mean_log_MSE','request_group_mean_Brier','raw_backtransformed_log_location_MAE_ms')

def sha_file(path):
 h=hashlib.sha256()
 with open(path,'rb') as f:
  for block in iter(lambda:f.read(8*1024*1024),b''):h.update(block)
 return h.hexdigest()

def checked_json(path,expected):
 if sha_file(path)!=expected:raise ValueError('JSON source digest mismatch')
 return json.loads(Path(path).read_text())

def group_mean(error,groups):
 unused,inv,count=np.unique(groups,return_inverse=True,return_counts=True)
 return float(np.mean(np.bincount(inv,weights=error)/count))

def score(duration,exit_nonzero,groups,pred):
 n=len(duration)
 if not n:return dict(status='unavailable_empty_cohort',rows=0,request_groups=0,metrics={key:None for key in METRICS})
 y=np.log1p(duration/1000.);err=np.asarray(pred['log_location'])-y;b=np.asarray(exit_nonzero,np.float64)
 probability=np.asarray(pred['nonzero_exit_probability']);p=np.clip(probability,1e-15,1-1e-15)
 if not np.isfinite(probability).all() or np.any((probability<0)|(probability>1)):raise ValueError('invalid probability')
 mse=err**2;br=(probability-b)**2
 values=dict(log_MSE=float(mse.mean()),log_MAE=float(np.abs(err).mean()),Brier=float(br.mean()),binary_log_loss_nats=float(np.mean(-(b*np.log(p)+(1-b)*np.log1p(-p)))),
  request_group_mean_log_MSE=group_mean(mse,groups),request_group_mean_Brier=group_mean(br,groups),raw_backtransformed_log_location_MAE_ms=float(np.mean(np.abs(np.asarray(pred['back_transformed_log_location_ms'])-duration))))
 if not all(np.isfinite(v) for v in values.values()):raise ValueError('nonfinite evaluation metric')
 return dict(status='scored',rows=n,request_groups=len(np.unique(groups)),qualified_nonzero_exits=int(b.sum()),metrics=values)

def load_replay(args,protocol):
 dataset=Path(args.dataset);manifest=checked_json(dataset.with_suffix('.manifest.json'),args.manifest_sha256)
 verification=checked_json(dataset.with_suffix('.verification.json'),args.verification_sha256)
 if sha_file(dataset)!=args.dataset_sha256 or manifest['dataset_sha256']!=args.dataset_sha256 or verification['dataset_sha256']!=args.dataset_sha256:raise ValueError('replay dataset binding changed')
 if manifest['protocol_sha256']!=PROTOCOL_SHA or not verification['verified'] or verification['old_worker_test_read']:raise ValueError('replay was not independently verified')
 freeze=checked_json(dataset.parent/'freeze_receipt.json',manifest['freeze_receipt_sha256'])
 summary=checked_json(Path(protocol['capture_dir'])/'summary.json',manifest['source_capture_summary_sha256'])
 if summary['observer_script_sha256']!=protocol['collector_sha256'] or summary['models_run'] or summary['actual_predictions_made'] or verification['models_run']:raise ValueError('capture was not the declared observation-only source')
 if manifest['weights_or_normalizers_fit'] or manifest['model_predictions_made']:raise ValueError('export unexpectedly fitted or predicted')
 if freeze['protocol_sha256']!=PROTOCOL_SHA or not freeze['cutoff_after_protocol_durable_write'] or freeze['observer_outcome_values_decoded_or_used']:raise ValueError('invalid prospective freeze')
 if summary['events_sha256']!=manifest['source_events_sha256'] or summary['gap_free_duration_complete']!=manifest['capture_gap_free_duration_complete']:raise ValueError('capture summary changed')
 if manifest['models_frozen_before_cutoff']!=protocol['models_frozen_before_cutoff'] or manifest['old_worker_test_arrays_or_labels_accessed']:raise ValueError('model/cohort binding changed')
 keys=('features_raw','feature_mask','duration_ms','log_duration','exit_nonzero','duration_mask','exit_nonzero_mask','primary_indices','new_group_indices','request_group_id','execution_id','input_valid','observer_candidate','measurement_mask','start_sequence','first_terminal_presence_sequence','label_sequence','start_observed_monotonic_ns','label_observed_monotonic_ns','historical_train_group_overlap','historical_development_group_overlap','prefreeze_observer_group_overlap','historical_train_or_development_execution_overlap','historical_test_overlap','disposition')
 with np.load(dataset,allow_pickle=False) as a:data={key:a[key].copy() for key in keys}
 n=len(data['duration_ms']);mask=data['duration_mask'];ids=data['primary_indices']
 if data['features_raw'].shape!=(n,16) or data['features_raw'].dtype!=np.float64 or data['feature_mask'].shape!=(n,16) or data['feature_mask'].dtype!=np.bool_ or mask.dtype!=np.bool_ or len(np.unique(data['execution_id']))!=n:raise ValueError('invalid raw schema or duplicate execution')
 if n!=manifest['rows'] or n!=verification['rows'] or len(ids)!=manifest['primary_labeled_executions'] or len(ids)!=verification['primary_labeled_executions']:raise ValueError('manifest row counts changed')
 if not np.array_equal(mask,data['exit_nonzero_mask']) or not np.array_equal(ids,np.flatnonzero(mask)):raise ValueError('primary masks differ from frozen protocol')
 novel=mask&~(data['historical_train_group_overlap']|data['historical_development_group_overlap']|data['prefreeze_observer_group_overlap'])
 if not np.array_equal(data['new_group_indices'],np.flatnonzero(novel)) or not np.all(data['historical_test_overlap']==-1):raise ValueError('new-group rule or old-test blindness changed')
 if np.any(data['start_sequence']<=freeze['observer_sequence_exclusive_cutoff']) or np.any(data['start_observed_monotonic_ns']<=freeze['freeze_monotonic_ns']):raise ValueError('prefreeze row present')
 if mask.any():
  if not summary['gap_free_duration_complete'] or not data['input_valid'][ids].all() or not data['measurement_mask'][ids].all() or not data['observer_candidate'][ids].all():raise ValueError('unqualified replay row')
  if data['historical_train_or_development_execution_overlap'][ids].any():raise ValueError('historical physical execution repeated')
  if np.any(data['start_sequence'][ids]>=data['first_terminal_presence_sequence'][ids]) or np.any(data['first_terminal_presence_sequence'][ids]>=data['label_sequence'][ids]) or np.any(data['label_observed_monotonic_ns'][ids]<data['start_observed_monotonic_ns'][ids]):raise ValueError('label availability order invalid')
  if not np.isfinite(data['duration_ms'][ids]).all() or np.any(data['duration_ms'][ids]<0) or not np.isin(data['exit_nonzero'][ids],[0,1]).all():raise ValueError('unknown label entered evaluation')
  if not np.allclose(data['log_duration'][ids],np.log1p(data['duration_ms'][ids]/1000.),rtol=0,atol=2e-15):raise ValueError('duration units changed')
  expected=np.ones((len(ids),16),bool);expected[:,8:12]=data['features_raw'][ids,12:16]==1
  if not np.array_equal(data['feature_mask'][ids],expected):raise ValueError('presence/mask mismatch')
 return data,manifest,verification,freeze

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ('dataset','dataset-sha256','manifest-sha256','verification-sha256','protocol','phase-source','model-source','output'):p.add_argument('--'+name,required=True)
 p.add_argument('--device',default='cuda');args=p.parse_args();started=time.perf_counter();out=Path(args.output)
 if (out/'report.json').exists() or (out/'predictions.npz').exists():raise FileExistsError('evaluation output already exists')
 protocol=checked_json(args.protocol,PROTOCOL_SHA)
 for name,expected in PHASE_HASHES.items():
  if sha_file(Path(args.phase_source)/name)!=expected:raise ValueError('frozen worker source changed')
 sys.path.insert(0,str(Path(args.phase_source).resolve()))
 import torch
 from common import checkpoint,json_digest,normalize,write_json
 from fit import infer
 from phase import WorkerCostRuntime
 torch.set_num_threads(2);models=protocol['models_frozen_before_cutoff']
 for binding in models.values():
  if sha_file(binding['path'])!=binding['sha256']:raise ValueError('frozen model, head or normalization changed')
 plan=checked_json(models['normalization_plan']['path'],models['normalization_plan']['sha256']);norm=plan['final']['normalization']
 selection=checked_json(models['metadata_selection']['path'],models['metadata_selection']['sha256'])
 if plan['sources']!=PHASE_HASHES or selection['phase_sources']!=PHASE_HASHES or selection['plan_sha256']!=models['normalization_plan']['sha256']:raise ValueError('normalization/selection source changed')
 with np.load(models['metadata_head']['path'],allow_pickle=False) as a:
  if str(a['selection_sha256'])!=models['metadata_selection']['sha256']:raise ValueError('baseline patch changed')
  patch={key:a[key].copy() for key in ('cost_weight','cost_bias','exit_weight','exit_bias')}
 for key,shape in [('cost_weight',(1,16)),('cost_bias',(1,)),('exit_weight',(2,16)),('exit_bias',(2,))]:
  if patch[key].shape!=shape or patch[key].dtype!=np.float32 or not np.isfinite(patch[key]).all():raise ValueError('invalid baseline head')
 artifact=checkpoint(models['worker100M']['path'],models['worker100M']['sha256']);required_profile=artifact['collector_profile']
 if json_digest(artifact['normalization'])!=json_digest(norm) or artifact['phase_sources']!=PHASE_HASHES:raise ValueError('worker normalization/source mismatch')
 del artifact
 data,manifest,verification,freeze=load_replay(args,protocol);ids=data['primary_indices'];raw=data['features_raw'][ids]
 model_pred={};baseline_pred={};clipping={'rows':0,'components':0};profile=None;worker_forwards=0;baseline_inputs=0
 keys=('log_location','back_transformed_log_location_ms','nonzero_exit_probability')
 if len(ids):
  features,q,clipping=normalize(raw,norm)
  unused,first,inv=np.unique(q,axis=0,return_index=True,return_inverse=True);worker_forwards=len(first)
  runtime=WorkerCostRuntime(models['worker100M']['path'],models['worker100M']['sha256'],args.model_source,args.device)
  if runtime.profile!=required_profile:raise ValueError('future replay requires the already-qualified numerical profile')
  if sum(p.numel() for p in runtime.model.parameters())!=100782083:raise ValueError('wrong worker model size')
  actual=runtime.predict(raw[first]);runtime.check();profile=runtime.profile
  model_pred={key:actual['decoded'][key][inv] for key in keys}
  unique,inv=np.unique(features,axis=0,return_inverse=True);baseline_inputs=len(unique);base=infer(unique,patch)
  baseline_pred={key:base[key][inv] for key in keys}
 else:
  model_pred={key:np.empty(0,np.float64) for key in keys};baseline_pred={key:np.empty(0,np.float64) for key in keys}
 cohorts={}
 for name,index_key in [('primary_all_future','primary_indices'),('secondary_new_group_relative_to_checked_history','new_group_indices')]:
  positions=np.flatnonzero(np.isin(ids,data[index_key]));selected_ids=ids[positions];paired={}
  for model_name,pred in [('worker100M',model_pred),('metadata',baseline_pred)]:
   paired[model_name]=score(data['duration_ms'][selected_ids],data['exit_nonzero'][selected_ids],data['request_group_id'][selected_ids],{key:value[positions] for key,value in pred.items()})
  paired['worker_minus_metadata']={key:(paired['worker100M']['metrics'][key]-paired['metadata']['metrics'][key]) if len(positions) else None for key in METRICS}
  cohorts[name]=paired
 for binding in models.values():
  if sha_file(binding['path'])!=binding['sha256']:raise ValueError('frozen artifact changed during evaluation')
 out.mkdir(parents=True,exist_ok=True);arrays={'primary_indices':ids,'dataset_sha256':np.asarray(args.dataset_sha256)}
 arrays.update({'worker_'+key:value for key,value in model_pred.items()});arrays.update({'metadata_'+key:value for key,value in baseline_pred.items()})
 predictions=out/'predictions.npz'
 with predictions.open('xb') as f:np.savez_compressed(f,**arrays);f.flush();os.fsync(f.fileno())
 report=dict(schema='hepta.worker.frozen-model-prospective-replay-evaluation.v1',evaluator_sha256=sha_file(__file__),protocol_sha256=PROTOCOL_SHA,
  dataset_sha256=args.dataset_sha256,dataset_manifest_sha256=args.manifest_sha256,dataset_verification_sha256=args.verification_sha256,
  freeze_receipt_sha256=manifest['freeze_receipt_sha256'],models=models,phase_source_hashes=PHASE_HASHES,normalization_digest=json_digest(norm),
  source_capture_complete=manifest['capture_gap_free_duration_complete'],rows_total=len(data['duration_ms']),primary_rows=len(ids),
  dispositions=dict(collections.Counter(str(v.decode()) for v in data['disposition'])),cohorts=cohorts,input_clipping=clipping,
  unique_worker_forward_inputs=worker_forwards,unique_metadata_readout_inputs=baseline_inputs,runtime_profile=profile,required_profile=required_profile,
  old_worker_test_arrays_or_labels_read=False,new_weights_fit=False,normalization_refit=False,threshold_or_checkpoint_selection=False,
  online_prediction=False,prelaunch_decision=False,evaluation_kind='offline prospective observation replay',calibration_claim=False,
  semantic_task_success_or_utility_claim=False,source_population='qualified uncensored complete durable process exit; pending and censored outcomes excluded',
  predictions_sha256=sha_file(predictions),elapsed_seconds=time.perf_counter()-started)
 write_json(out/'report.json',report)
 # Future performance values stay out of ongoing scale-training conversations.
 print(json.dumps({'event':'frozen_prospective_evaluation_written','report_path':str(out/'report.json'),'report_sha256':sha_file(out/'report.json'),'metrics_in_stdout':False,'models_or_normalization_fitted':False}),flush=True)

if __name__=='__main__':main()
