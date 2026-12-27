"""Package frozen source and static review artifacts; no candidate execution."""
import ast
import difflib
from hashlib import sha256,sha1
import json
from pathlib import Path

BASE=Path('/workspace/scratch/29c21622cfa1')
ROOT=BASE/'repo_audit_range_generate_group_v3'
SRC=ROOT/'source';META=ROOT/'metadata'
OLD=BASE/'repo_audit_range_generate_recovered_v2'

def canonical(value):return (json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode()
def pin(raw):return {'bytes':len(raw),'sha256':sha256(raw).hexdigest()}
def load(path):return json.loads(path.read_bytes())
def write(path,value):path.write_bytes(canonical(value))
def desc(path):return {'path':str(path),**pin(path.read_bytes())}
def gitblob(raw):return sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()

all_source={p.name:p.read_bytes() for p in sorted(SRC.iterdir()) if p.name!='SOURCE_MANIFEST.json'}
assert all(len(raw)<1024**2 for raw in all_source.values()) and len(all_source)==54
manifest={'schema':'natural400.ranged-generate-score.source.v3',
    'members':[{'path':name,**pin(raw)} for name,raw in all_source.items()]}
write(SRC/'SOURCE_MANIFEST.json',manifest)
all_source['SOURCE_MANIFEST.json']=(SRC/'SOURCE_MANIFEST.json').read_bytes()
mf=pin(all_source['SOURCE_MANIFEST.json'])
assert sum(map(len,all_source.values()))<2*1024**2
assert len(all_source)==55

plan=load(SRC/'PLAN_FIXED.json')
request=load(BASE/'repo_audit_range_generate_recovered_artifacts_v2/OPERATOR_REQUEST_TEMPLATE.json')
request['args'][3]=plan['source_root']+'/execute_range_generate_score.py'
request['args'][request['args'].index('--source-manifest')+1]=mf['sha256']
request['args'][request['args'].index('--authorization')+1]=plan['workspace']+'/ROOT_ACTUAL_PUBLICATION.json'
request['args'][request['args'].index('--inputs')+1]=plan['workspace']+'/INPUT_BINDING.root.json'
request['cwd']=plan['source_root'];request['idempotency_key']=plan['normal_h_idempotency_key']
assert (request['timeout_seconds'],request['cpu_quota_percent'],request['memory_max_bytes'],request['nice'])==(450,100,3221225472,15)
assert request['args'][:3]==['-I','-S','-B']
write(META/'OPERATOR_REQUEST_TEMPLATE.json',request)

actual_input=(BASE/'repo_audit_generation_v2_first_failure/launch/INPUT_BINDING.root.json').read_bytes()
assert pin(actual_input)=={'bytes':14714,'sha256':'c55069cc2534f20bd865f00af96152663d0e02fda78952cf07623944bde270c1'}
assert load(BASE/'repo_audit_generation_v2_first_failure/launch/INPUT_BINDING.root.json')['schema']=='natural400.ranged-generate-score.inputs.v2'
(META/'INPUT_BINDING.proposed.json').write_bytes(actual_input)
write(META/'INPUT_REUSE_SCOPE.json',{
    'scope':'Exact already accepted public encoder/owner input from V2. Reuse is proposed, not new execution authority.',
    'input':pin(actual_input),'previous_failed_generation_job':'1a2b4f9d842-d253-37154',
    'successful_encoder_job':'1a2b4e3cb43-d253-36c8a',
    'successful_encoder_source_commit':'201f25288362cef2a6ec49e26c77b6c68ea84289',
    'source_input_values_recomputed':False,'target_bodies_read':0,
    'root_must_authorize_new_v3_publication_and_input':True})

old_source={p.name:p.read_bytes() for p in sorted(OLD.iterdir())}
unchanged=[];changed=[];added=[]
for name,raw in sorted(all_source.items()):
    if name not in old_source:added.append({'path':name,**pin(raw)})
    elif raw==old_source[name]:unchanged.append({'path':name,**pin(raw)})
    else:changed.append({'path':name,'before':pin(old_source[name]),'after':pin(raw)})

def patch(names):
    out=[]
    for name in sorted(names):
        before=old_source.get(name,b'').decode('utf-8').splitlines(keepends=True)
        after=all_source[name].decode('utf-8').splitlines(keepends=True)
        out.extend(difflib.unified_diff(before,after,fromfile='v2/'+name if name in old_source else '/dev/null',tofile='v3/'+name))
    return ''.join(out).encode()

changed_names={r['path'] for r in changed}|{r['path'] for r in added}
qualified={'n4_meter.py','n4_retention.py','n4_return_pack.py','n4_return_reader.py'}
wiring={name for name in changed_names if name.endswith('.py')}-qualified-{'range_recovered_prior.py'}
(META/'STORAGE_WIRING.patch').write_bytes(patch(wiring))
(META/'QUALIFIED_STORAGE_REPLACEMENT.patch').write_bytes(patch(qualified))
(META/'FULL_V2_TO_V3.patch').write_bytes(patch(changed_names))
admission_patch=patch({'range_recovered_prior.py'})
assert admission_patch==(META/'MINIMAL_ADMISSION_FIX.patch').read_bytes()

static=load(META/'STATIC_CONTRACT_CHECKS.json')
assert static['passed'] is True and static['ast_compiled']==37 and static['candidate_modules_imported']==0
for r in next(c for c in static['checks'] if c['name']=='37_python_ast_compile_only')['details']:
    assert pin(all_source[r['path']])=={k:r[k] for k in ('bytes','sha256')}
for name,raw in all_source.items():
    if name.endswith('.py'):compile(ast.parse(raw,filename=name),name,'exec',dont_inherit=True)
source_rows=[{'path':name,**pin(raw),'git_blob_sha1':gitblob(raw)} for name,raw in sorted(all_source.items())]
write(META/'SOURCE_IDENTITIES.json',{'schema':'natural400.generation-v3.source-identities.v1',
    'members':source_rows,'member_count':55,'python_count':37,'source_manifest':mf})

review={
    'schema':'natural400.generation-v3.review-map.v1','state':'SOURCE_ONLY_LOCAL_STATIC_COMPLETE',
    'source_manifest':mf,'previous_generation_source_manifest':pin(old_source['SOURCE_MANIFEST.json']),
    'previous_generation_source_commit':'8fc6244e763113d21e8841114b7e8a694e8d6f90',
    'previous_failed_generation_job':'1a2b4f9d842-d253-37154',
    'previous_failed_archive':{'bytes':2267547,'sha256':'8c86f27822b9db372bd67942bfbf9d19c84553df0de05856697f136510f33dd1'},
    'unchanged':unchanged,'changed':changed,'added':added,
    'review_order':['MINIMAL_ADMISSION_FIX.patch','GROUP_STORAGE_CONTRACT.json','STORAGE_WIRING.patch',
                    'run_range_generate_score.py','range_group_storage.py','execute_range_generate_score.py',
                    'PLAN_FIXED.json','STATIC_CONTRACT_CHECKS.json'],
    'separate_changes':{
        'historical_admission':{'file':'range_recovered_prior.py','patch':pin(admission_patch),
            'scope':'Only exact actual old receipt phase_finalization row; all control/source/archive pins unchanged.'},
        'qualified_replacement':sorted(qualified),
        'new_wiring':sorted(wiring),
        'new_profile_metadata':[n for n in sorted(changed_names) if not n.endswith('.py')]},
    'success_boundary':'All complete typed generation captures plus192 hard payloads are verified after GROUP_CLOSE before80 private reads. Return/recorded/durable counters remain separate until actual final ACK.',
    'unchanged_science':'48bundles192payloads; generation560+18r/scoring176; same parameters, inputs, arms, tariffs and numerical modules.',
    'unchanged_resources':{k:plan[k] for k in ('work_seconds','cpu_seconds','child_wait_seconds','normal_seconds',
        'normal_memory_bytes','child_memory_bytes','outer_memory_bytes','generation_return_bytes',
        'scoring_return_bytes','output_bytes','prefix_bytes','archive_bytes','free_bytes')},
    'new_storage_counts':{'captures':'1723+36r','events':4,'frames':'1727+36r','max_frames':2303},
    'qualification_replays':0,'new_model_or_generation_or_scoring_calls':0,'new_target_reads':0,
    'local_static_checker_history':[
        {'path':'STATIC_FIRST_ATTEMPT.json',**pin((META/'STATIC_FIRST_ATTEMPT.json').read_bytes())},
        {'path':'STATIC_SECOND_ATTEMPT.json',**pin((META/'STATIC_SECOND_ATTEMPT.json').read_bytes())},
        {'path':'STATIC_CONTRACT_CHECKS.json',**pin((META/'STATIC_CONTRACT_CHECKS.json').read_bytes())}],
    'remote_materialization_or_normal_static_job':None,
    'actual_publication_or_execution_authorized':False,
    'remaining_risks':plan['completion_risks']}
write(META/'REVIEW_MAP.json',review)

packet={
    'schema':'natural400.generation-v3.source-packet.v1','state':'SOURCE_ONLY',
    'workspace':plan['workspace'],'source_root':plan['source_root'],'output':plan['output'],
    'source_manifest_sha256':mf['sha256'],'source_count':55,'python_count':37,
    'files':{name:raw.decode('utf-8') for name,raw in sorted(all_source.items())},
    'operator_request_template':request,'review':review,
    'metadata':{p.name:p.read_text() for p in sorted(META.iterdir()) if p.is_file()},
    'candidate_imports':0,'new_scientific_execution':0,'target_body_reads':0,
    'requires_root_review_publication_and_separate_actual_authority':True}
write(ROOT/'SOURCE_PACKET.json',packet)

# Bounded publication fragments preserve exact UTF-8 bytes and reassembly hashes.
delivery={'source/'+n:b for n,b in sorted(all_source.items())}
delivery.update({'metadata/'+p.name:p.read_bytes() for p in sorted(META.iterdir()) if p.is_file()})
fragments=[]
for name,raw in delivery.items():
    text=raw.decode('utf-8');parts=[text[i:i+10000] for i in range(0,len(text),10000)] or ['']
    for i,part in enumerate(parts):
        fragments.append({'path':name,'part_index':i,'part_count':len(parts),
                          'full_identity':pin(raw),'text':part})
groups=[];chunk=[]
for fragment in fragments:
    trial={'schema':'exact-utf8-publication-fragments.v1','fragments':chunk+[fragment]}
    if chunk and len(canonical(trial))>60000:
        groups.append(chunk);chunk=[]
    chunk.append(fragment)
if chunk:groups.append(chunk)
index=[]
for i,group in enumerate(groups,1):
    path=ROOT/('PUBLICATION_GROUP_%02d.json'%i)
    write(path,{'schema':'exact-utf8-publication-fragments.v1','fragments':group})
    assert path.stat().st_size<=60000
    index.append(desc(path))
write(ROOT/'PUBLICATION_INDEX.json',{'schema':'natural400.generation-v3.publication-index.v1',
    'source_manifest':mf,'groups':index,
    'files':[{'path':n,**pin(b),'git_blob_sha1':gitblob(b)} for n,b in sorted(delivery.items())],
    'source_only':True,'original_v2_unchanged':True})

ready={'schema':'natural400.generation-v3.source-ready.v1','source_packet':desc(ROOT/'SOURCE_PACKET.json'),
    'source_root_local':str(SRC),'source_manifest':desc(SRC/'SOURCE_MANIFEST.json'),
    'source_count':55,'python_count':37,'publication_index':desc(ROOT/'PUBLICATION_INDEX.json'),
    'static_contract_checks':desc(META/'STATIC_CONTRACT_CHECKS.json'),
    'review_map':desc(META/'REVIEW_MAP.json'),'operator_template':desc(META/'OPERATOR_REQUEST_TEMPLATE.json'),
    'proposed_input':desc(META/'INPUT_BINDING.proposed.json'),
    'separate_admission_fix':desc(META/'MINIMAL_ADMISSION_FIX.patch'),
    'storage_wiring_patch':desc(META/'STORAGE_WIRING.patch'),
    'full_patch':desc(META/'FULL_V2_TO_V3.patch'),
    'remote_workspace':plan['workspace'],'remote_materialized':False,'remote_static_job':None,
    'new_science':0,'targets_opened':0,'new_qualification_cases':0,
    'root_publication_and_execution_still_required':True}
write(ROOT/'READY_HANDOFF.json',ready)
print(json.dumps({'ready':desc(ROOT/'READY_HANDOFF.json'),'packet':ready['source_packet'],
                 'source_manifest':mf,'groups':len(groups),'source_count':55,'python_count':37}))
