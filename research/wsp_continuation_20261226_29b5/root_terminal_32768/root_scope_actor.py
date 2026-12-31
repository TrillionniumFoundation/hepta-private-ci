"""Complete pinned Actor and original table-backed endpoint interfaces.
Decision API receives public/state only. Evaluation is constructed separately.
"""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
import gzip,hashlib,json,math,os,struct,sys,time,types
from root_scope_core import public_price_scope,root_difference
LABELS=('b17','ball_direct','ball_adam','full_mlp_adam')
ROLES=('e6',)+LABELS
THREAD_KEYS=('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS')
MODULES=(('evidence_io','evidence_io.py'),('domain','domain.py'),('common','reference/common.py'),
 ('original_loader','reference/original_loader.py'),('rn64_reference','reference/rn64_reference.py'),
 ('selection_contract','selection_contract.py'),('capture_head','reference/capture_head.py'),
 ('actor_loader','actor_loader.py'),('actor_check','actor_check.py'),('fp_environment','fp_environment.py'),
 ('policy_flow','policy_flow.py'))
def need(ok,message):
 if not ok:raise ValueError(message)
def wire(v):return (json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def read(path,identity=None):
 p=Path(path);need(p.is_absolute() and p.is_file() and not p.is_symlink(),'REGULAR_ABSOLUTE_FILE')
 b=p.read_bytes()
 if identity is not None:need(pin(b)==identity,'IDENTITY:'+str(p))
 return b
def put(path,body):
 p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(body);f.flush();os.fsync(f.fileno())
 return pin(body)
def module(name,raw,path):
 m=types.ModuleType(name);m.__file__=str(path);sys.modules[name]=m;exec(compile(raw,str(path),'exec'),m.__dict__);return m

def geometry(objects,contracts):
 def flat(obj):
  n=obj['network'];need(set(n)=={'w1','b1','w2','b2'},'FOUR_NETWORK_ARRAYS')
  need(len(n['w1'])==48 and all(len(x)==85 for x in n['w1']) and len(n['b1'])==48,'ENCODER_EXTENT')
  need(len(n['w2'])==4 and all(len(x)==48 for x in n['w2']) and len(n['b2'])==4,'HEAD_EXTENT')
  result={}
  for key in ('w1','b1','w2','b2'):
   for i,row in enumerate(n[key]):
    for j,x in enumerate(row if key[0]=='w' else [row]):
     need(type(x) in (float,int) and math.isfinite(x),'FINITE_STORED_PARAMETER')
     result[(key,i,j)]=struct.pack('<d',x)
  need(len(result)==4324,'NETWORK_WORD_COUNT');return result
 parent=objects['e6'];pw=flat(parent);out={}
 for label in ROLES:
  obj=objects[label];need(set(obj)==set(parent),'FULL_ARTIFACT_FIELDS')
  for k in parent:
   if k!='network':need(wire(obj[k])==wire(parent[k]),'PHYSICAL_FIELDS_FIXED')
  cw=flat(obj);changed=[k for k in pw if pw[k]!=cw[k]];ct=contracts[label]
  for k in changed:
   need(label=='full_mlp_adam' or label in LABELS and k[0] in ('w2','b2') and k[1]==3,'ALLOWED_EDIT_SUPPORT')
  norm=sum(((F(struct.unpack('<d',cw[k])[0])-F(struct.unpack('<d',pw[k])[0]))**2 for k in pw),F())
  need(len(changed)==ct['changed_F64_words'] and norm<=F(ct['maximum_squared_distance']),'STORED_NORM_AND_COUNT')
  out[label]={'changed_F64_words':len(changed),'norm2_exact':str(norm),'physical_fields_fixed':True}
 return out

class Policies:
 def __init__(self,r):
  need(all(os.environ.get(k)=='1' for k in THREAD_KEYS),'SINGLE_THREAD_ENV')
  self.r=r;self.counts=Counter();root=Path(r['source_root']);self.mods={}
  self.source={n:read(root/n,p) for n,p in r['source_pins'].items()}
  for name,path in MODULES:
   if name=='policy_flow':self.mods['domain'].LABELS=ROLES
   self.mods[name]=module(name,self.source[path],root/path)
  import numpy as np
  self.np=np;self.assets=json.loads(self.source['reference/original_ASSETS.json'])
  self.interfaces=self.mods['original_loader'].load_learned(np,root/'reference/assets/learned',self.assets['learned_sources'],self.assets['generator'])
  loader=self.mods['actor_loader'];Policy,self.legal,self.choose,self.capsule=loader.load(np,{n:self.source['reference/'+n] for n in loader.PINS},self.counts)
  objs={}
  for label in ROLES:
   item=r['models'][label];obj=json.loads(gzip.decompress(read(item['path'],item['identity'])))
   need(hashlib.sha256(wire(obj)).hexdigest()==item['canonical_sha256'],'CANONICAL_MODEL')
   objs[label]=obj
  self.geometry=geometry(objs,r['model_contracts']);self.actors={l:Policy(objs[l]) for l in ROLES}
  self.check=self.mods['actor_check'];self.contract=self.mods['selection_contract']
  self.before={l:self.check.actor_fingerprint(np,a) for l,a in self.actors.items()}
  fc=json.loads(read(r['fenv_contract']['path'],r['fenv_contract']['identity']))
  self.fenv=self.mods['fp_environment'].ReadOnlyFenv(self.mods['evidence_io'],fc,self.counts)
  self.controls=self.fenv.observe()['controls']
  self.profile={'python':sys.version,'numpy':np.__version__,'executable':sys.executable,'thread_environment':{k:os.environ[k] for k in THREAD_KEYS},'floating_controls':self.controls}
  binaries={str(Path(sys.executable).resolve()),str(Path(np._core._multiarray_umath.__file__).resolve()),fc['library']['path'],fc['libc']['path']}
  try:
   import threadpoolctl
   pools=threadpoolctl.threadpool_info();need(all(p['num_threads']==1 for p in pools),'OBSERVED_THREAD_COUNT')
   self.profile['threadpools']=pools;binaries.update(p['filepath'] for p in pools)
  except ImportError:self.profile['threadpoolctl_available']=False
  self.profile['binary_identities']={p:pin(read(p)) for p in sorted(binaries)}
 def predict(self,label,public,state):
  pb,sb=wire(public),wire(state);need(self.fenv.observe()['controls']==self.controls,'FENV_BEFORE')
  self.counts[label+'_predict_attempts']+=1;cpu,wall=time.process_time_ns(),time.monotonic_ns()
  value=self.actors[label].predict(public,state)
  used_cpu,used_wall=time.process_time_ns()-cpu,time.monotonic_ns()-wall
  self.counts[label+'_predict_CPU_ns']+=used_cpu;self.counts[label+'_predict_wall_ns']+=used_wall;self.counts[label+'_predict_returns']+=1
  need(self.fenv.observe()['controls']==self.controls,'FENV_AFTER');raw=self.check.prediction_bytes(value)
  unique={'q':raw['q6'],'belief':raw['belief'],'mass':raw['mass'],'bank':raw['bank'],'logit':raw['out4'][24:]}
  need(sum(len(v) for v in unique.values())==400,'COMPLETE_FIFTY_UNIQUE_WORDS')
  need(wire(public)==pb and wire(state)==sb,'PUBLIC_STATE_UNCHANGED')
  return value,{k:v.hex() for k,v in unique.items()}
 def decide(self,public):
  self.interfaces.ctx.validate_public(public);state=self.interfaces.ctx.initial(public)
  need(state['tick']==0 and state['charges']==0. and state['history']==[] and state['terminal'] is False,'ORIGINAL_INITIAL_STATE')
  mask=self.legal(public,state);parent,pwords=self.predict('e6',public,state);action=self.choose(parent,mask)
  legal=tuple(i for i,v in enumerate(mask) if v)
  need(action==self.contract.exact_argmax(self.contract.words(bytes.fromhex(pwords['q']),6),legal),'EXACT_PARENT_ARGMAX')
  scope=public_price_scope(public);sides={l:action for l in LABELS};outputs={'e6':pwords}
  if scope and action in (4,5):
   for label in LABELS:
    value,words=self.predict(label,public,state);outputs[label]=words
    sides[label]=4 if value['q'][4]>value['q'][5] else 5 if value['q'][5]>value['q'][4] else action
  return {'scope':scope,'parent_action':action,'sides':sides,'complete_prediction_f64le_hex':outputs,
          'candidate_omission_reason':None if len(outputs)==5 else 'scope_false_or_parent_non_SUBMIT',
          'state':state,'legal':[i for i,v in enumerate(mask) if v]}
 def verify_unchanged(self):
  after={l:self.check.actor_fingerprint(self.np,a) for l,a in self.actors.items()}
  need(wire(after)==wire(self.before),'ACTORS_UNCHANGED')
  need(self.fenv.observe()['controls']==self.controls,'FINAL_FENV')
  return after

class Evaluation:
 """Original frozen evaluation law; never passed to the decision object."""
 def __init__(self,policies,seal):
  self.policies=policies;self.counts=Counter();self.interfaces=policies.interfaces
  self.parent=policies.actors['e6'];self.np=policies.np
  self.own=self.interfaces.planning['OwnTableLaw'](self.parent,self.interfaces.ctx)
  self.independent=policies.mods['original_loader'].load_independent_tables(self.np,self.interfaces,
    self.parent,policies.r['evaluation_root'],policies.assets['evaluation_sources'],seal,pin(seal))
 def endpoints(self,public,state):
  result={}
  for law,law_object in (('learned',self.own),('independent',self.independent)):
   self.counts[law+'_endpoint_attempts']+=1;cpu,wall=time.process_time_ns(),time.monotonic_ns()
   oracle=self.interfaces.ctx.Oracle(public,law_object,self.parent.artifact['confusion'])
   value=float(oracle.posterior(state))
   need(math.isfinite(value) and 0<=value<=1,'ORIGINAL_FINITE_ENDPOINT')
   result[law]=F(value)
   oracle._mass.cache_clear();oracle._value.cache_clear()
   self.counts[law+'_endpoint_CPU_ns']+=time.process_time_ns()-cpu
   self.counts[law+'_endpoint_wall_ns']+=time.monotonic_ns()-wall
   self.counts[law+'_endpoint_returns']+=1
  return result
 def observe(self,public,decision):
  action=decision['parent_action'];ps=self.endpoints(public,decision['state']) if action in (4,5) else {l:None for l in ('learned','independent')}
  gains={};tails={}
  for law in ('learned','independent'):
   gains[law]={};tail=None
   for label in LABELS:
    g,t=root_difference(action,decision['sides'][label],ps[law],decision['scope'])
    gains[law][label]=g
    if tail is None:tail=t
    need(tail==t,'ONE_SHARED_TAIL_PER_LAW')
   tails[law]=tail
  return ps,gains,tails
