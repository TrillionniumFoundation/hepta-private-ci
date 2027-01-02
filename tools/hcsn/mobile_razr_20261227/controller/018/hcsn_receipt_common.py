"""Data-only HCSN evidence validation; no device or input authority."""
import hashlib
import json
import math
import re
import struct

PROFILE = 'hepta-hcsn-razr-edit1-gles'
CHECKPOINT = 'cf801d92029d8d346abf6cd53b22356f80ce48cff913738292f02db0a2a1aced'
FEATURE_ABI = 'hepta.razr.hcsn.features32.v1'
ARCHITECTURE = 'hepta.razr.hcsn-renewal.v1'
TRANSITION_SHADER = '2b3feabcb2a55fcf3477ae1b9b5bcbe24693db096183ed840c5627d3d7ec2b5d'
HEAD_SHADER = 'c71068079386193951c688cf5d2ec649d8a03f40efdbacbb37bb1495c98ad527'
RUNTIME = {'schema':'hepta.local-runtime.hcsn.v1','model_profile':PROFILE,'compute':'gpu',
 'checkpoint_sha256':CHECKPOINT,'edit_epoch':1,'feature_abi':FEATURE_ABI,
 'input_features':32,'state_values':64,'output_heads':28,'worker_threads':1}
ID = r'[0-9a-f]{32}'
UUID = r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}'
DIGEST = r'[0-9a-f]{64}'
MAX_RECORD_BYTES = 4 * 1024 * 1024
MAX_FORWARDS = 128

def need(ok, why):
    if not ok: raise ValueError('HCSN_READONLY_PROOF_' + why)
def match(pattern,value): return type(value) is str and re.fullmatch(pattern,value) is not None
def exact_id(value): return match(ID,value)
def digest(value): return match(DIGEST,value)
def integer(value): return type(value) is int
def sha(raw): return hashlib.sha256(raw.encode('utf-8','strict') if type(raw) is str else raw).hexdigest()
def same(a,b): return type(a) is type(b) and json.dumps(a,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)==json.dumps(b,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)
def fields(value,expected,why):
    need(type(value) is dict and all(same(value.get(k),v) for k,v in expected.items()),why)
def strict(raw):
    def pairs(items):
        result={}
        for k,v in items:
            need(k not in result,'DUPLICATE_JSON_KEY');result[k]=v
        return result
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:need(False,'NONFINITE_JSON'))
def record(data,path,expected_sha=None):
    e=data.get('files',{}).get(path)
    need(type(e) is dict and type(e.get('original_utf8')) is str and integer(e.get('bytes'))
         and 0<e['bytes']<=MAX_RECORD_BYTES and digest(e.get('sha256')),'COMPLETE_ORIGINAL_UTF8')
    wire=e['original_utf8'];need(len(wire.encode('utf-8','strict'))==e['bytes'] and sha(wire)==e['sha256'],'ORIGINAL_BYTE_HASH')
    v=strict(wire);need(type(v) is dict and same(v,e.get('value')),'ORIGINAL_PARSED_VALUE')
    if expected_sha is not None: need(e['sha256']==expected_sha,'EXPECTED_ORIGINAL_HASH')
    return v
def f32(v): return struct.unpack('<f',struct.pack('<f',v))[0]
def vector(v,size,bounded=False):
    need(type(v) is list and len(v)==size,'NUMERIC_SHAPE')
    for x in v:
        need(type(x) in (int,float) and math.isfinite(x) and (not bounded or 0<=x<=1),'NUMERIC_RANGE')
        try: need(f32(x)==x,'STORED_F32')
        except (OverflowError,struct.error): need(False,'STORED_F32')
    return v
def float_hash(v): return sha(struct.pack('<'+'f'*len(v),*v))
def numeric(v):
    need(type(v) is dict,'NUMERIC_RECORD')
    for k,n,b,h in (('features',32,True,'input_sha256'),('state_before',64,True,'state_before_sha256'),
                    ('state_after',64,True,'state_after_sha256'),('heads',28,False,'heads_sha256')):
        need(v.get(h)==float_hash(vector(v.get(k),n,b)),'NUMERIC_HASH_'+k)
    need(v['features'][31]==1,'BIAS_ONE')
def lease_hash(binding):
    values=[binding['task_id'],binding['owner_sha256'],binding['generation'],str(binding['display_id'])]
    return sha('hepta.mobi047.display-binding.v1\n'+''.join(str(len(v))+':'+v+'\n' for v in values))

def gpu_identity(v,binding,generation,thread=None):
    fields(v,{'schema':'hepta.hcsn-model-evidence.v1','task_id':binding['task_id'],
      'worker_generation':generation,'runtime_generation':binding['runtime_generation'],
      'runtime_config_sha256':binding['runtime_config_sha256'],'model_profile':PROFILE,
      'model_sha256':CHECKPOINT,'edit_epoch':1,'architecture':ARCHITECTURE,'feature_abi':FEATURE_ABI,
      'input_features':32,'state_values':64,'output_heads':28,'compute':'gpu','backend':'Adreno-GLES31',
      'checkpoint_provenance':'locally-authored-and-weight-edited; no upstream pretrained checkpoint',
      'cpu_fallback':False,'npu_claimed':False,'process_started':False,'created_android_window':False,
      'grants_action_authority':False,'owner_sha256':binding['owner_sha256'],'display_id':binding['display_id'],
      'display_lease_sha256':lease_hash(binding),'background_generation':binding['generation'],
      'package_name':binding['package'],'original_task_deadline_elapsed_ms':binding['original_work_deadline_elapsed_ms']},
      'GPU_ORIGINAL_IDENTITIES')
    need(integer(v.get('owner_thread_id')) and v['owner_thread_id']>0
         and (thread is None or thread==v['owner_thread_id']),'GPU_ORIGINAL_THREAD')
    return v['owner_thread_id']

