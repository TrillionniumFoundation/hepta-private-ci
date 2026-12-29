"""Frozen new seven-row candidate generation/readback, separate from original N7."""
from pathlib import Path
import io,json,sys,hashlib,zipfile
ROOT=Path('/home/qian-qi/work/ndu-modal4-prospective-new-candidates-93254713-v1')
SOURCE=ROOT/'source'
DEPENDENCY=Path('/home/qian-qi/work/ndu-modal4-prospective-evaluator-93254713-runtime-v3/frozen_source')
DEP_SHA='d9c3b7c7071398c870b1cf8c90916287e7274c9b516f395dd1562194d285956c'
DEP_EXECUTOR='0bb652ac5107e0861a02fabd4489a50c4b50daba78b11c6b7e56a4a4a9ac56ed'
PROFILE='ndu.new-joint-direct.seven-row.target-free.v1'
sys.path.insert(0,str(DEPENDENCY/'source'))
from n7_bootstrap import paths
paths()
import numpy as np
from actor72_io import read,record,identity,manifest,save as small_save
from n7_runtime_io import manifest as dependency_manifest
from pp_io import parse,external
from mm4_public import project,save
from pe_contract import EPISODES,PARTICIPANTS,digest
from modal_recording import Recorder,cost
from mm4_recording import PhaseRetention
from natural400_common import owned
from pe_checkpoint import load_words
import text_block,modal_actuators,visible_modal_critic,mm4_restore,mm4_fees
CANDIDATES=('joint','direct')
STAGES={'G':{'output':'first_generation_v1','key':'ndu-new7-joint-direct-generation-93254713-v1',
 'normal_seconds':4200,'work_seconds':3600,'archive_bytes':16<<30,'minimum_free_bytes':40<<30},
 'R':{'output':'first_readback_v1','key':'ndu-new7-joint-direct-readback-93254713-v1',
 'normal_seconds':4200,'work_seconds':3600,'archive_bytes':1<<30,'minimum_free_bytes':2<<30}}
def source_state(sha):
 own=manifest(SOURCE,'SOURCE_MANIFEST.json',sha)
 dep=dependency_manifest(DEPENDENCY,'SOURCE_MANIFEST.json',DEP_SHA)
 ex=manifest(DEPENDENCY.parent/'execution','EXECUTOR_MANIFEST.json',DEP_EXECUTOR)
 return {'own':own,'dependency':dep,'dependency_executor':ex}
def registration():
 r=parse(read(SOURCE/'REGISTRATION.json',1<<20))
 if r['schema']!='ndu.new7.two-frozen-candidate-registration.v1' or r['T_access_permitted'] is not False:
  raise ValueError('Exact pre-target registration, no transfer authority')
 return r
def context(reg):
 from n7_admission import checkpoint,generation,readback
 cp=parse(external(reg['original_checkpoint_binding'],1<<20))
 freeze,_=checkpoint(cp,'a43b7cbc0cdc41e49a356c55885228ee2292c1c3e07b73852726c0a6108f99b9')
 g=parse(external(reg['original_N7_G_binding'],1<<20));r=parse(external(reg['original_N7_R_binding'],1<<20))
 scope={'source_sha':DEP_SHA,'executor_sha':DEP_EXECUTOR,
  'source_files':dependency_manifest(DEPENDENCY,'SOURCE_MANIFEST.json',DEP_SHA),
  'executor_files':manifest(DEPENDENCY.parent/'execution','EXECUTOR_MANIFEST.json',DEP_EXECUTOR)}
 gen,public,gp,_=generation(g,freeze,**scope)
 _,rp,_=readback(r,freeze,g,gen,gp,**scope)
 if public['rows']!=reg['public_rows'] or reg['preparation_plan_identity']!='fd694da956c63607a8a129b0a88496b89c0d7338768ceb0b04fbeab894bceac8':
  raise ValueError('Exact seven rows and 28 original embedding pins')
 return freeze,{'binding':public,'freeze_identity':freeze['identity'],'plan_identity':reg['preparation_plan_identity']},gp,rp

