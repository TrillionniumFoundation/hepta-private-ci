"""Copy pinned allowed data only after the original-AST64 qualification."""
from pathlib import Path
import collections,hashlib,json,os
ROOT=Path(__file__).resolve().parent
OLD=Path('/tmp/wsp0b80-ownc-head196-rog-v1')
QUAL=Path('/tmp/wsp0b80-confirm64-original-ast-v2')
PINNED=('checked_replay.py','legacy_task.py','joint_task.py','joint_deploy.py')
def jb(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def read(p,identity=None):
 b=p.read_bytes()
 if identity is not None:assert pin(b)==identity,str(p)
 return b
def save(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 return pin(b)
def main():
 assert ROOT==Path('/tmp/wsp0b80-ownc-head196-rog-v2')
 save(ROOT/'PREPARE_ONCE.lock',b'copy/hash only; original-AST64 qualification required\n')
 binding=json.loads(read(ROOT/'QUALIFICATION_BINDING.json'))
 assert binding['root']==str(QUAL) and binding['protocol_sha256']=='e98e9725633dcc48dfc446f576c39adc52fdd7b82363fa11a210cf99ca6155f9'
 metadata={name:read(QUAL/name,identity) for name,identity in binding['metadata'].items()}
 event=json.loads(metadata['execution/EVENT_RESULT.json']);terminal=json.loads(metadata['execution/TERMINAL_RESOURCE_CHECK.json'])
 assert event['completed'] and event['resource_qualified'] and terminal['resource_qualified']
 assert event['source_protocol_sha256']==binding['protocol_sha256']
 seal=json.loads(metadata['comparison/SEALED_QUALIFIED_BASELINES.json'])
 indexraw=metadata['comparison/QUALIFIED_BASELINE_INPUTS.json'];index=json.loads(indexraw)
 assert pin(indexraw)=={k:seal['qualified_inputs'][k] for k in ('bytes','sha256')}
 assert index['schema']=='hepta.originalast64.qualified-baselines.v1' and index['worlds']==64 and index['states']==28811
 assert index['all_baseline_outputs_use_original_AST_actions'] and index['Actor_calls']==57622
 assert index['source_protocol_sha256']==seal['source_protocol_sha256']==binding['protocol_sha256']
 qualified={c['output_name']:c for c in index['cases']};assert len(qualified)==64
 # Bind the successful durable H terminal and its exact post-fsync receipt.
 def unwrap(x):return x.get('structuredContent') or json.loads(x['content'][0]['text'])
 receipt_ref=binding['scientific_completion_receipt']
 receipt=json.loads(read(ROOT/receipt_ref['name'],{k:receipt_ref[k] for k in ('bytes','sha256')}))
 durable=unwrap(receipt['terminal']);assert durable['state']=='succeeded' and durable['exit_code']==0
 assert durable['output_durable'] and durable['output_complete'] and not durable['automatic_retry']
 log=unwrap(receipt['logs']['value']);post=json.loads(bytes.fromhex(log['stdout']['bytes_hex']).splitlines()[-1])
 assert post['completed'] and post['resource_qualified'] and post['terminal_receipt']==pin(metadata['execution/TERMINAL_RESOURCE_CHECK.json'])
 assert post['output_bytes']==terminal['output_bytes']==15751512
 comparison=json.loads(metadata['comparison/RESULT.json'])
 assert comparison['completed'] and comparison['action_differences']==dict(e6=0,r3=0)
 assert comparison['counts']['worlds_reused']==64 and comparison['counts']['worlds_recomputed']==0
 manifests={}
 for phase,sealname in [('actor','SEALED_ORIGINAL_ACTORS.json'),('comparison','SEALED_QUALIFIED_BASELINES.json')]:
  s=json.loads(metadata[phase+'/'+sealname]);raw=metadata[phase+'/OUTPUT_MANIFEST.json'];assert pin(raw)==s['manifest']
  rows=json.loads(raw);manifests[phase]={x['name']:{k:x[k] for k in ('bytes','sha256')} for x in rows}
  assert len(rows)==len(manifests[phase])
 def qualified_ref(record,phase):
  relative=Path(record['path']).relative_to(QUAL/phase)
  assert '..' not in relative.parts
  identity={k:record[k] for k in ('bytes','sha256')}
  assert manifests[phase][str(relative)]==identity
  return Path(record['path']),identity
 oldraw=read(OLD/'INPUT_MANIFEST.json',binding['old_v1_input_manifest']);old=json.loads(oldraw)
 eraw=read(OLD/'EVALUATION_DECLARED_INPUTS.json',binding['old_v1_evaluation_declaration']);old_eval=json.loads(eraw)
 assert len(old['cases'])==305 and len(old['inputs'])==1229
 save(ROOT/'provenance/OLD_V1_INPUT_MANIFEST.json',oldraw)
 save(ROOT/'provenance/OLD_V1_EVALUATION_DECLARATION.json',eraw)
 for name,raw in metadata.items():save(ROOT/'provenance/qualification'/name,raw)
 copied={};origins={}
 def copy(source,destination,identity):
  assert destination not in copied
  raw=read(source,identity);copied[destination]=save(ROOT/destination,raw)
  origins[destination]=dict(source=str(source),**identity)
 for name in ['inputs/e6.json.gz']+['pinned/'+x for x in PINNED]:copy(OLD/name,name,old['inputs'][name])
 profile='inputs/ORIGINAL_NUMERIC_PROFILE.json'
 copy(QUAL/'allowed/ORIGINAL_NUMERIC_PROFILE.json',profile,dict(bytes=1547,sha256='184e362b2f4514bbf97f27f2ca5b90d91ed812b68c5f2e65012201d5be8beba8'))
 cases=[]
 for original in old['cases']:
  case=dict(original);name=case['output_name'];isnew=case['group']=='new_confirmation64'
  for key in ('world','teacher_graph','teacher_optimal'):copy(OLD/case[key],case[key],old['inputs'][case[key]])
  if isnew:
   q=qualified[name];assert q['states']==case['states'] and q['split']==case['split']
   assert {k:q['world'][k] for k in ('bytes','sha256')}==old['inputs'][case['world']]
   source,identity=qualified_ref(q['baselines']['e6']['forward'],'actor');copy(source,case['forward50'],identity)
   case['qualified_x85']='inputs/cases/'+name+'/QUALIFIED_E6_X85.f64le.gz'
   source,identity=qualified_ref(q['E6_X85'],'actor');copy(source,case['qualified_x85'],identity)
   case['head_producer']='original AST @; confirmation64 qualification v2'
  else:
   copy(OLD/case['forward50'],case['forward50'],old['inputs'][case['forward50']])
   case['head_producer']='original AST @; prior epoch241'
  cases.append(case)
 # Build deferred identities from metadata; never open evaluation payloads here.
 declared={};evaluation=[];old_cases={x['output_name']:x for x in old_eval['cases']}
 def declare(path,identity):
  path=str(path);assert path not in declared or declared[path]==identity
  declared[path]=identity;return path
 for case in cases:
  name=case['output_name'];old_ec=old_cases[name]
  if case['group']!='new_confirmation64':
   ec=old_ec;paths=[ec['world'],ec['summary']]
   for b in ('e6','r3'):
    paths.append(ec['baselines'][b]['actions'])
    for kind in ('legacy','canonical','pmf'):paths+=list(ec['baselines'][b][kind].values())
   for path in paths:declare(path,old_eval['declared_inputs'][path])
  else:
   q=qualified[name];ec=dict(output_name=name,source_root=str(QUAL),baselines={})
   assert q['raw_world']['path']==old_ec['world']
   rawpin={k:q['raw_world'][k] for k in ('bytes','sha256')}
   assert rawpin==old_eval['declared_inputs'][old_ec['world']]
   ec['world']=declare(q['raw_world']['path'],rawpin)
   path,identity=qualified_ref(q['summary'],'comparison');ec['summary']=declare(path,identity)
   for b in ('e6','r3'):
    bd={};path,identity=qualified_ref(q['baselines'][b]['actions'],'actor');bd['actions']=declare(path,identity)
    for kind in ('legacy','canonical','pmf'):
     bd[kind]={}
     for law in ('independent','learned'):
      path,identity=qualified_ref(q['baselines'][b][kind][law],'comparison');bd[kind][law]=declare(path,identity)
    ec['baselines'][b]=bd
  evaluation.append(ec)
 assert len(cases)==305 and sum(x['states'] for x in cases)==134211
 assert collections.Counter(x['group'] for x in cases)==dict(development177=177,previous_validation64=64,new_confirmation64=64)
 assert sum(x['states'] for x in cases if x['fit'])==76984
 assert all(x['fit']==(x['group']=='development177') for x in cases)
 assert len(copied)==1290 and len(declared)==4880
 common={k:v for k,v in copied.items() if not k.startswith('inputs/cases/')};fit_inputs=dict(common)
 for case in cases:
  if case['fit']:
   for key in ('world','forward50','teacher_graph','teacher_optimal'):fit_inputs[case[key]]=copied[case[key]]
 assert len(fit_inputs)==714
 for p in sorted((OLD/'prior_manifests').glob('*.json')):save(ROOT/'provenance/old_six_arm_manifests'/p.name,read(p))
 provenance=dict(old_six_arm_source_manifests=old['source_provenance'],
  prior241=dict(head_program='original NumpyPolicy AST @',cache_root='/tmp/wsp0b80-six-arm-rog-v1',unchanged_cached_forward_worlds=241),
  confirmation64=dict(head_program='original NumpyPolicy AST @',qualification_binding=pin(read(ROOT/'QUALIFICATION_BINDING.json')),
   qualified_index=pin(indexraw),complete_actor_calls=57622,new_forward_worlds=64,old_checked_actor_payload_not_used=True),
  teacher=dict(all_305_C_graph_and_optimal_payloads_unchanged=True,maxDP_recomputed=0,
   source='existing six-arm allowed own-table C evidence; separate from Actor arithmetic provenance'),
  all_305_original_AST_head_identity_required_at_execution=True,same_historical_process_or_epoch=False,
  independent_evaluation_payload_reads_during_preparation=0)
 manifest=dict(schema='hepta.own-c-head196.inputs.v2',cases=cases,inputs=copied,fit_inputs=fit_inputs,apply_inputs=copied,
  fit_worlds=177,fit_states=76984,audit_only_worlds=128,states=134211,new_worlds=0,all_worlds_previously_exposed=True,
  dependency_read_directories=old['dependency_read_directories'],source_provenance=provenance)
 declaration=dict(schema='hepta.own-c-head196.deferred-evaluation.v2',cases=evaluation,declared_inputs=declared,
  payload_not_opened_during_preparation=True,verify_and_read_only_after_all_seven_parameters_sealed=True,
  verify_and_read_only_after_all_305_action_tables_sealed=True,confirmation64_original_AST_qualified=True)
 mp=save(ROOT/'INPUT_MANIFEST.json',jb(manifest));ep=save(ROOT/'EVALUATION_DECLARED_INPUTS.json',jb(declaration))
 op=save(ROOT/'COPIED_INPUT_ORIGINS.json',jb(origins));save(ROOT/'PRODUCER_PROVENANCE.json',jb(provenance))
 result=dict(schema='hepta.own-c-head196.preparation.v2',input_manifest=mp,evaluation_declaration=ep,copied_input_origins=op,
  copied_files=len(copied),copied_bytes=sum(x['bytes'] for x in copied.values()),deferred_evaluation_files=len(declared),
  worlds=305,states=134211,Actor=0,hidden_reconstruction=0,fit=0,DP=0,teacher_maxDP=0,new_worlds=0,
  independent_evaluation_payload_reads=0,source_protocol_sha256=binding['protocol_sha256'])
 save(ROOT/'PREPARATION_RECEIPT.json',jb(result));print(json.dumps(result),flush=True)
if __name__=='__main__':main()