def observation(data,base,oid,binding,original_api):
    need(exact_id(oid),'OBSERVATION_ID')
    value=record(data,base+'observation-'+oid+'.json')
    original_api.same_scope(value,binding,True)
    need(value.get('observation_id')==oid,'OBSERVATION_FILENAME')
    for key in ('window_before','window_after'):
        window=value.get(key)
        fields(window,{'schema':'hepta.profile-window-ownership.v1','generation':binding['generation'],
          'target_identity_sha256':binding['target_sha256'],'display_id':binding['display_id'],
          'window_id':value['window_id'],'task_id':value['task_id_android'],'user_id':10,
          'full_uid':binding['target_uid'],'serialized_token_is_authority':False,'grants_action_authority':False},'ORIGINAL_OWNED_WINDOW_'+key)
        need(match(UUID,window.get('task_token_id')) and digest(window.get('proof_sha256'))
          and integer(window.get('expires_elapsed_ms')) and window['expires_elapsed_ms']>value['finished_elapsed_ms'],
          'OBSERVATION_WITHIN_ORIGINAL_WINDOW_PROOF')
    return value

def numeric_gpu_chain(data,terminal,binding,events,observe):
    """Join recorded GLES forwards to numeric proposals; never executes a model."""
    cleanup=terminal.get('model_cleanup');need(type(cleanup) is dict,'MODEL_CLEANUP')
    generation=cleanup.get('generation');need(exact_id(generation) and generation!=binding['task_id'],'MODEL_GENERATION')
    fields(cleanup,{'task_id':binding['task_id'],'cleanup_known':True,'receipt_valid':True,
      'process_started':False,'process_exit_observed':False,'exit_code':None},'MODEL_CLEANUP_NO_FAKE_PROCESS')
    need(digest(cleanup.get('receipt_sha256')),'MODEL_CLEANUP_SHA')
    need(type(events) is list and 1<=len(events)<=MAX_FORWARDS,'FORWARD_BOUND')
    base='files/hcsn-model-runs-v1/'+generation+'/'
    ready=record(data,base+'READY.json');thread=gpu_identity(ready,binding,generation)
    fields(ready,{'stage':'ready_after_actual_gpu_probe','gl_vendor':'Qualcomm','gl_renderer':'Adreno (TM) 830',
      'transition_shader_sha256':TRANSITION_SHADER,'head_shader_sha256':HEAD_SHADER,'probe_state_committed':False},'REAL_SHADER_READY')
    need(integer(ready.get('gl_major')) and integer(ready.get('gl_minor')) and (ready['gl_major'],ready['gl_minor'])>=(3,1),'GLES31')
    numeric(ready.get('probe'));need(ready['probe']['features']==[0]*31+[1] and ready['probe']['state_before']==[.5]*64,'UNCOMMITTED_PROBE')
    previous=ready.get('ready_elapsed_ms')
    need(integer(previous) and integer(ready.get('began_elapsed_ms')) and 0<=ready['began_elapsed_ms']<=previous
         <ready.get('request_deadline_elapsed_ms',-1)<=binding['original_work_deadline_elapsed_ms'],'READY_DEADLINE')
    times=[]
    for seq,event in enumerate(events,1):
        value=record(data,base+'FORWARD-%06d.json'%seq);gpu_identity(value,binding,generation,thread)
        fields(value,{'stage':'gpu_forward_completed','sequence':seq,'state_committed_by_this_provider':False},'FORWARD_SEQUENCE')
        n=value.get('numeric');numeric(n)
        for k,p in (('features','features'),('state_before','parent_state'),('state_after','next_state'),('heads','heads')):
            need(same(n[k],event.get(p)),'GPU_POLICY_JOIN_'+k)
        a,z=value.get('began_elapsed_ms'),value.get('completed_elapsed_ms');deadline=value.get('request_deadline_elapsed_ms')
        need(integer(a) and integer(z) and integer(deadline) and previous<=a<=z<deadline
             and deadline==event.get('original_deadline_elapsed_ms')<=binding['original_work_deadline_elapsed_ms'],'FORWARD_ORIGINAL_DEADLINE')
        previous=z;times.append((a,z))
        fields(event,{'task_id':binding['task_id'],'checkpoint_sha256':CHECKPOINT,'edit_epoch':1,
          'same_parent_state_for_all_candidates':True,'grants_input_authority':False},'NUMERIC_EVENT_SCOPE')
        need(integer(event.get('elapsed_nanos')) and event['elapsed_nanos']>0,'GPU_ELAPSED_TIME')
        ax=observe(event.get('observation_id'))
        need(ax['graph_sha256']==event.get('graph_sha256') and ax['finished_elapsed_ms']<=a
             and deadline<=ax['finished_elapsed_ms']+1500,'FRESH_REAL_AX_FORWARD')
    clean=record(data,base+'GPU-CLEANUP.json',cleanup['receipt_sha256']);gpu_identity(clean,binding,generation,thread)
    fields(clean,{'stage':'gpu_cleanup_completed','gl_initialization_attempted':True,'gl_ready_observed':True,
      'gl_cleanup_known':True,'forward_count':len(events),'model_slot_release_permitted_by_cleanup':True,
      'process_exit_observed':False},'REAL_GPU_CLEANUP')
    need(integer(clean.get('ended_elapsed_ms')) and clean['ended_elapsed_ms']>=previous,'CLEANUP_AFTER_FORWARD')
    return {'generation':generation,'forward_count':len(events),'owner_thread_id':thread,'times':times,
      'checkpoint_sha256':CHECKPOINT,'edit_epoch':1,'cpu_fallback':False,'old_llm_used':False,'npu_claimed':False}
