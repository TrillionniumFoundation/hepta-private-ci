"""Byte-only preparation of a fixed64 original-AST baseline qualification."""
from pathlib import Path
import ast,hashlib,json,os

ROOT=Path('/tmp/wsp0b80-confirm64-original-ast-v2')
OLD=Path('/tmp/wsp0b80-six-arm-confirm64-rog-v1')
DIAG=Path('/tmp/wsp0b80-ownc-head196-producer-diagnostic-v1')
MANIFESTS={
 'CANDIDATE_INPUT_MANIFEST.json':(72373,'96991d7f2187c2607735a7afdfa3e6416e3deb83536782c20c6657758d47f2db'),
 'EVALUATION_INPUT_MANIFEST.json':(22885,'b9d40d764cda85a4e1558be3532ae6904b7b3a87b01ba0a49399030bfce39a1b'),
 'evaluation/OUTPUT_MANIFEST.json':(386809,'910b689df9e234a7d3338dd1d35007a4b776298e4c8e003e6791763e711f5ccf'),
 'actor/OUTPUT_MANIFEST.json':(43268,'28d191158e99b24d6389ebb9cdd51918fd7ebd0a4f00db3b846ab4d9dde64943'),
 'FRESH_PROTOCOL_FROZEN.json':(7367,'a714c7bbd11135c36fcad90563dea62dd31924fabb58b5aac2b9ebd34a31b203')}
