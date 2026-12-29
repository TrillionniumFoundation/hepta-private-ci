"""Root verification of the minimal constructor-hook revision and original static evidence."""
from pathlib import Path
import ast, hashlib, json, struct, zipfile
B=Path(__file__).resolve().parents[1];P=B/'runtime_hia_numeric_dispatch_profile_v3';O=Path(__file__).resolve().parent
OLD=B/'runtime_hia_numeric_dispatch_profile_v2';checks=0
def check(v,label):
 global checks
 if not v:raise ValueError(label)
 checks+=1
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def read(p):return json.loads(p.read_bytes())
def tool(p):
 d=read(p);check(not d.get('isError'),'tool result '+p.name)
 return d.get('structuredContent') or json.loads(next(x['text'] for x in d['content'] if x['type']=='text'))
def function(p,name):
 text=p.read_text();nodes=[x for x in ast.parse(text).body if isinstance(x,ast.FunctionDef) and x.name==name]
 check(len(nodes)==1,'single inherited function '+name);return ast.get_source_segment(text,nodes[0])
h=read(P/'READY_HANDOFF.json')
for name in ('source_packet','review_packet','compact','publication_index'):
 ref=h[name];check(pin(Path(ref['path']).read_bytes())=={k:ref[k] for k in ('bytes','sha256')},'handoff '+name)
index=read(P/'PUBLICATION_INDEX.json')
for ref in index['files']:
 check(pin(Path(ref['absolute_path']).read_bytes())=={k:ref[k] for k in ('bytes','sha256')},'publication '+ref['relative_path'])
packet=read(P/'FROZEN_SOURCE_PACKET.json')
for name,body in packet['files'].items():
 raw=(P/name).read_bytes();check(raw==body.encode() and pin(raw)==packet['file_identities'][name],'complete source '+name)
review=read(P/'ROOT_REVIEW_PACKET.json')
for name,body in review['files'].items():check((P/name).read_bytes()==body.encode() and pin(body.encode())==review['file_identities'][name],'review original '+name)
mf=read(P/'COMPACT_FILE_MANIFEST.json');expected=dict(mf['files']);expected['COMPACT_FILE_MANIFEST.json']=pin((P/'COMPACT_FILE_MANIFEST.json').read_bytes())
with zipfile.ZipFile(P/'SOURCE_AND_STATIC_COMPACT.zip') as z:
 names=z.namelist();check(len(names)==len(set(names))==304 and set(names)==set(expected),'complete compact inventory')
 for name in names:
  raw=z.read(name);check(pin(raw)==expected[name] and raw==(P/name).read_bytes(),'whole compact SHA/CRC/original '+name)
new=read(P/'worker_v6/SOURCE_MANIFEST.json');old=read(OLD/'worker_v5/SOURCE_MANIFEST.json')
nr={x['path']:{k:x[k] for k in ('bytes','sha256')} for x in new['members']};orr={x['path']:{k:x[k] for k in ('bytes','sha256')} for x in old['members']}
check(set(nr)==set(orr) and len(nr)==225,'complete same worker domain')
check([n for n in nr if nr[n]!=orr[n]]==['python/worker_ndu.py'],'only hook caller changed')
for n,r in nr.items():check(pin((P/'worker_v6'/n).read_bytes())==r,'worker manifest '+n)
host=P/'host_profile_v3';hostmf=read(host/'SOURCE_MANIFEST.json')
for n,r in hostmf['files'].items():check(pin((host/n).read_bytes())==r,'host manifest '+n)
inherit=ast.parse((host/'identity_inheritance.py').read_bytes());literals={}
for n in inherit.body:
 if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name):literals[n.targets[0].id]=ast.literal_eval(n.value)
before=(OLD/'worker_v5/python/worker_ndu.py').read_text();after=(P/'worker_v6/python/worker_ndu.py').read_bytes()
for prefix in ('DECLARATION','COUNTS'):
 a,b=literals['OLD_'+prefix],literals['NEW_'+prefix];check(before.count(a)==1,'single exact revision '+prefix);before=before.replace(a,b)
check(before.encode()==after,'exact two replacements and no other worker change')
for name in ('dispatch_environment','child_limits','validation_child_limits'):
 check(function(host/'run_dispatch.py',name)==function(OLD/'r2/host_profile_v2r2/run_dispatch.py',name),'tested environment or limits unchanged '+name)
