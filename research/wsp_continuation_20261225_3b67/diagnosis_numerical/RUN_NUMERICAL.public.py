"""Nine published checkpoints: frozen proposals, sealed validation, then test."""
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
import hashlib, json, os, platform, resource, shutil, signal, sys, time, traceback

ROOT=Path('TASK_ROOT')
UP=ROOT/'input_transfer_v1/upstream'; OVERLAY=ROOT/'overlay'
PROTOCOL_PATH=Path(sys.argv[1]); PROTOCOL_RAW=PROTOCOL_PATH.read_bytes()
PROTOCOL_SHA256=hashlib.sha256(PROTOCOL_RAW).hexdigest(); P=json.loads(PROTOCOL_RAW)
OUT=ROOT/P['output_directory']
assert OUT.parent==ROOT and OUT.name=='numerical_q1'
OUT.mkdir(mode=0o700,exist_ok=False)
for folder in ['histories','selections','test','tmp']:(OUT/folder).mkdir(mode=0o700)
os.environ['TMPDIR']=str(OUT/'tmp')
os.environ['OMP_NUM_THREADS']='2'; os.environ['MKL_NUM_THREADS']='2'
os.environ['OPENBLAS_NUM_THREADS']='1'; os.environ['NUMEXPR_NUM_THREADS']='1'
START,CPU=time.monotonic(),time.process_time()
resource.setrlimit(resource.RLIMIT_CPU,tuple(P['limits']['cpu_seconds']))
resource.setrlimit(resource.RLIMIT_FSIZE,(P['limits']['file_bytes'],)*2)
COUNTS,PHASE_COUNTS,TIMES=Counter(),{},[]
PHASE,SEALED='initialization',False
ORIGINAL_LINEAR=ORIGINAL_BACKWARD=None
REPORT=dict(schema='hepta.diagnosis-nine-source-numerical.v1',status='running',
 scientific_scope='published-source reproduction, not a fresh holdout or a new GPT editor run',
 cases=[],candidate_selections=[],test_rows=[],counts={},protocol_path=str(PROTOCOL_PATH),
 owned_HIA_calls=0,broker_calls=0,deployment_adoptions=0,new_source_training_steps=0,
 live_trader_checkpoint_mutations=0)

def sha(path):
 h=hashlib.sha256()
 with Path(path).open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()

def save(path,value):
 path=Path(path);b=(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
 tmp=path.with_name(path.name+'.writing');assert not tmp.exists()
 with tmp.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 tmp.replace(path)
 return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())

def save_tensors(path,value):
 path=Path(path);assert not path.exists()
 with path.open('xb') as f:torch.save(value,f);f.flush();os.fsync(f.fileno())
 return dict(bytes=path.stat().st_size,sha256=sha(path))

def append_record(path,value):
 b=(json.dumps(value,sort_keys=True,allow_nan=False)+'\n').encode()
 with Path(path).open('ab') as f:f.write(b);f.flush();os.fsync(f.fileno())

def save_generated(case_id,name,grid):
 payload=[dict(id=q.id,weight=q.weight,metadata=q.metadata) for q in grid]
 return save_tensors(OUT/'histories'/(case_id+'_generated_'+name+'.pt'),payload)

def snapshot_report():
 REPORT['counts']=dict(COUNTS)
 REPORT['phase_counts']={k:dict(v) for k,v in PHASE_COUNTS.items()}
 REPORT['timings'],REPORT['selection_sealed']=TIMES,SEALED
 REPORT['wall_seconds'],REPORT['cpu_seconds']=time.monotonic()-START,time.process_time()-CPU
 REPORT['max_rss_KiB']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
 save(OUT/'RESULT.json',REPORT)

def check_budget():
 assert shutil.disk_usage(ROOT).free>=P['limits']['home_reserve_bytes'],'home reserve'
 if time.monotonic()-START>P['limits']['wall_seconds']:raise TimeoutError('numerical wall deadline')

