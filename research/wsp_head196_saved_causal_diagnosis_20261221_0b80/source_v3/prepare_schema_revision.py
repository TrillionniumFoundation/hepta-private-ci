"""Prepare a schema-only v3 source/manifest revision; no scientific arrays or diagnostics."""
from pathlib import Path
import ast,hashlib,json,os,time,zipfile
ROOT=Path(__file__).resolve().parent
OLD=Path('/home/qian-qi/wsp0b80-head196-saved-diagnosis-preparation-v2')
EVENT=Path('/home/qian-qi/wsp0b80-head196-saved-causal-diagnosis-v2')
ARCHIVE=Path('/home/qian-qi/wsp0b80-ownc-head196-completed-archive-20261221/Hepta_OwnC_Head196_Complete_Comparison_20261221_0b80.private.zip')
EXPECTED_PROTOCOL='c2f5f5b1e03d6a451493ed56d2505bf09f66e036de3c93574df9d0ee1baaadbc'
EXPECTED_ARCHIVE='0576c1d712ce8b852742250d255b7dd4a9e111121a8a59cddce72fdc6f1c4641'
def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def jb(v):return (json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def put(name,b):
 p=ROOT/name;p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 return pin(b)
def main():
 started,cpu=time.monotonic(),time.process_time();os.umask(0o077)
 oldraw=(OLD/'PROTOCOL_V2_DRAFT.json').read_bytes();assert pin(oldraw)['sha256']==EXPECTED_PROTOCOL
 protocol=json.loads(oldraw);put('retained_v2/PROTOCOL_V2_DRAFT.json',oldraw)
 oldman=(OLD/protocol['input_manifest']['path']).read_bytes()
 assert pin(oldman)=={k:protocol['input_manifest'][k] for k in ('bytes','sha256')}
 manifest=json.loads(oldman);before=json.loads(oldman);put('retained_v2/INPUT_MANIFEST_DRAFT.json',oldman)
 sources={}
 for name,identity in protocol['source_files'].items():
  b=(OLD/name).read_bytes();assert pin(b)==identity;put('retained_v2/'+name,b)
  if name=='causal_diagnostics.py':
   s=b.decode();needle="need(saved_summary['output_name']==case['output_name'],'evaluation case identity')"
   assert s.count(needle)==1
   s=s.replace(needle,needle+"\n baseline_summary=reader.json(case['baseline_summary'])\n need(baseline_summary['case_id']==case['case_id'] and baseline_summary['states']==n,'baseline summary case identity')")
   old="parse(bp[base]['calls']['exact'])"
   new="parse(baseline_summary['laws'][law][base]['calls']['exact'])"
   assert s.count(old)==1;s=s.replace(old,new);b=s.encode()
  ast.parse(b.decode(),filename=name);compile(b,name,'exec')
  sources[name]=put(name,b)
 retained=[]
 for p in sorted(EVENT.rglob('*')):
  if p.is_file():
   rel=str(p.relative_to(EVENT));b=p.read_bytes()
   retained.append(dict(name='retained_v2_event/'+rel,**put('retained_v2_event/'+rel,b)))
 with ARCHIVE.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==EXPECTED_ARCHIVE
 z=zipfile.ZipFile(ARCHIVE);raw=z.read('ARCHIVE_INDEX.json')
 assert pin(raw)==dict(bytes=15339331,sha256='05eda96ab841a8122705347b10f42952ea0f4cb1562a835b0747fd1a56e1d553')
 index=json.loads(raw);logical=index['logical_files']
 def read_source_or_metadata(key):
  identity=logical[key];b=z.read('assets/'+identity['sha256']);assert pin(b)==identity
  return b
 declaration=json.loads(read_source_or_metadata('v3/EVALUATION_DECLARED_INPUTS.json'))
 by_source={v:k for k,v in index['source_paths'].items() if k.startswith('evaluation_inputs/')}
 ecase={c['output_name']:c for c in declaration['cases']};added=[]
 for case in manifest['cases']:
  path=ecase[case['output_name']]['summary'];key=by_source[path];ident=logical[key]
  assert ident==declaration['declared_inputs'][path]
  if key not in manifest['files']:added.append(dict(key=key,**ident))
  else:assert manifest['files'][key]==ident
  manifest['files'][key]=ident;case['baseline_summary']=key
 assert len(added)==305 and len(manifest['cases'])==305
 stripped=json.loads(json.dumps(manifest))
 for c in stripped['cases']:del c['baseline_summary']
 for e in added:del stripped['files'][e['key']]
 assert stripped==before
 manifest['schema_revision']='baseline-summary-call-binding-v3'
 mraw=jb(manifest);mpin=put('INPUT_MANIFEST_V3.json',mraw)
 producer=read_source_or_metadata('v3/evaluate_heads.py')
 producer_pin=put('source_references/head196_evaluate_heads.py',producer)
 old_producer=Path('/tmp/wsp0b80-six-arm-rog-v1/evaluate.py').read_bytes()
 assert pin(old_producer)==dict(bytes=12671,sha256='07ac1c04718b0c4fca7eda23dd7c4d34891b1b163103a6ebb0d36787e2ff7d97')
 old_producer_pin=put('source_references/baseline_six_arm_evaluate.py',old_producer)
 causal_old=(OLD/'causal_diagnostics.py').read_text();causal_new=(ROOT/'causal_diagnostics.py').read_text()
 def funcs(t):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(t).body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
 a,b=funcs(causal_old),funcs(causal_new);assert a.keys()==b.keys()
 changed=[k for k in a if a[k]!=b[k]];assert changed==['analyze_case']
 protocol.update(revision='baseline-schema-v3',status='PREPARED_SCHEMA_REVISION_AWAITING_STRUCTURE_QUALIFICATION_AND_ROOT_REVIEW',
  source_files=sources,input_manifest=dict(path='INPUT_MANIFEST_V3.json',**mpin),
  prior_failed_job='1a29b2c666b-d253-6b2f',prior_failed_protocol_sha256=EXPECTED_PROTOCOL,
  earlier_failed_job='1a29b1bd508-d253-6a56',
  schema_correction=dict(baseline_calls='saved baseline SUMMARY laws/law/base/calls/exact',
    original_candidate_PMF_schema_unchanged=True,new_baseline_summaries=305,
    same_original_archive=True,new_model_or_policy_values=0,
    prior_partial_state_computation_must_be_counted=True))
 pp=put('PROTOCOL_V3_DRAFT.json',jb(protocol))
 diff=dict(unchanged_modules=[k for k in sources if k!='causal_diagnostics.py'],changed_functions=changed,
  active_sources=sources,old_protocol=pin(oldraw),new_protocol=pp,old_manifest=pin(oldman),new_manifest=mpin,
  added_baseline_summary_refs=added,all_preexisting_manifest_refs_and_cases_unchanged=True,
  mathematical_contract_thresholds_and_resources_unchanged=True,source_references=dict(head196=producer_pin,baseline=old_producer_pin),
  retained_v2_event_files=retained,scientific_arrays_opened=0,scientific_modules_imported=0,
  science_calls=0,preparation_CPU_seconds=time.process_time()-cpu,preparation_wall_seconds=time.monotonic()-started)
 dp=put('SCHEMA_REVISION_DIFF.json',jb(diff))
 print(json.dumps(dict(protocol=pp,manifest=mpin,diff=dp,added_refs=len(added),source_files=sources,
  first_case={k:manifest['cases'][0][k] for k in ('output_name','case_id','states','baseline_summary')},
  CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-started,science_calls=0)),flush=True)
if __name__=='__main__':main()