check((host/'provenance/QUALIFIED_WORKER_MANIFEST.original.json').read_bytes()==(OLD/'worker_v5/SOURCE_MANIFEST.json').read_bytes(),'actual qualified worker manifest')
check((host/'provenance/QUALIFIED_HOST_MANIFEST.original.json').read_bytes()==(OLD/'r2/host_profile_v2r2/SOURCE_MANIFEST.json').read_bytes(),'actual qualified host manifest')
check((host/'provenance/QUALIFIED_RUN_DISPATCH.original.py').read_bytes()==(OLD/'r2/host_profile_v2r2/run_dispatch.py').read_bytes(),'actual qualified host caller')
raw=(P/'INITIAL_MIX.original.f64le').read_bytes();mix=struct.unpack('<8d',raw)
check(pin(raw)=={'bytes':64,'sha256':'d5afd26688f980cff80a3e6f5f5ec44f5f0dd70b92d1264c9272d83b634884db'} and all(0<x<1 for x in mix),'exact interior initial mixture')
profile=read(host/'HOST_PROFILE.template.json');check(profile['initial_mode']=='trainable_mixture','only reviewed initial mode')
counts=read(P/'EXPECTED_CALLS.source_analysis.json')
check(sum(counts.values())==610,'source expected named calls')
for name in ('worker_owner','input_owner','head_owner','walsh_initial_owner','readout_owner','learned_core_owner'):
 check(counts[name]==1,'all nested owner counts '+name)
peer=read(P/'INDEPENDENT_CONSTRUCTOR_REVIEW.original.json');check(peer['additional_missing_factory_labels_beyond_reported_three']==[],'peer inspected whole factory closure')
check(peer['current_registration_mode']=='trainable_mixture' and len(peer['conditional_domain_limits'])==2,'conditional endpoints explicitly separated')
check(read(P/'failure_v2/root_review/ROOT_FAILURE_REVIEW.json')==read(B/'root_runtime_numeric_actual_v2/ROOT_FAILURE_REVIEW.json'),'original actual V2 failure retained')
check(read(B/'root_runtime_numeric_v2_review/ROOT_REVIEW.json')['passed'],'prior actual normal qualification root review')
status=tool(O/'STATUS_ROOT.tool.json');logs=tool(O/'LOGS_ROOT.tool.json');info=tool(O/'SOURCE_ARCHIVE_ROOT.tool.json')
check(status['job_id']==logs['job_id']==h['actual_static']['job_id']=='1a2b619df14-d253-3a954','same actual source-only normal')
check(status['state']=='succeeded' and status['exit_code']==0 and status['output_complete'] and status['output_durable'],'source preparation durable success')
for n,size in [('stdout',556),('stderr',0)]:
 d=logs[n];raw=bytes.fromhex(d['bytes_hex']);check(d['offset']==0 and d['next_offset']==d['size']==len(raw)==size and d['eof'],'complete original '+n)
 check(raw==(P/'normal_static'/(n+'.original')).read_bytes(),'source-only original normal bytes '+n)
 check(status['log_bytes'][n]=={'seen':size,'stored':size} and status['log_synced'][n] and not status['log_truncated'][n] and status['log_errors'][n] is None,'normal durability '+n)
check({'bytes':info['size'],'sha256':info['sha256']}=={k:h['actual_static']['whole_archive'][k] for k in ('bytes','sha256')},'whole remote source archive identity')
actual=read(P/'normal_static/originals/STATIC_RESULT.json')
check(actual['passed'],'actual static report passed')
check(h['actual_static']['new_candidate_imports']==h['actual_static']['new_constructor_calls']==h['actual_static']['new_scientific_calls']==0,'only source AST preparation')
check(h['budget']['normal_seconds']==900 and h['budget']['worker_seconds']==600 and h['budget']['supervisor_seconds']==780 and h['budget']['unchanged'],'fixed inherited resource budget')
out={'schema':'ndu.root-runtime-constructor-review.v1','passed':True,'checks':checks,'complete_source_files':len(packet['files']),
 'complete_compact_members':304,'source_packet':pin((P/'FROZEN_SOURCE_PACKET.json').read_bytes()),
 'worker_manifest':pin((P/'worker_v6/SOURCE_MANIFEST.json').read_bytes()),'host_manifest':pin((host/'SOURCE_MANIFEST.json').read_bytes()),
 'worker_changed_members':['python/worker_ndu.py'],'worker_unchanged_members':224,'exact_caller_replacements':2,
 'previous_normal_identity_qualification_inherited_with_original_source_bindings':True,'new_qualification_tests_or_science_replayed':0,
 'source_only_normal':status['job_id'],'source_only_normal_success':True,
 'declared_scientific_named_calls':610,'declared_captures':1111,'declared_events':322,'declared_frames':1433,
 'all_declared_counts_remain_predictions_until_actual_execution':True,'old_scientific_V1_and_V2_status':'FAILED',
 'remote_static_archive_full_SHA_checked_members_not_downloaded_by_root':True,
 'ready_for_source_publication_and_one_scientific_execution':True,'current_scientific_execution_started':False,
 'scope':'Exact original trainable_mixture owner with eight strict interior mix words; no legacy or zero endpoint admission.'}
with (O/'ROOT_REVIEW.json').open('x') as f:f.write(json.dumps(out,ensure_ascii=False,indent=2,sort_keys=True)+'\n')
print(json.dumps(out,ensure_ascii=False))
