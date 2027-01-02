"""Pure validation of original native ownership and bounded cleanup-only requests."""
import json,os,re
PACKAGE='org.trillionnium.hepta.local'
SELF={'old11':'16da751d17ed40d60cddb6a3c0c3d7413e6447598d599c3d4a21871e26255cf3','grouped6':'8954473d5002031d5f90f7298e9ce9c5a31cd44b3d6a18fdaf74a5b7e95eb8a7'}
TEST_SHA='430a807ad913436c714d6af52b8a59f10882df5258074cc4577f6181e895d1f1'
OWNER_FIELDS=('mode','uid','pid','tid','start_ticks','boot_id','nonce','self_sha256','self_dev','self_ino','deadline_boottime_ns')
def need(ok,message):
 if not ok:raise ValueError(message)
def decode(raw,maximum=65536):
 need(isinstance(raw,(str,bytes))and len(raw)<=maximum,'bounded JSON evidence')
 def pairs(items):
  out={}
  for key,value in items:need(key not in out,'duplicate JSON key');out[key]=value
  return out
 return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('nonfinite JSON')))
def owner_matches(owner,inv):
 a=inv['args'];mode=a['mode'];need(mode in SELF and a['preflight_only']=='false','explicit numeric invocation')
 need(a['instrumentation_apk_sha256']==TEST_SHA and a['self_sha256']==SELF[mode],'actual signed same-owner test and DSO')
 need(owner['schema']=='hepta.numeric-resource-owner.v1'and owner['mode']==mode and owner['uid']==10481 and a['expected_uid']=='10481','original native owner mode and UID')
 for key in ('pid','tid','start_ticks','self_dev','self_ino','deadline_boottime_ns'):
  need(type(owner[key])is int and owner[key]>0,'positive owner '+key)
 need(owner['pid']!=owner['tid'],'original non-main worker')
 need(owner['boot_id']==inv['phone_boot']and owner['nonce']==a['nonce']and re.fullmatch('[0-9a-f]{32}',owner['nonce'])and
  owner['self_sha256']==a['self_sha256']and owner['deadline_boottime_ns']==int(a['deadline_boottime_ns']),'immutable original boot/nonce/DSO/deadline')
 need(owner['same_worker_cleanup_retry']is True and owner['maximum_explicit_requests']==32 and owner['automatic_cleanup_retry']is False and
  owner['published_before_runtime_open']is True and owner['hard_api_return_bound_claimed']is False,'same-worker cleanup-only capability')
 return owner
def state_matches(state,owner):
 need(state['schema']=='hepta.numeric-same-owner-cleanup.v1','native release-state schema')
 for k in OWNER_FIELDS:need(state[k]==owner[k],'release owner differs '+k)
 for k,maximum in [('stage',4),('request_sequence',32),('attempts',33)]:
  need(type(state[k])is int and 0<=state[k]<=maximum,'bounded progress '+k)
 for k in ('inflight','cleanup_known','bank_present','control_live','runtime_cleanup_known','original_cleanup_failed'):
  need(type(state[k])is bool,'boolean progress '+k)
 need(type(state['observed_boottime_ns'])is int and state['observed_boottime_ns']>0,'actual observation clock')
 need(state['new_contexts_created']==0 and state['inference_reentered']is False and state['original_deadline_extended']is False and
  state['hard_api_return_bound_claimed']is False,'cleanup-only scope')
 if state['cleanup_known']:
  need(state['stage']==4 and not state['inflight']and not state['bank_present']and not state['control_live']and
   state['runtime_cleanup_known']and state['last_code']==0,'all original resources released')
 return state
def wait_matches(wait,owner):
 need(wait['schema']=='hepta.numeric-java-owner-wait.v1','original Java wait')
 for k in ('mode','uid','pid','tid','nonce','deadline_boottime_ns'):need(wait[k]==owner[k],'Java owner differs '+k)
 n=wait['next_request_sequence'];need(type(n)is int and 1<=n<=33,'bounded next request')
 need(wait['cleanup_known']is False and wait['automatic_cleanup_retry']is False and wait['inference_reentered']is False and wait['original_deadline_extended']is False,'retained cleanup-only worker')
 need(wait['request_budget_exhausted']is(n>32),'actual request budget')
 need(type(wait['native_cleanup_state'])is int and wait['native_cleanup_state']in(-1,0),'unknown native status')
 return wait
def request_bytes(owner,state,wait,sequence):
 state_matches(state,owner);wait_matches(wait,owner)
 need(type(sequence)is int and 1<=sequence<=32 and sequence==wait['next_request_sequence'],'exact next original slot')
 need(wait['native_cleanup_state']==0 and not wait['request_budget_exhausted'],'same original worker accepts requests')
 need(not state['cleanup_known']and not state['inflight']and sequence>state['request_sequence'],'no replay, completed-owner or blocked-API retry')
 lines=['HEPTA-CLEANUP-V1',owner['mode'],owner['nonce'],str(owner['deadline_boottime_ns']),str(owner['uid']),str(owner['pid']),str(owner['tid']),str(sequence),'retry_cleanup']
 raw=('\n'.join(lines)+'\n').encode('ascii');need(len(raw)<=384,'bounded exact request');return raw
def process_identity(stat_raw,status_raw,owner):
 text=stat_raw.decode('ascii');end=text.rfind(')')
 need(end>0 and text.split('(',1)[0].strip()==str(owner['pid']),'original process stat')
 fields=text[end+2:].split();need(len(fields)>=20 and int(fields[19])==owner['start_ticks'],'original start ticks, no reused PID')
 status=status_raw.decode('ascii')
 def field(name):
  rows=re.findall(r'^'+name+r':\s*(.*?)\s*$',status,re.M);need(len(rows)==1,'one task status '+name);return rows[0].split()
 need(field('Tgid')==[str(owner['pid'])]and field('Pid')==[str(owner['tid'])]and field('Uid')==[str(owner['uid'])]*4,'same live original worker')
def mapped_self(maps_raw,owner):
 candidates=set()
 for line in maps_raw.decode('ascii').splitlines():
  fields=line.split(None,5)
  if len(fields)!=6:continue
  try:major,minor=[int(x,16)for x in fields[3].split(':')];inode=int(fields[4])
  except ValueError:continue
  if(major,minor,inode)==(os.major(owner['self_dev']),os.minor(owner['self_dev']),owner['self_ino']):candidates.add(fields[5])
 need(len(candidates)==1,'one original mapped DSO filesystem identity')
 path=candidates.pop();suffix='/libhepta_'+owner['mode']+'_instrumentation_probe.so'
 need(path.startswith('/data/app/')and path.endswith(suffix)and re.fullmatch('[A-Za-z0-9_~=+./-]+',path)and '..'not in path.split('/'),'original installed probe mapping')
 return path
