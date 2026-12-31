"""One registered deterministic postencoder learning pilot, never run at import."""
import io,os,platform,sys,time
from pathlib import Path
from fractions import Fraction as F
import pc_contract as C
import pc_io as I

def run(source,writer):
 from pc_data import load
 originals,data,asset_before,spec=load(source,writer)
 import importlib.metadata
 metadata={k:importlib.metadata.version(k) for k in ('torch','numpy')}
 writer.json('ENVIRONMENT_METADATA.json',dict(python=platform.python_version(),packages=metadata,
  executable=sys.executable,physical_executable=str(Path(sys.executable).resolve()),model_calls=0))
 import numpy as np
 import torch
 observed=dict(python=platform.python_version(),torch=str(torch.__version__),numpy=str(np.__version__),byteorder=sys.byteorder,
  executable=sys.executable,physical_executable=str(Path(sys.executable).resolve()),model_calls=0)
 writer.json('ENVIRONMENT_OBSERVED.json',observed)
 for k,v in C.ENVIRONMENT.items():I.require(I.exact(observed[k],v),'Frozen runtime version/domain')
 torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True);torch.set_default_dtype(torch.float32)
 writer.json('ENVIRONMENT.json',dict(observed,torch_threads=torch.get_num_threads(),interop_threads=torch.get_num_interop_threads(),
  deterministic=torch.are_deterministic_algorithms_enabled(),device='cpu',dtype='float32',scan_mode='sequential'))
 runtime_paths={'python':str(Path(sys.executable).resolve()),'torch_init':str(Path(torch.__file__).resolve()),
  'numpy_init':str(Path(np.__file__).resolve()),'linear':str(Path(torch.nn.modules.linear.__file__).resolve()),'torch_C':str(Path(torch._C.__file__).resolve())}
 runtime_before={k:I.read(p,16<<20)[1] for k,p in runtime_paths.items()};writer.json('RUNTIME_BEFORE.json',runtime_before)
 repo=source/'frozen_repo';sys.path.insert(0,str(repo/C.FROZEN_NATURAL/'image_reconstruction'))
 import image_models as M
 I.require(Path(M.__file__).resolve()==repo/C.FROZEN_NATURAL/'image_reconstruction/image_models.py','Fixed original model source')
 I.require(Path(sys.modules['text_models'].__file__).resolve()==repo/C.FROZEN_NATURAL/'text_models.py','Fixed source loader')
 types=M.pinned_types(repo);models={};configs={}
 for name,kind in (('hcsn','hcsn_state'),('mlp','mlp')):
  config=I.parse(originals['public']['results/'+kind+'.config.json']);model=M.make_model(kind,types)
  I.require(I.exact(model.configuration,config['model']),'Whole original architecture')
  checkpoint=originals['private']['results/'+kind+'.pt']
  I.require(I.exact(I.pin(checkpoint),{k:config['checkpoint'][k] for k in ('bytes','sha256')}),'Exact trained checkpoint')
  model.load_state_dict(torch.load(io.BytesIO(checkpoint),map_location='cpu',weights_only=True),strict=True);model.eval()
  for p in model.parameters():p.requires_grad_(False);p.grad=None
  I.require(all(p.dtype==torch.float32 and p.device.type=='cpu' and bool(torch.isfinite(p).all()) for p in model.parameters()),'Finite CPU frozen original weights')
  models[name]=model;configs[name]=config
 from pc_model import ResidualState,Selector,frozen_hidden
 from pc_retained import Bundle,Meter
 from pc_training import warmup,fit_selector,own_policy,posthoc_test_audit,parameters,quality,wire
 refiner=ResidualState();head=Selector();meter=Meter();handles=[];stages=[]
 refiner.observer=meter.observe;head.observer=meter.observe
 for name,model in models.items():
  for path,module in model.named_modules():
   if isinstance(module,torch.nn.Linear):handles.append(module.register_forward_hook(meter.hook(name+'.'+path)))
 def stage(name,fn):
  before=dict(name=name,ordinal=len(stages),first_linear_call=len(meter.calls),start_wall_ns=time.monotonic_ns(),start_cpu_ns=time.process_time_ns())
  writer.json('events/'+str(len(stages)).zfill(2)+'_before.json',before)
  out=fn();record=dict(before,end_wall_ns=time.monotonic_ns(),end_cpu_ns=time.process_time_ns(),linear_calls=len(meter.calls)-before['first_linear_call'])
  writer.json('events/'+str(len(stages)).zfill(2)+'_after.json',record);stages.append(record);return out
 def frozen_weights(name):
  b=Bundle(writer,name,dict(stage='frozen_weights',model_order=['hcsn','mlp']))
  for label,model in models.items():
   for n,t in model.state_dict().items():b.add(label+'/'+n,t)
  return b.finish()
 def learnable(name):
  b=Bundle(writer,name,dict(stage='learnable_parameters',refiner_seed=C.SEED,original_models_trainable=False))
  parameters(b,'refiner',refiner);parameters(b,'selector',head);return b.finish()
 def cache(region):
  n=spec['regions'][region]['count'];images=torch.frombuffer(bytearray(data[region]['images_u8']),dtype=torch.uint8).reshape(n,28,28).float().div(255)
  meter.begin('cache/'+region);first=len(meter.calls)
  try:
   with torch.no_grad():z0,h0=frozen_hidden(models['hcsn'],images)
  finally:meter.end()
  I.require(not z0.requires_grad and not h0.requires_grad,'Frozen complete encoder state')
  b=Bundle(writer,'cache_'+region,dict(stage='complete_encoder',role=region,first_linear_call=first,linear_calls=len(meter.calls)-first,
   input=COST_INPUTS[region],full_rows=28,encoded_once=True))
  b.add('images',images);b.add('z0',z0);b.add('h0',h0);b.finish();return images,h0
 COST_INPUTS={k:spec['regions'][k]['images_u8'] for k in C.REGIONS}
 try:
  writer.json('MODELS.json',dict(configuration=configs,hcsn_type_loads=1,checkpoint_loads=2,original_model_instances=2,
   refiner_parameters=6240,selector_parameters=262,old_parameters_trainable=0,
   primary_selector_features='h0,h_t,t/2,(2-t)/2 only',class_labels_used=False,
   per_state_successor_law='Dirac; no conditional risk penalty',task_aggregation='uniform empirical mean, no batch variance risk substitution'))
  weights_before=frozen_weights('FROZEN_WEIGHTS_BEFORE');initial=learnable('PARAMETERS_INITIAL')
  images,h0=stage('encode_refiner_train',lambda:cache('refiner_train'))
  stage('forced_continuation_warmup',lambda:warmup(models['hcsn'],refiner,images,h0,writer,meter))
  del images,h0
  images,h0=stage('encode_selector_fit',lambda:cache('selector_fit'))
  stage('selector_teacher_and_fit',lambda:fit_selector(models['hcsn'],refiner,head,images,h0,writer,meter))
  del images,h0
  sealed=learnable('PARAMETERS_SEALED')
  seal=dict(raw=sealed['raw'],index=writer.files['PARAMETERS_SEALED.json'],all_parameters_frozen=True,pre_test=True)
  writer.json('PARAMETER_SEAL.json',seal)
  images,h0=stage('encode_selection_gate',lambda:cache('selection_gate'))
  gate=stage('gate_own_policy',lambda:own_policy(models['hcsn'],refiner,head,images,h0,'selection_gate',writer,meter,seal))
  candidate=sum(gate['values'],F(0))/16
  baseline=sum(gate['baseline'],F(0))/16-F(C.COST['base'],C.COST_DENOMINATOR)
  accept=candidate>baseline
  decision=dict(schema=C.SCHEMA+'.deployment-decision',candidate_own_mean=wire(candidate),stop_mean=wire(baseline),
   candidate_minus_stop=wire(candidate-baseline),accepted=accept,label='ACCEPT_FIXED_CALIBRATION' if accept else 'HOLD_STOP',
   chosen_policy='latent_selector' if accept else 'fixed_STOP',strict_gate=True,parameter_seal=seal,
   gate_role='selection_gate',test_not_encoded_yet=True,test_first_blind_claimed=False,generalization_claimed=False,
   all_unfavorable_results_preserved=True,per_state_risk_penalty=0)
  writer.json('DEPLOYMENT_DECISION.json',decision);del images,h0
  images,h0=stage('encode_diagnostic_test',lambda:cache('diagnostic_test'))
  own=stage('test_own_candidate',lambda:own_policy(models['hcsn'],refiner,head,images,h0,'diagnostic_test',writer,meter,seal))
  writer.json('TEST_OWN_CHOICES_SEALED.json',dict(rows=own['rows'],deployment_decision=writer.files['DEPLOYMENT_DECISION.json'],
   future_counterfactuals_not_computed_yet=True,selected_parameters=seal))
  audit=stage('paid_test_counterfactuals',lambda:posthoc_test_audit(models['hcsn'],refiner,images,h0,own,writer,meter))
  def baselines():
   meter.begin('mlp/diagnostic_test');first=len(meter.calls)
   try:
    with torch.no_grad():out=models['mlp'](images,trace=False)['reconstruction']
   finally:meter.end()
   zero=torch.zeros_like(images);half=torch.full_like(images,0.5)
   b=Bundle(writer,'test_baselines',dict(stage='baselines',first_linear_call=first,linear_calls=len(meter.calls)-first,
    labels=['MLP','ZERO','HALF'],all_costs_reported=True))
   for n,t in (('MLP',out),('ZERO',zero),('HALF',half)):b.add(n,t)
   b.finish();return {n:[wire(q) for q in quality(t,images)] for n,t in (('MLP',out),('ZERO',zero),('HALF',half))}
  baseline_values=stage('fixed_test_baselines',baselines)
  final=learnable('PARAMETERS_AFTER_TEST')
  I.require(I.exact(final['raw'],dict(sealed['raw'],path='PARAMETERS_AFTER_TEST.raw')),'All learned parameters frozen during gate/test')
  weights_after=frozen_weights('FROZEN_WEIGHTS_AFTER')
  I.require(I.exact(weights_after['raw'],dict(weights_before['raw'],path='FROZEN_WEIGHTS_AFTER.raw')),'Whole original encoder/decoder/MLP weights unchanged')
  writer.json('CALL_LEDGER.json',dict(calls=meter.calls,stages=stages,total_dense_forward_macs=sum(x['macs'] for x in meter.calls),
   total_linear_calls=len(meter.calls),full_encoder_calls=4,original_checkpoint_loads=2,backward_calls=32,
   warmup_backward_dense_mac_upper=127926272,selector_backward_dense_mac_upper=133120,
   backward_bound_is_not_measured_hook_count=True,nonlinear_and_serialization_cost_excluded=True))
  asset_after={k:I.read(d['path'],8<<20,{j:d[j] for j in ('bytes','sha256')})[1] for k,d in C.ARCHIVES.items()}
  I.require(I.exact(asset_before,asset_after),'Whole input generations unchanged');writer.json('ASSET_AFTER.json',asset_after)
  runtime_after={k:I.read(p,16<<20)[1] for k,p in runtime_paths.items()}
  I.require(I.exact(runtime_before,runtime_after),'Observed runtime files unchanged');writer.json('RUNTIME_AFTER.json',runtime_after)
  deployed=own['values'] if accept else [q-F(C.COST['base'],C.COST_DENOMINATOR) for q in own['baseline']]
  return dict(schema=C.SCHEMA+'.producer-result',observations_complete=True,actual_scope='finite deterministic postencoder learning pilot',
   warmup_updates=16,selector_updates=16,backward_calls=32,full_encoder_calls=4,request_counts=dict(zip(C.REGIONS,C.COUNTS)),
   learned_parameter_count=6502,original_parameters_changed=False,all_unaccepted_outputs_preserved=True,
   selection=decision,diagnostic_test=dict(candidate_own_net=[wire(q) for q in own['values']],
    deployed_net=[wire(q) for q in deployed],fixed_baseline_quality=baseline_values,
    forced_paths=audit,exposed_reused_test=True,first_blind_test=False),
   dense_forward_macs=sum(x['macs'] for x in meter.calls),linear_calls=len(meter.calls),
   ledger=writer.files['CALL_LEDGER.json'],parameter_seal=seal,
   claims={'new_refiner_and_head_training':True,'joint_encoder_training':False,'stochastic_conditional_NDU':False,
     'full_multimodal_generation':False,'generalization_proven':False,'global_neural_optimum':False},
   model_reexecution_by_future_saved_reader=False)
 finally:
  for handle in handles:handle.remove()