def timed_out(signum,frame):
 REPORT['timeout_signal']=signum
 raise TimeoutError('numerical signal '+str(signum))
signal.signal(signal.SIGALRM,timed_out);signal.signal(signal.SIGXCPU,timed_out)
signal.alarm(P['limits']['wall_seconds'])

@contextmanager
def phase(name):
 global PHASE
 check_budget();prev,PHASE=PHASE,name
 PHASE_COUNTS.setdefault(name,Counter());t,c,complete=time.monotonic(),time.process_time(),False
 try:
  yield
  complete=True
 finally:
  TIMES.append(dict(phase=name,wall_seconds=time.monotonic()-t,cpu_seconds=time.process_time()-c,completed=complete))
  PHASE=prev

def bump(key,n=1):
 COUNTS[key]+=n;PHASE_COUNTS.setdefault(PHASE,Counter())[key]+=n

def counted_linear(inputs,weight,bias=None):
 if '/test_' in PHASE:assert SEALED,'test calls before selection seal'
 shape=tuple(weight.shape)
 category='feature' if shape==(32,784) else 'head' if shape==(10,32) else 'other'
 bump('linear_calls');bump(category+'_linear_calls');bump(category+'_examples',inputs.numel()//inputs.shape[-1])
 return ORIGINAL_LINEAR(inputs,weight,bias)

def counted_backward(tensor,*args,**kwargs):
 assert PHASE.endswith('/adam_generate'),'backward outside fixed Adam arm'
 bump('backward_steps');return ORIGINAL_BACKWARD(tensor,*args,**kwargs)

def verify_inputs():
 assert sha(PROTOCOL_PATH)==REPORT['protocol_sha256']
 assert sha(__file__)==P['source']['sha256'] and Path(__file__).stat().st_size==P['source']['bytes']
 for root,field in [(UP,'upstream_files'),(ROOT,'prepared_files')]:
  for name,pin in P[field].items():
   q=root/name;assert q.is_file() and not q.is_symlink()
   assert q.stat().st_size==pin['bytes'] and sha(q)==pin['sha256'],name

def tensor_hash(t):return hashlib.sha256(t.detach().cpu().contiguous().numpy().tobytes()).hexdigest()
def state_signature(state):
 return {k:dict(shape=list(v.shape),dtype=str(v.dtype),sha256=tensor_hash(v)) for k,v in sorted(state.items())}

def validate_state(state):
 expected={'features.1.weight':(32,784),'features.1.bias':(32,),'classifier.weight':(10,32),'classifier.bias':(10,)}
 assert set(state)==set(expected)
 for k,shape in expected.items():
  assert tuple(state[k].shape)==shape and state[k].dtype==torch.float32
  assert state[k].device.type=='cpu' and bool(state[k].isfinite().all())

def load_source(case):
 q=UP/case['source'];assert sha(q)==case['source_sha256']
 state=torch.load(q,map_location='cpu',weights_only=True)
 bump('source_checkpoint_deserializations');validate_state(state)
 model=MLP32().cpu().eval();model.load_state_dict(state,strict=True)
 return state,model

def metric_record(predictions,labels):
 rec=num.metrics(predictions,labels)
 matrix=torch.bincount(labels*10+predictions,minlength=100).reshape(10,10)
 assert np.isfinite(rec).all()
 return dict(recall=rec.tolist(),balanced_accuracy=float(rec.mean()),correct=int(matrix.trace()),
             total=int(matrix.sum()),confusion_matrix=matrix.tolist())

def head_predict(H,W,b):
 with torch.no_grad():
  z=F.linear(H,W,b);assert bool(z.isfinite().all());return z.argmax(1)

def prepare_training_data():
 output={}
 for ds,cls,folder in [('MNIST',MNIST,'harness_private'),('Fashion-MNIST',FashionMNIST,'fashion_panel/private')]:
  with phase('data/'+ds+'/training_splits'):
   cfg=json.loads((UP/folder/'manifest.json').read_bytes());data=cls(ROOT/P['dataset_roots'][ds],train=True,download=False)
   repair=data_for(cfg['repair_indices'],data);validation=data_for(cfg['validation_indices'],data)
   with np.load(ROOT/P['repair_paths'][ds],allow_pickle=False) as a:
    assert set(a.files)=={'inputs','labels'}
    assert a['inputs'].dtype==np.float32 and a['labels'].dtype==np.int64
    assert repair[0].dtype==torch.float32 and repair[1].dtype==torch.int64
    assert np.array_equal(repair[0].numpy(),a['inputs']) and np.array_equal(repair[1].numpy(),a['labels'])
   for key,tensor in [('inputs',repair[0]),('labels',repair[1])]:
    pin=DATA_MANIFEST['datasets'][ds][key+'_raw_identity']
    assert tensor.numel()*tensor.element_size()==pin['bytes'] and tensor_hash(tensor)==pin['sha256']
   assert repair[1].bincount().tolist()==[20]*10
   REPORT.setdefault('data_preflight',[]).append(dict(dataset=ds,original_data_for_array_equal=True,
    repair_inputs_sha256=tensor_hash(repair[0]),repair_labels_sha256=tensor_hash(repair[1]),
    repair_examples=len(repair[1]),validation_examples=len(validation[1])))
   output[ds]=(repair,validation);del data
 return output

def assemble_menus(case_id,state,x,H,y,logits,diagnosed):
 settings=CFG['settings'];strength=settings['strengths'];order=settings['direction_order']
 with phase(case_id+'/analytical_shared_generate'):
  dirs,ridge=m.directions(state,x,y,diagnosed,CFG['historical_analytical'])
 with phase(case_id+'/analytical_assemble'):
  local=list(m.analytical_grid(state,dirs['localized'],strength,order,diagnosed))
  all_rows=list(m.analytical_grid(state,dirs['all'],strength,order,None));wrong=(diagnosed+1)%10
  wrong_rows=list(m.analytical_grid(state,dirs['all'],strength,order,wrong))
  full_local=[q for q in local if q.metadata['alpha']==1.]
  full_all=[q for q in all_rows if q.metadata['alpha']==1.]
  save_generated(case_id,'analytical_local',local)
  save_generated(case_id,'analytical_all',all_rows)
  save_generated(case_id,'analytical_wrong_row',wrong_rows)
 with phase(case_id+'/qp_generate'):
  constrained,audit,direction=m.constrained_grid(state,H,y,logits,diagnosed,
   CFG['historical_analytical']['margin'],settings['constraint'],strength)
 save(OUT/'histories'/(case_id+'_qp.json'),audit)
 save_generated(case_id,'qp',constrained)
 if direction is not None:
  np.save(OUT/'histories'/(case_id+'_qp_direction_f64.npy'),direction.numpy(),allow_pickle=False)
 adam=[];before=COUNTS['backward_steps']
 with phase(case_id+'/adam_generate'):
  for q in m.adam(state,H,y,diagnosed,settings['adam']):
   bump('adam_epoch_outputs')
   if q.metadata['epoch'] in settings['adam']['candidate_epochs']:
    adam.append(q);save_generated(case_id,'adam_'+q.id,[q])
   if q.metadata['epoch']%100==0:
    check_budget()
    print(json.dumps(dict(stage='adam_progress',case=case_id,epoch=q.metadata['epoch'])),flush=True)
 expected=settings['adam']['epochs']*((len(y)+settings['adam']['batch_size']-1)//settings['adam']['batch_size'])
 assert COUNTS['backward_steps']-before==expected==4000
 menus=[('analytical_local_full',full_local,diagnosed,'analytical',False),
  ('analytical_local_damped',local,diagnosed,'analytical',False),
  ('analytical_all_full',full_all,None,'analytical',False),
  ('analytical_all_damped',all_rows,None,'analytical',False),
  ('analytical_wrong_row_damped',wrong_rows,wrong,'analytical',False),
  ('qp_full',[q for q in constrained if q.metadata['alpha']==1.],diagnosed,'qp',True),
  ('qp_damped',constrained,diagnosed,'qp',True),
  ('adam_single_row',adam,diagnosed,'adam',False)]
 assert [(name,len(grid)) for name,grid,*_ in menus]==[(x['name'],x['candidates']) for x in P['menus']]
 return menus,dict(ridge=ridge,wrong_row=wrong,qp_audit=audit)

def select_case(case,data):
 case_id=case['id'];(x,y),(vx,vy)=data
 with phase(case_id+'/load_and_features'):
  state,model=load_source(case);signature=state_signature(state);W,b=state[m.WEIGHT],state[m.BIAS]
  H,V=num.hidden(model.features,x),num.hidden(model.features,vx)
 with phase(case_id+'/source_repair_validation'):
  diagnosed,logits,original_m=m.diagnose(H,y,state)
  rp,vp=logits.argmax(1),head_predict(V,W,b)
  source_r,source_v=metric_record(rp,y),metric_record(vp,vy)
  assert diagnosed==min(range(10),key=source_r['recall'].__getitem__)
  assert original_m['recall']==source_r['recall']
 menus,fit_audit=assemble_menus(case_id,state,x,H,y,logits,diagnosed)
 history=dict(case=case,source_tensors=signature,diagnosed=diagnosed,source_repair=source_r,
              source_validation=source_v,fit_audit=fit_audit,menus=[],unique_candidates={})
 cache,weights={},{}
 prediction_arrays={'repair_labels':y.numpy(),'validation_labels':vy.numpy(),
                    'source_repair':rp.numpy(),'source_validation':vp.numpy()}
 choices=[];sv=np.array(source_v['recall'])
 for name,grid,row,generation,require_constraints in menus:
  menu=dict(name=name,generation_component=generation,editable_row=row,
   editable_scalar_count=320 if row is None else 32,candidate_count=len(grid),
   source_plus_candidate_validation_budget=1+len(grid),entries=[])
  assert 1+len(grid)<=CFG['settings']['validation_budget'];eligible=[]
  with phase(case_id+'/validate/'+name):
   for order,q in enumerate(grid):
    item=dict(id=q.id,order=order,metadata=q.metadata,status='invalid',admissible=False)
    menu['entries'].append(item)
    if q.weight is None:
     item['reason']='upstream proposal unavailable';continue
    assert m.valid_weight(state,q.weight,row),'permission or nonfinite proposal'
    key=num.fingerprint(q.weight,b);item['digest']=key
    if key not in cache:
     t,c=time.monotonic(),time.process_time()
     candidate_r,candidate_v=head_predict(H,q.weight,b),head_predict(V,q.weight,b)
     rec_r,rec_v=metric_record(candidate_r,y),metric_record(candidate_v,vy)
     norm=float(torch.cat([(W-q.weight).double().flatten(),(b-b).double()]).norm())
     obj=dict(digest=key,norm=norm,repair=rec_r,validation=rec_v,
              lost_repair=int(((rp==y)&(candidate_r!=y)).sum()),
              evaluation_seconds=time.monotonic()-t,evaluation_cpu_seconds=time.process_time()-c)
     cache[key]=obj;weights[key]=q.weight.detach().clone()
     prediction_arrays[key+'_repair']=candidate_r.numpy()
     prediction_arrays[key+'_validation']=candidate_v.numpy()
     bump('unique_candidates_evaluated')
     append_record(OUT/'histories'/(case_id+'_candidate_metrics.jsonl'),obj)
    else:bump('candidate_metric_cache_hits')
    obj=cache[key];constraint_pass=not require_constraints or bool(q.metadata['constraints_valid'])
    good=bool(obj['norm']>0 and constraint_pass and num.rank_pass(sv,np.array(obj['validation']['recall']),0))
    item.update(status='evaluated',admissible=good,constraints_pass=constraint_pass,zero_update=obj['norm']==0)
    if good:
     rank=(round(float(np.mean(obj['validation']['recall'])),14),-obj['norm'],-order)
     eligible.append((rank,key,q.id))
   best=max(eligible,key=lambda z:z[0]) if eligible else None
   chosen,tag=(best[1],best[2]) if best else ('source','source_fallback')
   choice=dict(case=case_id,method=name,selected=chosen,tag=tag,accepted=best is not None,
    selected_by='validation_only',candidate_count=len(grid),editable_row=row,
    validation_budget=1+len(grid),
    val_gain_pp=100*float(np.mean(np.array(cache[chosen]['validation']['recall'])-sv)) if best else 0.)
   choices.append(choice);menu['choice']=choice
   append_record(OUT/'histories'/(case_id+'_menu_choices.jsonl'),menu)
  history['menus'].append(menu)
 history['unique_candidates']=cache
 assert state_signature(state)==signature and sha(UP/case['source'])==case['source_sha256']
 with phase(case_id+'/serialize_selection'):
  np.savez(OUT/'histories'/(case_id+'_predictions.npz'),**prediction_arrays)
  tensor_path=OUT/'histories'/(case_id+'_candidate_weights.pt')
  save_tensors(tensor_path,dict(source_sha256=case['source_sha256'],bias=b,weights=weights))
  roundtrip=torch.load(tensor_path,map_location='cpu',weights_only=True)
  bump('candidate_container_deserializations')
  assert roundtrip['source_sha256']==case['source_sha256']
  assert m.byte_equal(roundtrip['bias'],b) and set(roundtrip['weights'])==set(weights)
  for key,value in roundtrip['weights'].items():
   assert num.fingerprint(value,b)==key and m.byte_equal(value,weights[key])
  selection_paths={}
  for key in sorted({c['selected'] for c in choices}-{'source'}):
   modified={k:v.clone() for k,v in state.items()}
   modified[m.WEIGHT]=roundtrip['weights'][key].clone()
   for k in state:
    if k!=m.WEIGHT:assert m.byte_equal(state[k],modified[k])
   target=OUT/'selections'/(case_id+'_'+key+'.pt');save_tensors(target,modified)
   selection_paths[key]=dict(path=str(target.relative_to(OUT)),bytes=target.stat().st_size,sha256=sha(target))
  history['selection_checkpoints']=selection_paths
  history['all_candidate_container']=dict(bytes=tensor_path.stat().st_size,sha256=sha(tensor_path))
  save(OUT/'histories'/(case_id+'.json'),history)
 REPORT['cases'].append(dict(id=case_id,source_sha256=case['source_sha256'],diagnosed=diagnosed,
  target_annotation=case['target'],unique_candidates=len(cache),choices=len(choices),source_tensors_unchanged=True))
 REPORT['candidate_selections'].extend(choices);snapshot_report()
 print(json.dumps(dict(stage='case_selected',case=case_id,diagnosed=diagnosed,selections=len(choices))),flush=True)
 return history

def seal_selections():
 global SEALED
 verify_inputs()
 paths=sorted((OUT/'histories').iterdir())+sorted((OUT/'selections').iterdir())
 seal={str(q.relative_to(OUT)):dict(bytes=q.stat().st_size,sha256=sha(q)) for q in paths}
 assert not (OUT/'selection_seal.json').exists()
 REPORT['selection_seal']=save(OUT/'selection_seal.json',dict(protocol_sha256=REPORT['protocol_sha256'],
  all_nine_sources_selected=True,test_prediction_calls_before_seal=0,files=seal))
 SEALED=True;assert COUNTS.get('test_prediction_calls',0)==0
 return seal

def verify_seal(seal):
 assert SEALED and sha(OUT/'selection_seal.json')==REPORT['selection_seal']['sha256']
 for name,pin in seal.items():
  q=OUT/name;assert q.stat().st_size==pin['bytes'] and sha(q)==pin['sha256']

def score_tests(histories,seal):
 assert SEALED
 for ds,cls in [('MNIST',MNIST),('Fashion-MNIST',FashionMNIST)]:
  with phase(ds+'/test_data'):
   data=cls(ROOT/P['dataset_roots'][ds],train=False,download=False);x,y=data_for(range(len(data)),data)
   assert len(y)==10000;del data
  for hist in histories:
   case=hist['case']
   if case['dataset']!=ds:continue
   case_id=case['id'];verify_seal(seal)
   with phase(case_id+'/test_source'):
    state,model=load_source(case);assert state_signature(state)==hist['source_tensors']
    H=num.hidden(model.features,x);pred=head_predict(H,state[m.WEIGHT],state[m.BIAS])
    bump('test_prediction_calls');source_metric=metric_record(pred,y)
   metrics={'source':source_metric};arrays={'labels':y.numpy(),'source':pred.numpy()}
   with phase(case_id+'/test_selected'):
    for key,record in hist['selection_checkpoints'].items():
     q=OUT/record['path'];assert sha(q)==record['sha256']
     modified=torch.load(q,map_location='cpu',weights_only=True)
     bump('selected_checkpoint_deserializations');validate_state(modified)
     for k in state:
      if k!=m.WEIGHT:assert m.byte_equal(state[k],modified[k])
     assert num.fingerprint(modified[m.WEIGHT],modified[m.BIAS])==key
     changed_pred=head_predict(H,modified[m.WEIGHT],modified[m.BIAS]);bump('test_prediction_calls')
     metrics[key]=metric_record(changed_pred,y);arrays[key]=changed_pred.numpy()
   rows=[];source_rec=np.array(source_metric['recall'])
   for menu in hist['menus']:
    choice=menu['choice'];selected_metric=metrics[choice['selected']]
    rec=np.array(selected_metric['recall']);diff=100*(rec-source_rec)
    rows.append(dict(**choice,dataset=case['dataset'],seed=case['seed'],
     target_annotation=case['target'],diagnosed=hist['diagnosed'],source_sha256=case['source_sha256'],
     source_test=source_metric,selected_test=selected_metric,deployed_test_gain_pp=float(diff.mean()),
     deployed_worst_loss_pp=float(-diff.min()),deployed_target_recall_gain_pp=float(diff[case['target']]),
     heldout_gate=bool(choice['accepted'] and num.rank_pass(source_rec,rec))))
   np.savez(OUT/'test'/(case_id+'_predictions.npz'),**arrays)
   save(OUT/'test'/(case_id+'.json'),dict(case=case,metrics=metrics,rows=rows))
   REPORT['test_rows'].extend(rows);snapshot_report()
   print(json.dumps(dict(stage='case_test_scored',case=case_id,unique_edited_checkpoints=len(metrics)-1)),flush=True)
   del H,model,state
  del x,y

try:
 check_budget();REPORT['protocol_sha256']=PROTOCOL_SHA256;verify_inputs()
 assert P['schema']=='hepta.diagnosis-nine-source-protocol.v1' and P['status']=='frozen'
 data_receipt=json.loads((ROOT/P['data_result']).read_bytes())
 DATA_MANIFEST=json.loads((ROOT/P['data_manifest']).read_bytes())
 assert P['data_reference_mode']=='semantic_reconstruction_historical_npz_missing'
 assert data_receipt['status']=='prepared_semantically_reference_archive_missing'
 assert DATA_MANIFEST['status']=='prepared_semantically_reference_archive_missing'
 assert P['dataset_roots']==DATA_MANIFEST['dataset_roots'] and P['repair_paths']==DATA_MANIFEST['repair_paths']
 REPORT['historical_npz_reference_missing']=True
 REPORT['data_reference_mode']=P['data_reference_mode']
 sys.path[:0]=[str(OVERLAY),str(UP)]
 import numpy as np
 import scipy
 import torch
 import torchvision
 from torch.nn import functional as F
 from torchvision.datasets import MNIST,FashionMNIST
 from review_followup import methods as m
 from submission_analysis import numerics as num
 from confirmatory.prepare import data_for
 from train_small_models import MLP32
 assert torch.__version__=='2.8.0+cpu' and np.__version__=='1.26.4'
 assert scipy.__version__=='1.15.3' and torchvision.__version__=='0.23.0+cpu'
 for module in (torch,np,scipy,torchvision):assert Path(module.__file__).resolve().is_relative_to(OVERLAY.resolve())
 for module in (m,num):assert Path(module.__file__).resolve().is_relative_to(UP.resolve())
 torch.set_num_threads(2);torch.set_num_interop_threads(1);torch.manual_seed(42);np.random.seed(42)
 CFG=json.loads((UP/'review_followup/manifest.json').read_bytes())
 assert CFG['cases']==P['cases'] and CFG['settings']==P['upstream_settings']
 assert CFG['historical_analytical']==P['historical_analytical'] and len(CFG['cases'])==9
 REPORT['environment']=dict(python=platform.python_version(),torch=torch.__version__,numpy=np.__version__,
  scipy=scipy.__version__,torchvision=torchvision.__version__,torch_threads=2,torch_interop_threads=1,
  cpu_limit=resource.getrlimit(resource.RLIMIT_CPU),file_limit=resource.getrlimit(resource.RLIMIT_FSIZE),
  affinity=sorted(os.sched_getaffinity(0)),
  torch_path=torch.__file__,numpy_path=np.__file__,scipy_path=scipy.__file__,torchvision_path=torchvision.__file__)
 ORIGINAL_LINEAR,ORIGINAL_BACKWARD=F.linear,torch.Tensor.backward
 F.linear,torch.Tensor.backward=counted_linear,counted_backward
 training_data=prepare_training_data();histories=[]
 for case in P['cases']:histories.append(select_case(case,training_data[case['dataset']]))
 assert COUNTS['backward_steps']==36000 and COUNTS['adam_epoch_outputs']==9000
 assert len(REPORT['candidate_selections'])==72
 seal=seal_selections();score_tests(histories,seal);verify_inputs();verify_seal(seal)
 assert len(REPORT['test_rows'])==72 and COUNTS['source_checkpoint_deserializations']==18
 REPORT['summary']=[]
 for menu in P['menus']:
  rows=[r for r in REPORT['test_rows'] if r['method']==menu['name']];assert len(rows)==9
  REPORT['summary'].append(dict(method=menu['name'],cases=9,
   validation_acceptances=sum(r['accepted'] for r in rows),heldout_gate_successes=sum(r['heldout_gate'] for r in rows),
   mean_test_gain_pp=sum(r['deployed_test_gain_pp'] for r in rows)/9,
   mean_worst_loss_pp=sum(r['deployed_worst_loss_pp'] for r in rows)/9))
 REPORT.update(status='completed',original_inputs_unchanged=True,
  all_selected_checkpoints_deserialized_and_verified=True,test_after_all_selections_sealed=True)
except BaseException as exc:
 REPORT.update(status='failed',error_type=type(exc).__name__,error=str(exc),traceback=traceback.format_exc())
 raise
finally:
 signal.alarm(0)
 if ORIGINAL_LINEAR is not None:F.linear=ORIGINAL_LINEAR;torch.Tensor.backward=ORIGINAL_BACKWARD
 snapshot_report()
 print(json.dumps(dict(stage='numerical_terminal',status=REPORT['status'],wall_seconds=REPORT['wall_seconds'],counts=dict(COUNTS))),flush=True)
