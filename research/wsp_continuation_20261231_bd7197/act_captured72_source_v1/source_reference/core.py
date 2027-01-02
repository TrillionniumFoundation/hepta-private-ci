"""Exploratory cached scorer3 comparison. Importing this module runs no experiment."""
from pathlib import Path
import ast,copy,hashlib,importlib.util,json,math,os,struct,sys,time,types

A_NAME='model.scorer.3.A'
B_NAME='model.scorer.3.B'
FACTOR_NAMES=('model.scorer.1.A','model.scorer.1.B',A_NAME,B_NAME,'model.act_head.2.A','model.act_head.2.B')
def need(ok,reason):
 if not ok:raise ValueError(reason)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def canon(obj):return (json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def save(path,obj):
 raw=canon(obj);tmp=path.with_suffix(path.suffix+'.pending')
 with tmp.open('wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
 os.replace(tmp,path)
 return {'bytes':len(raw),'sha256':sha(raw)}
def pinned(path,digest,cap=4194304):
 p=Path(path);need(not p.is_symlink() and p.is_file(),'INPUT_REGULAR')
 s=p.stat();need(s.st_size<=cap,'INPUT_CAP')
 raw=p.read_bytes();t=p.stat()
 need((s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==(t.st_dev,t.st_ino,t.st_size,t.st_mtime_ns,t.st_ctime_ns),'INPUT_CHANGED')
 need(sha(raw)==digest,'INPUT_SHA:'+p.name)
 return raw
def module_bytes(path,digest,name):
 need(name not in sys.modules,'MODULE_NAME_ALREADY_LOADED');raw=pinned(path,digest);m=types.ModuleType(name);m.__file__=str(path);m.__package__=name.rpartition('.')[0];sys.modules[name]=m
 try:exec(compile(raw,str(path),'exec'),m.__dict__)
 except BaseException:sys.modules.pop(name,None);raise
 return m
def inc(counts,key,n=1):counts[key]=counts.get(key,0)+n
def counted(counts,name,fn,*a,**kw):
 inc(counts,name+'_attempts')
 out=fn(*a,**kw)
 inc(counts,name+'_completed')
 return out
def check_deadline(deadline):
 if time.monotonic()>=deadline:raise TimeoutError('DECLARED_WALL_DEADLINE')

class Experiment:
 def __init__(self,root,source,out,contract,freeze,torch,deadline):
  self.root=Path(root);self.source=Path(source);self.out=Path(out);self.c=contract;self.f=freeze;self.T=torch;self.deadline=deadline
  self.counts={};self.events=[];self.phase='SETUP';self.arm=None;self.selection=[]
  self.started=time.monotonic();self.setup_start=self.started;self.active_deadline=None
  self.F=torch.nn.functional
  bridge_path=self.source/'original_sum_autograd.py'
  bridge_pin=next(d for d in self.f['bound_files'] if d['path']==str(bridge_path))
  bridge_module=module_bytes(bridge_path,bridge_pin['sha256'],'scorer3_original_sum_bridge')
  self.original_sum=bridge_module.make_builtin_sum_vjp(torch,self.counts)
 def event(self,kind,**fields):
  self.events.append({'kind':kind,'phase':self.phase,'arm':self.arm,'elapsed':time.monotonic()-self.started,**fields})
  save(self.out/'PROGRESS.private.json',{'schema':'hepta.scorer3.progress.v1','phase':self.phase,'events':self.events,'counts':self.counts,'scientific_scope':self.c['scope'],'production':False})
 def load(self):
  T=self.T;root=self.root
  manifest=json.loads(pinned(root/'PORTABLE_MANIFEST.private.json',self.c['data']['manifest_sha256']))
  self.pin={d['name']:d for d in manifest['files']}
  def load(name,module_name):
   return module_bytes(root/name,self.pin[name]['sha256'],module_name)
  self.numeric=load('bridge/act_numeric.py','act_numeric')
  self.ac=load('bridge/act_contract.py','act_contract')
  self.oracle=load('bridge/deployed_oracles.py','deployed_oracles')
  self.cc=load('helpers/capture_contract.py','capture_contract')
  old=counted(self.counts,'original_old72_loader',self.cc.load_old72,root/'old72')
  self.rows=old['rows']
  capraw=pinned(root/'capture/action_inputs.private.json.gz',self.pin['capture/action_inputs.private.json.gz']['sha256'])
  self.cap=counted(self.counts,'original_capture_decoder',self.ac.Capture.from_bytes,capraw,self.pin['capture/action_inputs.private.json.gz']['sha256'])
  need(self.cap.document['capture_manifest_sha256']==old['manifest_sha256'],'CAPTURE_IDENTITY')
  need(self.cap.document['base_model_sha256']==self.c['identity']['base_model_sha256'],'BASE_IDENTITY')
  need(self.cap.document['parent_adapter_sha256']==self.c['identity']['parent_adapter_sha256'],'PARENT_IDENTITY')
  need(sha(self.cap.adapter.raw)==self.c['identity']['child_adapter_sha256'],'CHILD_IDENTITY')
  job=json.loads(pinned(root/'authority/TRAINING_JOB.original.json',self.pin['authority/TRAINING_JOB.original.json']['sha256']))
  binding=json.loads(pinned(root/'authority/CAPTURE72_BINDING.original.json',self.pin['authority/CAPTURE72_BINDING.original.json']['sha256']))
  need(len(self.rows)==72 and len(binding['rows'])==72 and len(job['training_row_ids'])==32,'ROLE_CARDINALITY')
  need({r['metadata']['row_id'] for r in self.rows[:32]}==set(job['training_row_ids']),'TRAINING_ID_AUTHORITY')
  for i,r in enumerate(self.rows):
   for key in ('row_id','input_id','kind'):need(r['metadata'][key]==binding['rows'][i][key],'ROW_ROLE_IDENTITY')
   if i<32:need(r['metadata']['target_class']==binding['rows'][i]['target_class'],'TRAIN_LABEL_IDENTITY')
   need(r['tensors']['act2_input']==self.cap.hidden[i*1024:(i+1)*1024],'ACT_HIDDEN_IDENTITY')
   need(r['tensors']['action_logits']==self.cap.logits[i*8:(i+1)*8],'ACT_LOGIT_IDENTITY')
  self.y=T.tensor([self.rows[i]['metadata']['target_class'] for i in range(32)],dtype=T.long)
  inc(self.counts,'PRICE32_training_target_values',32)
  self.action_labels=dict(self.cap.action_rows_and_labels());need(set(self.action_labels)==set(range(32,72)),'ACT40_ONLY')
  inc(self.counts,'ACT40_parent_correct_targets',40)
  spec=json.loads(pinned(root/'RUNTIME_SPEC.original.private.json',self.pin['RUNTIME_SPEC.original.private.json']['sha256']))['original_runtime']
  self.original_spec=copy.deepcopy(spec)
  spec['source_directory']=str(root/'original_source');spec['snapshot_directory']=str(root/'snapshot')
  spec['candidate_manifest']={**spec['candidate_manifest'],'path':str(root/'config/candidate_manifest.private.json')}
  spec['config']={**spec['config'],'path':str(root/'config/original_config.private.json')}
  self.ctx=counted(self.counts,'original_oracle_context',self.oracle.load_context,spec,self.cap)
  self.adapters=self.ctx['adapters'];self.parents=self.ctx['parents'];self.integrity=self.ctx['modules']['integrity']
  self.child={name:bytes(self.cap.adapter.tensors[name].raw) for name in FACTOR_NAMES}
  need(set(self.cap.adapter.tensors)==set(FACTOR_NAMES),'EXACT_SIX_FACTORS')
  self.restore()
  self.a=self.adapters['scorer.3'].A;self.b=self.adapters['scorer.3'].B
  need(self.a.shape==(1,768) and self.b.shape==(1,1) and T.isfinite(self.b).all() and float(self.b[0,0])!=0.,'FIXED_B_NONZERO_SUBSPACE')
  self.a0=self.a.detach().clone();self.b0=self.b.detach().clone()
  self.child_w_real=self.adapters['scorer.3'].base.weight.detach().double()[0]+self.b0.double()[0,0]*self.a0.double()[0]
  self.parent_w=self.parents['scorer.3'].double()[0]
  self.centre=self.parent_w-self.child_w_real
  norm=self.norm();need(norm['within_profile'],'CHILD_ORIGINAL_PARENT_BUDGET')
  fixed=[norm['layers'][n] for n in ('scorer.1','act_head.2')]
  denom=sum(v['base_squared'] for v in norm['layers'].values())
  remain=self.c['budget']['global_relative_l2']**2*denom-sum(v['delta_squared'] for v in fixed)
  need(remain>=0.,'NEGATIVE_REMAINING_ORIGINAL_PARENT_BUDGET')
  self.radius_squared=min(self.c['budget']['per_layer_relative_l2']**2*norm['layers']['scorer.3']['base_squared'],remain)
  self.radius=math.sqrt(self.radius_squared)
  self.H=[];self.pooled=[];self.reference_z=[];self.reference_act=[]
  for row in self.rows:
   tensor=self.ctx['tensor'];ts=row['tensors']
   self.H.append(tensor(ts['scorer3_input'],(1,7,768)))
   self.pooled.append(tensor(ts['act_input'],(1,772))[:,:768].clone())
   self.reference_z.append(tensor(ts['price_logits'],(1,7)))
   self.reference_act.append(tensor(ts['action_logits'],(1,2)))
  self.Htrain=T.cat(self.H[:32],0)
  a0doc=json.loads(pinned(root/'act0/MANIFEST.private.json',self.pin['act0/MANIFEST.private.json']['sha256']))
  a0={}
  for d in a0doc['tensors']:
   raw=pinned(root/'act0'/d['f32_file'],d['f32_sha256'])
   a0[d['tensor']]=self.ctx['tensor'](raw,tuple(d['shape']))
  self.act0=T.nn.Linear(772,256,bias=True,dtype=T.float32)
  with T.no_grad():self.act0.weight.copy_(a0['act_head.0.weight']);self.act0.bias.copy_(a0['act_head.0.bias'])
  self.act0.requires_grad_(False).eval()
  self.acthead=T.nn.Sequential(self.act0,T.nn.GELU(),self.adapters['act_head.2']).eval()
  self.frozen_parameter_hashes=self.frozen_hashes()
  ns={'torch':T,'math':math,'re':__import__('re'),'ContractError':self.integrity.ContractError,'digest':self.integrity.digest}
  raw=pinned(self.source/'generated_rules.py',self.f['generated_rules_sha256'])
  exec(compile(raw,str(self.source/'generated_rules.py'),'exec'),ns)
  self.rules=ns
  candidate=json.loads(pinned(root/'config/candidate_manifest.private.json',self.c['identity']['candidate_sha256']))
  self.price_profile=ns['validate'](candidate['price_calibration'])
  need(self.price_profile['profile_id']==self.c['identity']['PRICE_profile_id'],'PRICE_PROFILE')
  need(self.price_profile['adapter_sha256']==self.c['identity']['child_adapter_sha256'],'PROFILE_SOURCE_ADAPTER')
  need(self.ctx['profile']['profile_id']==self.c['identity']['ACT_profile_id'],'ACT_PROFILE')
  self.weight=self.price_profile['model_weight']
  self.prior=self.price_profile['train_prior_probs']
  self.intercept=[p-self.weight*m for p,m in zip(self.prior,self.price_profile['mean_training_raw_probs'])]
  self.setup={"context_source_evidence":self.ctx['evidence'],"runtime_spec_path_rebinding_only":True,"original_constructor_rng":{"original_nn_Linear_constructions":4,"weight_and_bias_uniform_initialization_calls":8,"uniform_values_initialized":789763,"original_fixed_seed_normal_initialization_calls":3,"normal_values_initialized":2368,"underlying_generator_engine_draw_count":"NOT_INFERRED_FROM_OUTPUT_ELEMENT_COUNT","all_initial_values_overwritten_with_frozen_original_words":True},"radius_squared":self.radius_squared,"remaining_global_squared_budget":remain,"baseline_norm":norm,"source_profile_adapter":self.price_profile['adapter_sha256'],"evaluated_start_adapter":sha(self.cap.adapter.raw)}
  self.event('SETUP_COMPLETE',setup_seconds=time.monotonic()-self.setup_start,explicit_rng_policy=self.setup['original_constructor_rng'])
 def state(self):
  return {name:self.oracle.tensor_bytes(getattr(self.adapters[name.split('.')[1]+'.'+name.split('.')[2]],name.rsplit('.',1)[1])) for name in FACTOR_NAMES}
 def restore(self):
  with self.T.no_grad():
   for name,raw in self.child.items():
    path=name[len('model.'):].rsplit('.',1)[0];factor=name.rsplit('.',1)[1];stored=self.cap.adapter.tensors[name]
    getattr(self.adapters[path],factor).copy_(self.ctx['tensor'](raw,stored.shape))
  for a in self.adapters.values():a.requires_grad_(False).eval()
  need(self.state()==self.child,'RESTORE_ALL_SIX_FACTOR_WORDS')
  inc(self.counts,'six_factor_restores_completed')
 def norm(self):
  receiver=types.SimpleNamespace(adapters=self.adapters,parent_effective=self.parents)
  return counted(self.counts,'original_three_layer_norm',self.ctx['modules']['model'].TradingDecisionCell.norm_report,receiver)
 def frozen_hashes(self):
  values={}
  for name,adapter in self.adapters.items():
   for field in ('weight','bias'):values[name+'.base.'+field]=sha(self.oracle.tensor_bytes(getattr(adapter.base,field)))
  for field in ('weight','bias'):values['act0.'+field]=sha(self.oracle.tensor_bytes(getattr(self.act0,field)))
  return values
 def unchanged_except_a(self):
  now=self.state()
  need(all(now[n]==self.child[n] for n in FACTOR_NAMES if n!=A_NAME),'NON_SCORER3_A_FACTOR_CHANGED')
  need(self.oracle.tensor_bytes(self.b)==self.child[B_NAME],'FIXED_B_CHANGED')
  inc(self.counts,'frozen_parameter_hash_check_attempts');need(self.frozen_hashes()==self.frozen_parameter_hashes,'FROZEN_BASE_OR_BIAS_CHANGED');inc(self.counts,'frozen_parameter_hash_checks_completed')
 def adapter_bytes(self):
  raw=bytearray(self.cap.adapter.raw);t=self.cap.adapter.tensors[A_NAME];value=self.oracle.tensor_bytes(self.a)
  raw[t.start:t.end]=value;candidate=self.ac.Adapter.parse(bytes(raw))
  changes=self.cap.adapter.changes(candidate,(A_NAME,))
  self.unchanged_except_a()
  return bytes(raw),changes
 def mirror(self,p):
  # Primal uses the same bound CPython built-in sum as original apply.
  # Backward is the local ideal-real addition VJP, ignoring F64 rounding.
  total=self.original_sum(*(p[...,k] for k in range(7)))
  raw=[p[...,k]/total for k in range(7)]
  if self.weight==0.:
   return self.T.stack([raw[k]*0.+self.prior[k] for k in range(7)],-1)
  vals=[raw[k]*self.weight+self.intercept[k] for k in range(7)]
  norm=self.original_sum(*vals)
  return self.T.stack([v/norm for v in vals],-1)
 def consumer_values(self,p):
  return [counted(self.counts,'original_PRICE_apply',self.rules['apply'],self.price_profile,list(row)) for row in p.detach().cpu().tolist()]
 def qualify_mirror(self,p,q):
  original=self.consumer_values(p);observed=q.detach().cpu().tolist()
  need(len(original)==len(observed),'MIRROR_ROWS')
  for a,b in zip(original,observed):
   need(all(struct.pack('<d',x)==struct.pack('<d',y) for x,y in zip(a,b)),'DIFFERENTIABLE_CONSUMER_VALUE_IDENTITY')
  inc(self.counts,'consumer_mirror_rows_bitwise_verified',len(original))
  return original
 def price_forward(self,h,role):
  check_deadline(min(self.deadline,self.active_deadline) if self.active_deadline is not None else self.deadline)
  inc(self.counts,'PRICE_wrapper_calls_attempted')
  inc(self.counts,'PRICE_row_equivalents_attempted',h.shape[0])
  z=self.adapters['scorer.3'](h).squeeze(-1).float()
  need(self.T.isfinite(z).all(),'NONFINITE_PRICE')
  inc(self.counts,'PRICE_wrapper_calls_completed');inc(self.counts,'PRICE_row_equivalents_completed',h.shape[0])
  inc(self.counts,'PRICE_'+role+'_row_equivalents',h.shape[0])
  return z
 def act_forward(self,i,z):
  check_deadline(min(self.deadline,self.active_deadline) if self.active_deadline is not None else self.deadline)
  inc(self.counts,'ACT_feature_tail_calls_attempted')
  receiver=types.SimpleNamespace(act_head=self.acthead)
  mask=self.T.ones((1,7),dtype=self.T.bool)
  _,act=self.rules['fixed_ACT_tail'](receiver,self.pooled[i].unsqueeze(1),z,mask)
  need(self.T.isfinite(act).all(),'NONFINITE_ACT')
  inc(self.counts,'ACT_feature_tail_calls_completed')
  return act
 def evaluate(self,name,baseline=False,arm_elapsed=0.):
  check_deadline(self.deadline)
  self.unchanged_except_a();norm=self.norm();need(norm['within_profile'],'ACTUAL_F32_ORIGINAL_PARENT_NORM_GATE')
  zs=[];acts=[];qrows=[];maximum_price_error=maximum_act_error=0.;raw_price_equal=True
  with self.T.no_grad():
   for i in range(72):
    z=self.price_forward(self.H[i],'evaluation');act=self.act_forward(i,z);zs.append(z);acts.append(act)
    if i<32 or baseline:
     p=self.T.softmax(z.double(),-1);q=self.mirror(p);qrows.extend(self.qualify_mirror(p,q))
    if baseline:
     for key,v,ref in [('PRICE',z,self.reference_z[i]),('ACT',act,self.reference_act[i])]:
      diff=(v.double()-ref.double()).abs()
      tol=(32*2**-23)*self.T.maximum(self.T.ones_like(ref.double()),ref.double().abs())
      need(bool((diff<=tol).all()),'IDENTITY_F32_32EPS_'+key)
      if key=='PRICE':maximum_price_error=max(maximum_price_error,float(diff.max()))
      else:maximum_act_error=max(maximum_act_error,float(diff.max()))
     raw_price_equal=raw_price_equal and int(z.argmax(-1)[0])==int(self.reference_z[i].argmax(-1)[0])
   all_act=self.T.cat(acts,0)
   infer=counted(self.counts,'original_ACT_inference',self.ctx['modules']['resident_action_v2_research'].v2_action_inference,all_act,self.ctx['profile'])
   recs=infer['recommendations'];need(len(recs)==72,'ACT_RECOMMENDATION_COUNT')
   if baseline:
    frozen=counted(self.counts,'original_ACT_inference',self.ctx['modules']['resident_action_v2_research'].v2_action_inference,self.T.cat(self.reference_act,0),self.ctx['profile'])
    need(recs==frozen['recommendations'] and raw_price_equal,'IDENTITY_DISCRETE_PARITY')
  train_q=qrows[:32]
  briers=[sum((q[k]-(1. if k==int(self.y[i]) else 0.))**2 for k in range(7)) for i,q in enumerate(train_q)]
  hits=sum(max(range(7),key=lambda k:train_q[i][k])==int(self.y[i]) for i in range(32))
  protect=[recs[i] for i in range(32,72)]
  acts_taken=[x=='RESEARCH_ONLY_ACT_CANDIDATE' for x in protect]
  costs=[0. if take and self.action_labels[i]==0 else 3. if take else .5 for i,take in zip(range(32,72),acts_taken)]
  allowed=True if baseline else protect==self.baseline['ACT40_recommendations']
  raw,edits=self.adapter_bytes()
  result={'name':name,'PRICE32_mean_Brier':sum(briers)/32,'PRICE32_hits':hits,'ACT40_recommendations':protect,'ACT40_mean_original_cost':sum(costs)/40,'ACT40_ACT_count':sum(acts_taken),'ACT40_retention_pass':allowed,'norm':norm,'adapter_sha256':sha(raw),'changed_words':sum(len(x['edits']) for x in edits),'source_profile_adapter_sha256':self.price_profile['adapter_sha256'],'evaluated_adapter_sha256':sha(raw),'arm_elapsed_at_completion':arm_elapsed,'raw_PRICE_F32_max_abs_error':maximum_price_error if baseline else None,'raw_ACT_F32_max_abs_error':maximum_act_error if baseline else None,'fresh_quality_admission':False}
  inc(self.counts,'candidate_evaluations_completed')
  return result,raw

 def record_candidate(self,arm,record,raw,arm_start):
  record['arm_elapsed_at_completion']=time.monotonic()-arm_start
  arm['candidates'].append(record)
  self.event('CANDIDATE_EVALUATED',candidate={k:v for k,v in record.items() if k!='ACT40_recommendations'})
  if record['ACT40_retention_pass'] and record['PRICE32_mean_Brier']<arm['best']['PRICE32_mean_Brier']-1e-12:
   arm['best']=copy.deepcopy(record);arm['_best_raw']=raw
 def begin_arm(self,name):
  self.restore();self.arm=name;self.phase=name;start=time.monotonic()
  identity=copy.deepcopy(self.baseline);identity['name']='IDENTITY';identity['arm_elapsed_at_completion']=0.
  return {'name':name,'status':'RUNNING','candidates':[identity],'best':copy.deepcopy(identity),'_best_raw':self.cap.adapter.raw,'arm_start':start,'query_ceiling':5,'identity_shared_common_cost':True}
 def finish_arm(self,arm,exception=None):
  try:
   if exception is not None:
    arm['status']='FAILED_RETURN_IDENTITY';arm['failure']={'type':type(exception).__name__,'message':str(exception)}
    arm['best']=copy.deepcopy(arm['candidates'][0]);arm['_best_raw']=self.cap.adapter.raw
   else:arm['status']='EXPLORATORY_ARM_COMPLETE'
  finally:
   self.restore()
   arm['restored_all_six_words']=self.state()==self.child
   need(arm['restored_all_six_words'],'ARM_ROLLBACK_FAILED')
  arm['wall_seconds']=time.monotonic()-arm['arm_start']
  raw=arm.pop('_best_raw');arm.pop('arm_start')
  p=self.out/(arm['name']+'.selected.adapter.safetensors')
  with p.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
  arm['selected_artifact']={'path':p.name,'bytes':len(raw),'sha256':sha(raw),'publication_or_adoption':False}
  need(sha(raw)==arm['best']['adapter_sha256'],'SELECTED_IDENTITY')
  self.event('ARM_TERMINAL',arm_result={k:v for k,v in arm.items() if k!='candidates'})
  self.arm=None;self.active_deadline=None;return arm
 def realize_a(self,proposal,role):
  T=self.T
  for factor in self.c['edit']['F32_realization_backoff']:
   check_deadline(self.deadline)
   with T.no_grad():
    value=self.a0 if factor==0. else (self.a0.double()+(proposal.double()-self.a0.double())*factor).float()
    self.a.copy_(value)
   inc(self.counts,'F32_realization_norm_attempts')
   if not bool(T.isfinite(self.a).all()):continue
   self.unchanged_except_a();norm=self.norm()
   if norm['within_profile']:
    inc(self.counts,'F32_realization_completed')
    self.last_realization={'role':role,'factor':factor,'identity_fallback':factor==0.,'B_unchanged':True,'only_constraint_feedback':True}
    return
  raise ValueError('NO_ADMISSIBLE_F32_FACTOR_REALIZATION')
 def set_delta(self,delta):
  proposal=(self.a0.double()+delta.reshape(1,768)/self.b0.double()[0,0]).float()
  self.realize_a(proposal,'DIRECT')
 def constrained_solution(self,V,S,utr,centre,ridge,deadline):
  T=self.T;check_deadline(deadline)
  eig=S.square()+ridge;b=S*utr;cv=V@centre
  cperp=centre-V.T@cv
  def value(nu):
   inc(self.counts,'ridge_dual_equation_evaluations')
   coefficient=(b+nu*cv)/(eig+nu)
   delta=V.T@coefficient+(nu/(ridge+nu))*cperp
   distance=float(T.linalg.vector_norm(delta-centre))
   need(math.isfinite(distance) and bool(T.isfinite(delta).all()),'RIDGE_FINITE')
   return delta,distance
  if self.radius==0.:
   return centre.clone(),{'dual':None,'radius':0.,'active':True,'zero_radius':True}
  d,n=value(0.)
  if n<=self.radius:return d,{'dual':0.,'radius':self.radius,'active':False,'distance':n}
  lo=0.;hi=max(ridge,1e-12)
  for k in range(self.c['direct']['max_doublings']):
   check_deadline(deadline);candidate,dist=value(hi)
   if dist<=self.radius:break
   hi*=2.
  else:raise ValueError('RIDGE_DUAL_BRACKET_BUDGET')
  for k in range(self.c['direct']['max_bisections']):
   check_deadline(deadline);mid=(lo+hi)*.5;candidate,dist=value(mid)
   if dist>self.radius:lo=mid
   else:hi=mid
   if hi-lo<=1e-14*max(1.,hi):break
  d,n=value(hi)
  need(n<=self.radius and self.radius-n<=self.c['direct']['KKT_relative_radius_tolerance']*max(1.,self.radius),'RIDGE_DUAL_RADIUS_RESIDUAL')
  residual=(S.square()+ridge+hi)*(V@d)-b-hi*cv
  return d,{'dual':hi,'radius':self.radius,'active':True,'distance':n,'rowspace_KKT_residual_l2':float(T.linalg.vector_norm(residual)),'finite_precision_global_optimality_proven':False}
 def direct(self):
  arm=self.begin_arm('DIRECT_RIDGE');start=arm['arm_start'];end=min(self.deadline,start+self.c['resources']['arm_wall_seconds']);failure=None
  before=dict(self.counts);self.active_deadline=end
  try:
   T=self.T;check_deadline(end)
   H=self.Htrain.double();z=T.cat(self.reference_z[:32],0).double()
   X=(H-H.mean(dim=1,keepdim=True)).reshape(224,768)/math.sqrt(224.)
   eps=self.c['direct']['epsilon']
   target=T.full((32,7),eps/7,dtype=T.float64);target[T.arange(32),self.y]+=1.-eps
   target=target.log();target=target-target.mean(-1,keepdim=True)
   residual=(target-(z-z.mean(-1,keepdim=True))).reshape(224)/math.sqrt(224.)
   inc(self.counts,'supervised_centered_target_rows',32)
   inc(self.counts,'thin_svd_attempts')
   U,S,V=T.linalg.svd(X,full_matrices=False)
   inc(self.counts,'thin_svd_completed');check_deadline(end)
   scale=max(1e-12,float(S.square().sum())/768.);utr=U.T@residual
   for multiplier in self.c['direct']['ridge_multipliers']:
    self.restore();check_deadline(end);inc(self.counts,'ridge_fit_attempts')
    ridge=multiplier*scale
    delta,diagnostic=self.constrained_solution(V,S,utr,self.centre,ridge,end)
    inc(self.counts,'ridge_fit_completed')
    self.set_delta(delta)
    rec,raw=self.evaluate('RIDGE_'+str(multiplier))
    check_deadline(end)
    rec['F32_realization']=copy.deepcopy(self.last_realization)
    rec['surrogate']={'ridge':ridge,'multiplier':multiplier,'objective':float((X@delta-residual).square().sum()+ridge*delta.square().sum()),'squared_parameter_change':float(delta.square().sum()),**diagnostic}
    self.record_candidate(arm,rec,raw,start)
   need(len(arm['candidates'])==5,'DIRECT_QUERY_COUNT')
  except Exception as exc:failure=exc
  arm['counts_delta']={k:v-before.get(k,0) for k,v in self.counts.items() if v!=before.get(k,0)}
  return self.finish_arm(arm,failure)
 def project_bp_to_same_ball(self):
  T=self.T
  with T.no_grad():
   w=self.adapters['scorer.3'].base.weight.detach().double()[0]+self.b0.double()[0,0]*self.a.double()[0]
   offset=w-self.parent_w;n=float(T.linalg.vector_norm(offset))
   if n>self.radius:
    desired=self.parent_w if self.radius==0. else self.parent_w+offset*(self.radius/n)
    a=((desired-self.adapters['scorer.3'].base.weight.detach().double()[0])/self.b0.double()[0,0]).reshape(1,768).float()
    self.a.copy_(a);inc(self.counts,'BP_parent_ball_projections')
  self.realize_a(self.a.detach().clone(),'BP')
 def bp(self):
  arm=self.begin_arm('BP_FIXED_BRIER');start=arm['arm_start'];end=min(self.deadline,start+self.c['resources']['arm_wall_seconds']);failure=None;opt=None;initial_opt=None
  before=dict(self.counts);self.active_deadline=end
  try:
   T=self.T;check_deadline(end);self.a.requires_grad_(True)
   opt=T.optim.Adam([self.a],lr=self.c['bp']['learning_rate'],betas=tuple(self.c['bp']['betas']),eps=self.c['bp']['epsilon'],weight_decay=0.,amsgrad=False,foreach=False,fused=False)
   initial_opt=copy.deepcopy(opt.state_dict())
   for step in range(1,self.c['bp']['steps']+1):
    check_deadline(end)
    old_a=self.a.detach().clone();old_opt=copy.deepcopy(opt.state_dict())
    inc(self.counts,'BP_step_attempts')
    try:
     opt.zero_grad(set_to_none=True)
     z=self.price_forward(self.Htrain,'BP_training')
     p=T.softmax(z.double(),-1);q=self.mirror(p)
     self.qualify_mirror(p,q)
     labels=self.F.one_hot(self.y,num_classes=7).double()
     loss=(q-labels).square().sum(-1).mean()
     need(bool(T.isfinite(loss)),'BP_LOSS_FINITE')
     inc(self.counts,'backward_attempts');loss.backward();inc(self.counts,'backward_completed')
     need(self.a.grad is not None and bool(T.isfinite(self.a.grad).all()),'BP_GRADIENT_FINITE')
     inc(self.counts,'optimizer_step_attempts');opt.step();inc(self.counts,'optimizer_step_completed')
     self.project_bp_to_same_ball()
     inc(self.counts,'BP_steps_committed')
     self.event('BP_STEP',step=step,train_loss_before_step=float(loss.detach()),arm_elapsed=time.monotonic()-start)
    except BaseException:
     with T.no_grad():self.a.copy_(old_a)
     opt.load_state_dict(old_opt);inc(self.counts,'BP_step_parameter_and_optimizer_rollbacks')
     raise
    check_deadline(end)
    if step in self.c['bp']['checkpoints']:
     rec,raw=self.evaluate('BP_STEP_'+str(step))
     check_deadline(end)
     rec['optimizer_step']=step
     rec['F32_realization']=copy.deepcopy(self.last_realization)
     self.record_candidate(arm,rec,raw,start)
   need(len(arm['candidates'])==5,'BP_QUERY_COUNT')
  except Exception as exc:failure=exc
  finally:
   if opt is not None and initial_opt is not None:
    opt.load_state_dict(initial_opt)
    restored=opt.state_dict()
    need(restored==initial_opt,'OPTIMIZER_INITIAL_STATE_RESTORE')
    arm['optimizer_state_restored_to_empty_initial_state']=True
   self.a.requires_grad_(False)
  arm['counts_delta']={k:v-before.get(k,0) for k,v in self.counts.items() if v!=before.get(k,0)}
  return self.finish_arm(arm,failure)
 def run(self):
  self.load();self.phase='COMMON_IDENTITY_QUALIFICATION'
  self.baseline,raw=self.evaluate('IDENTITY',baseline=True);need(raw==self.cap.adapter.raw,'IDENTITY_ADAPTER_WORDS')
  self.common_counts=dict(self.counts);common_seconds=time.monotonic()-self.started
  self.event('IDENTITY_QUALIFIED',record={k:v for k,v in self.baseline.items() if k!='ACT40_recommendations'})
  results=[]
  try:
   results.append(self.direct());check_deadline(self.deadline)
   results.append(self.bp())
  finally:
   self.restore();self.phase='FINAL_RESTORE'
   need(self.state()==self.child,'FINAL_SIX_FACTOR_RESTORE')
  curve=[]
  for t in self.c['comparison']['wall_grid_seconds']:
   item={'wall_ceiling_seconds':t,'common_setup_seconds_excluded_but_reported':common_seconds}
   for arm in results:
    completed=arm['status']=='EXPLORATORY_ARM_COMPLETE'
    eligible=[x for x in arm['candidates'] if x['ACT40_retention_pass'] and x['arm_elapsed_at_completion']<=t] if completed else [arm['candidates'][0]]
    best=eligible[0]
    for candidate in eligible[1:]:
     if candidate['PRICE32_mean_Brier']<best['PRICE32_mean_Brier']-1e-12:best=candidate
    item[arm['name']]={'best_available_training_Brier':best['PRICE32_mean_Brier'],'candidate':best['name'],'status':arm['status'],'failed_arm_selection_eligible':False if not completed else True,'failed_arm_curve_policy':'IDENTITY_ONLY' if not completed else None}
   curve.append(item)
  result={'schema':'hepta.scorer3.cached-comparison-result.v1','status':'EXPLORATORY_COMPLETED' if all(x['status']=='EXPLORATORY_ARM_COMPLETE' for x in results) else 'EXPLORATORY_ARM_FAILURE_RETAINED','scope':self.c['scope'],'data_roles':self.c['data'],'setup':self.setup,'baseline':self.baseline,'arms':results,'matched_selection_query_ceiling':5,'matched_total_compute_claimed':False,'common_wall_curve':curve,'common_setup_and_qualification_seconds':common_seconds,'common_counts':self.common_counts,'actual_counts':self.counts,'worker_wall_seconds':time.monotonic()-self.started,'all_six_factor_words_restored':self.state()==self.child,'old_profile_permission_for_new_checkpoint':False,'counterfactual_fixed_function_comparator':True,'generalization_or_production_admission':False,'original_360_second_numeric_plan_status':'UNCHANGED_CLOSED_FAILED_UNRELATED','new_full_encoder_forward_calls':0,'broker_orders':0,'new_PRICE_labels':0,'fresh_holdout':False}
  save(self.out/'RESULT.private.json',result)
  return result