def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def jb(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def safe(name):
 p=Path(name);assert not p.is_absolute() and '..' not in p.parts and str(p)==name;return p
def read(source,identity):
 b=source.read_bytes();assert pin(b)==identity,str(source);return b
def save(name,b):
 f=ROOT/safe(name);f.parent.mkdir(parents=True,exist_ok=True)
 with f.open('xb') as out:out.write(b);out.flush();os.fsync(out.fileno())
 return pin(b)
def main():
 assert Path(__file__).resolve().parent==ROOT and not (ROOT/'INPUT_MANIFEST.json').exists()
 assert not (ROOT/'actor').exists() and not (ROOT/'comparison').exists()
 data={};files={};origins={}
 for name,(size,sha) in MANIFESTS.items():
  b=read(OLD/safe(name),dict(bytes=size,sha256=sha));dest='provenance/'+name
  files[dest]=save(dest,b);origins[dest]=str(OLD/name);data[name]=json.loads(b)
 cm=data['CANDIDATE_INPUT_MANIFEST.json'];em=data['EVALUATION_INPUT_MANIFEST.json']
 om={x['name']:{k:x[k] for k in ('bytes','sha256')} for x in data['evaluation/OUTPUT_MANIFEST.json']}
 am={x['name']:{k:x[k] for k in ('bytes','sha256')} for x in data['actor/OUTPUT_MANIFEST.json']}
 assert cm['schema']=='six-arm-allowed-input-v1' and em['schema']=='six-arm-evaluation-input-v1'
 assert len(cm['cases'])==len(em['cases'])==64 and sum(c['states'] for c in cm['cases'])==28811
 assert len({c['output_name'] for c in cm['cases']})==64
 eval_cases={c['output_name']:c for c in em['cases']};cases=[];refs={}
 def copied(source,name,identity):
  b=read(source,identity);files[name]=save(name,b);origins[name]=str(source)
  if name.endswith('.py'):compile(ast.parse(b,filename=name),name,'exec')
 def reference(source,identity):
  key=str(source);assert key not in refs or refs[key]==identity;refs[key]=identity;return key
 for a in ('e6','r3'):
  name='allowed/'+a+'.json.gz';copied(OLD/name,name,cm['inputs'][name])
 assert files['allowed/e6.json.gz']['sha256']=='e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4'
 assert files['allowed/r3.json.gz']['sha256']=='90bfccc4a25c7facf56fa960f6cd613ee994602a7ed7cc97b3e9ec8ea80b1aff'
 for name in ('pinned/joint_deploy.py','pinned/joint_task.py','pinned/legacy_task.py','event_io.py','exact_graph.py','value_core.py'):
  copied(OLD/name,name,cm['inputs'][name])
 copied(DIAG/'io_contract.py','io_contract.py',dict(bytes=1390,sha256='2a2c928fe86f050b91afc34974088b6a564f09f00cde69339cdadd65e8a2044e'))
 copied(DIAG/'inputs/ORIGINAL_NUMERIC_PROFILE.json','allowed/ORIGINAL_NUMERIC_PROFILE.json',dict(bytes=1547,sha256='184e362b2f4514bbf97f27f2ca5b90d91ed812b68c5f2e65012201d5be8beba8'))
 copied(DIAG/'actual/RESULT.json','provenance/FIRST368_RESULT.json',dict(bytes=4459,sha256='91a0ef402ff182d6a2763ac724004186afc520c9559c4129db78ef7673059d47'))
 for ordinal,c in enumerate(cm['cases']):
  name=c['output_name'];assert c['ordinal']==ordinal and name==f'confirmation_{ordinal:03d}'
  e=eval_cases[name];common=('case_id','output_name','ordinal','group','split','states')
  assert all(c[k]==e[k] for k in common) and c['group']=='new_confirmation64'
  target='allowed/'+name+'/WORLD.json.gz';copied(OLD/safe(c['world']),target,cm['inputs'][c['world']])
  row={k:c[k] for k in common};row.update(world=target,old_forward={},old_actions={},old_evaluation={})
  row['raw_world']=reference(OLD/safe(e['world']),em['inputs'][e['world']])
  row['old_summary']=reference(OLD/'evaluation'/name/'SUMMARY.json',om[name+'/SUMMARY.json'])
  for a in ('e6','r3'):
   row['old_forward'][a]=reference(OLD/safe(c['forward'][a]),cm['inputs'][c['forward'][a]])
   row['old_actions'][a]=reference(OLD/safe(c['actions'][a]),cm['inputs'][c['actions'][a]])
   row['old_evaluation'][a]={}
   for law in ('learned','independent'):
    entry={}
    for field,suffix in (('legacy','LEGACY_VALUES'),('canonical','CANONICAL_VALUES'),('pmf','COMPLETE_PMF')):
     relative=name+'/'+a+'_'+law+'_'+suffix+'.json.gz'
     entry[field]=reference(OLD/'evaluation'/relative,om[relative])
    row['old_evaluation'][a][law]=entry
  cases.append(row)
 assert [c['split'] for c in cases].count('iid')==[c['split'] for c in cases].count('ood')==32
 old_actor=reference(OLD/'actor/RESULT.json',am['RESULT.json'])
 assert refs[old_actor]==dict(bytes=68302,sha256='9612c8f0b97c02419fda5d6656f384bcca6b593e91ecdbd4fa62685cb7f86ce3')
 old_evaluation=reference(OLD/'evaluation/RESULT.json',om['RESULT.json'])
 allowed=dict(schema='hepta.originalast64.allowed-input.v1',files=files,origins=origins,cases=cases,
  worlds=64,states=28811,Actor_calls_planned=57622,model_sha256={a:files['allowed/'+a+'.json.gz']['sha256'] for a in ('e6','r3')},
  dependency_roots=cm['dependency_read_directories'],old_reference_files_opened=False)
 comparison=dict(schema='hepta.originalast64.declared-comparison.v1',files=refs,
  old_actor_result=old_actor,old_evaluation_result=old_evaluation,
  all_reference_payload_reads_after_complete_new_Actor_seal=True,
  worlds_with_any_parent_action_change='evaluate both parents under both fixed laws; no old value reuse in that world',
  worlds_with_both_action_arrays_equal='reuse pinned old legacy/canonical values and complete economic PMF; same E6 reference also preserves firsthit semantics')
 a=save('INPUT_MANIFEST.json',jb(allowed));b=save('DECLARED_COMPARISON_INPUTS.json',jb(comparison))
 receipt=dict(input_manifest=a,declared_comparison=b,copied_files=len(files),copied_bytes=sum(x['bytes'] for x in files.values()),
  deferred_reference_files=len(refs),deferred_reference_bytes=sum(x['bytes'] for x in refs.values()),
  world_count=64,states_from_preexisting_manifest=28811,NumPy_imports=0,Actor_calls=0,teacher=0,fit=0,DP=0,new_worlds=0,
  scope='byte copying and metadata only; old64 forward/action/value/PMF payloads not opened')
 save('PREPARATION_RECEIPT.json',jb(receipt));print(json.dumps(receipt),flush=True)
if __name__=='__main__':main()