def candidates(freeze,reg):
 old=load_words(freeze);base,kernel=old['base'],old['kernel'];owners={};critics={};arrays={}
 for name in CANDIDATES:
  meta=reg['candidates'][name];raw=external(meta['npz'],1<<20);blocks=meta['blocks']
  with zipfile.ZipFile(io.BytesIO(raw)) as z:
   if (len(z.infolist())!=11 or {i.filename for i in z.infolist()}!={n+'.npy' for n in blocks}
       or any(i.is_dir() or i.flag_bits&1 or i.file_size>1<<20 for i in z.infolist())):
    raise ValueError('Exact complete11 NPZ member set')
  with np.load(io.BytesIO(raw),allow_pickle=False,max_header_size=65536) as z:a={n:owned(z[n]) for n in blocks}
  for n,pin in blocks.items():
   v=a[n]
   if (v.dtype.str!=pin['dtype'] or list(v.shape)!=pin['shape'] or not np.isfinite(v).all()
       or identity(v.tobytes())!={k:pin[k] for k in ('bytes','sha256')}):
    raise ValueError('Every candidate word pin '+name+':'+n)
  source=meta['actuator_source_manifest_sha256'];beta=float.fromhex(meta['beta_hex'])
  t=text_block.make_owner(base,a['T_weight'],a['T_bias'],beta=beta,source_manifest_sha256=source)
  o=modal_actuators.make_owner(base,t,tuple(a[m+'_weight'] for m in ('I','A','V')),
   tuple(a[m+'_bias'] for m in ('I','A','V')),a['modal_drive'],beta=beta,source_manifest_sha256=source)
  c=visible_modal_critic.make_owner(base,o,a['critic_weight'],a['critic_bias'])
  if o.identity!=meta['actuator_identity'] or c.identity!=meta['critic_identity']:
   raise ValueError('Same actually trained candidate owners')
  owners[name]=o;critics[name]=c;arrays[name]=a
 if base.identity!=reg['base_identity'] or kernel.source_id!=reg['kernel_identity']:
  raise ValueError('Original23 and kernel exact identities')
 before={n:identity(v.tobytes()) for n,v in mm4_restore.arrays(base).items()}
 return {'base':base,'kernel':kernel,'owners':owners,'critics':critics,'candidate_arrays':arrays,'base_before':before}
def owners_after(models,reg):
 models['base'].validate();models['kernel'].check()
 if {n:identity(v.tobytes()) for n,v in mm4_restore.arrays(models['base']).items()}!=models['base_before']:
  raise ValueError('Original23 changed')
 for n in CANDIDATES:
  models['owners'][n].validate();models['critics'][n].validate()
  for k,v in models['candidate_arrays'][n].items():
   if identity(v.tobytes())!={s:reg['candidates'][n]['blocks'][k][s] for s in ('bytes','sha256')}:
    raise ValueError('Frozen candidate words changed')
  external(reg['candidates'][n]['npz'],1<<20)
def work(name,k):
 if type(k) is not int or not 0<=k<=4:raise ValueError('Input-only text geometry')
 if name=='joint':
  return cost(input=1,initial=1,readout=9,head4=9,actor=8,kernel=8,q_step=128,
   actuator=12,scalar_multiply=850139+4794*k,scalar_add=894915+4794*k,tanh=44776,
   sigmoid=5,critic=1,routing_policy=1,compose=24,serialize=96,decode=96,visible_check=96)
 if name=='direct':
  return cost(input=1,initial=1,readout=1,head4=1,actuator=4,
   scalar_multiply=283328+1598*k,scalar_add=298240+1598*k,tanh=14912,
   compose=16,serialize=64,decode=64,visible_check=64)
 raise ValueError('Only two frozen candidates')
def named(name):return {'joint':514,'direct':222}[name]
def phase(root,pid,expected,count,sha,*,upper=None):
 ret=PhaseRetention(str(Path(root)/pid),phase_id=pid,kind='training',seconds=300.,
  raw_cap=1536<<20,source_manifest_sha256=sha,
  admission={'source_manifest_sha256':sha,'declared_work':expected,'semantic_profile':PROFILE,
   'semantic_training_calls':0,'legacy_storage_kind_is_auxiliary_not_supervised_training':True,
   'common_upper_allowance':expected if upper is None else upper,'actual_work_not_equal_across_candidates':True})
 return ret,Recorder(expected,ret.retain,max_calls=count)
def keys(name):
 return tuple(('static',m) for m in range(16))+(tuple(('paid',m,s) for m in range(4) for s in (-1,1)) if name=='joint' else ())
def policy_words(row,name):
 if name=='direct':return {'mode':'fixed_static','mask':15,'no_critic_or_event_law_forward':True}
 p=row['policy_return']
 return {'mode':'input_only_soft_policy','identity':p['identity'],'allowed':list(p['allowed']),
  'policy_f64_hex':[float(x).hex() for x in p['policy']],
  'log_policy_f64_hex':[float(x).hex() for x in p['log_policy']],
  'inverse_temperature_hex':p['inverse_temperature'].hex(),
  'event_raw_weight_words':[[float(x).hex() for x in row['frames']['paid',m,-1].routing['raw_event_weight_words']] for m in range(4)],
  'event_probability_plus_f64_hex':[float(row['frames']['paid',m,-1].routing['signal'].probability_plus[0]).hex() for m in range(4)],
  'deployment_sampler_implemented':False,'target_tilt_is_not_this_policy':True}
def fee_policy(freeze):
 p=mm4_fees.policy(freeze['value']['fee_policy']['old_fee_source_sha256'])
 if digest(p['value'])!=digest(freeze['value']['fee_policy']):raise ValueError('Same original fee policy')
 return p
