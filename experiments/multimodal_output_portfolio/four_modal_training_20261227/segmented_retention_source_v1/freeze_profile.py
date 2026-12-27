"""Assemble source bytes/AST only; no candidate/fixture import or execution."""
import ast,hashlib,json,pathlib,zipfile
R=pathlib.Path(__file__).resolve().parent;W=R.parent
def raw(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def create(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b)
 if p.read_bytes()!=b:raise OSError('Complete source readback differs')
vendor=json.loads((R/'INHERITED_SOURCE_PINS.json').read_bytes())
origin=W/'ndu_four_modal_actuator_v2_runner/source/runner/mm4_archive.py'
vendor['files']['vendor/mm4_archive.py']={**pin(origin.read_bytes()),'source':str(origin.relative_to(W))}
for name,p in vendor['files'].items():
 b=(R/name).read_bytes()
 if pin(b)!={k:p[k] for k in ('bytes','sha256')} or b!=(W/p['source']).read_bytes():raise ValueError('Inherited source changed')
plan={'A':{'inputs':(74,2,0),'baseline_generation':(1028,158,0)},
 'B':{'targets':(22,3,0),'baseline_score':(463,9,39),'training':(59,51,0),'shared':(1491,164,39),'direct':(749,97,0),'summary':(1,1,0)}}
contract={'schema':'ndu.modal4.retention-contract.v1','state':'SOURCE_ONLY_NOT_EXECUTED',
 'numerical_core_modules_unchanged':11,'registry_types':27,
 'original_HN4GC04_caps':{'nodes_per_capture':250000,'captures':32768,'frames':200000,'group_frames':32,'group_bytes':8<<20,'frame_bytes_exclusive':64<<20,'store_bytes':3<<30},
 'logical_caps':{'nodes':1000000,'visits':16000000,'depth':128,'parts':512,'node_fragment_bytes':4<<20,'node_line_bytes':2<<20,'pool_bytes':16<<20,'pool_items':4096,'array_word_bytes':(16<<20)-65548,'integer_bits':4096,'small_projection_nodes':32768,'live_restore_nodes':1000000,'logical_returns_per_phase':8192},
 'pure8':{'cases':8,'checks':40,'case_check_counts':[10,5,4,3,6,3,3,6],'work_seconds':180,'child_wait_seconds':240,'normal_seconds':300,'CPU_soft_hard':[180,200],'AS_bytes':2<<30,'CPU_quota_percent':100,'nice':15,'store_cap':256<<20,'output_cap':512<<20,'inner_zip_cap':768<<20,'outer_zip_cap':1<<30,'minimum_free':2<<30,'scientific_calls':0,'targets':0,'automatic_retry':False},
 'scientific_source_plan_only':{'per_phase_named_snapshots_native':plan,'A_named':1102,'B_named':2785,'all_named':3887,'core_callback_logicals':8337,'adapter_admission_and_final_ledgers':16,'all_success_logicals':8353,'A_success_logicals':2368,'B_success_logicals':5985,'generated_bundles':128,'generated_payloads':512,'pre_target_A_payloads':192,'post_supervision_B_payloads':320,'A_ticks':256,'B_ticks':256,'native_LINEARIZE':16,'native_VJP':0,'physical_frames':'actual complete fragments, not logical count'},
 'memory':{'offset_index_bytes_per_node':12,'cached_fragments':2,'body_and_nodes_per_fragment':20<<20,'NPY_cache_scoped_per_part':True,'live_restore_maximum_objects':1000000,'AS_2GiB_unchanged':True,'actual_peak_and_completion_unmeasured':True},
 'success':['all logical fragments and manifest actual flush/fsync/readback before ACK','every original request work and cumulative reservation independently compared','complete typed graph and all payload bytes','normal/process/source-after/both streaming archives independently required'],
 'scope':'Synthetic storage qualification is not a scientific endpoint, performance proof, or authorization for A/B science'}
for stage,phases in plan.items():
 total=sum(2*n+s+v+2 for n,s,v in phases.values())
 if total!=contract['scientific_source_plan_only'][stage+'_success_logicals']:raise ValueError('Static logical count')
source=R/'frozen_source';source.mkdir(exist_ok=False)
names=['mm4_typed.py','mm4_recording.py','mm4_readback.py','mm4_artifacts.py','qualify_fragmentation.py','execute_fragmentation.py','CLASS_REGISTRY.json','ENVIRONMENT_LOCK.original.json']
for name in names:create(source/name,(R/name).read_bytes())
for name in vendor['files']:create(source/name,(R/name).read_bytes())
create(source/'INHERITED_SOURCE_PINS.json',raw(vendor));create(source/'EXECUTION_CONTRACT.json',raw(contract))
create(source/'README.md',(R/'README_SOURCE.md').read_bytes())
files={};asts=[]
for p in sorted(source.rglob('*')):
 if not p.is_file():continue
 b=p.read_bytes();name=p.relative_to(source).as_posix();files[name]=pin(b)
 if p.suffix=='.py':
  tree=ast.parse(b,filename=name);compile(tree,name,'exec',dont_inherit=True);asts.append({'name':name,**pin(b)})
mf=raw({'schema':'ndu.modal4.retention-source-manifest.v1','files':files})
create(source/'SOURCE_MANIFEST.json',mf);source_sha=pin(mf)['sha256']
packet={'schema':'ndu.modal4.retention-source-packet.v1','source_manifest':pin(mf),'files':{name:{**pin((source/name).read_bytes()),'text':(source/name).read_text()} for name in (*files,'SOURCE_MANIFEST.json')},'candidate_imports':0,'scientific_or_fixture_execution':0,'AST_compile_only':asts}
create(R/'SOURCE_PACKET.json',raw(packet))
create(R/'LOCAL_STATIC_RESULT.json',raw({'passed':True,'source_manifest_sha256':source_sha,'source_files_including_manifest':len(files)+1,'AST_compile_only':asts,'candidate_imports':0,'fixture_executions':0,'science_executions':0,'normal_static_job':None,'same_source_bytes_read_back':True,'method':'stdlib ast.parse/compile only; no candidate exec/import'}))
zpath=R/'SOURCE_ONLY.zip'
with zipfile.ZipFile(zpath,'x',compression=zipfile.ZIP_STORED) as z:
 for name in (*files,'SOURCE_MANIFEST.json'):z.writestr('source/'+name,(source/name).read_bytes())
with zipfile.ZipFile(zpath) as z:
 if len(z.namelist())!=len(files)+1:raise ValueError('Whole ZIP membership')
 for name in (*files,'SOURCE_MANIFEST.json'):
  if z.read('source/'+name)!=(source/name).read_bytes():raise ValueError('Full ZIP SHA/CRC/EOF')
remote='/home/qian-qi/work/ndu-modal4-fragmentation-storage-29c21622-20261226-v1'
meta=R/'metadata';meta.mkdir(exist_ok=False)
pub={'schema':'ndu.modal4.fragmentation-publication.v1','commit':'PENDING_ACTUAL_PUBLISHED_COMMIT','tree':'PENDING_ACTUAL_PUBLISHED_TREE','source_manifest_sha256':source_sha,'publication_verified':False,'authorize_once':'first_pure8_v1','scope':'synthetic_storage_only','files':{name:pin((source/name).read_bytes()) for name in (*files,'SOURCE_MANIFEST.json')}}
auth={'schema':'ndu.modal4.fragmentation-authorization.v1','execution_authorized':False,'source_manifest_sha256':source_sha,'synthetic_cases':8,'new_targets':False,'new_model_native_LP_codec_calls':0,'automatic_retry':False}
normal={'host':'rog','executable':'/usr/bin/python3.14','args':['-I','-B',remote+'/source/execute_fragmentation.py','--source',remote+'/source','--output',remote+'/first_pure8_v1','--source-sha',source_sha,'--published-commit','PENDING_ACTUAL_PUBLISHED_COMMIT','--publication',remote+'/ROOT_ACTUAL_PUBLICATION.json','--publication-sha','PENDING_ACTUAL_PUBLICATION_SHA256','--authorization',remote+'/ROOT_INPUT_BINDING.json','--authorization-sha','PENDING_ACTUAL_AUTHORIZATION_SHA256'],'cwd':remote,'env':{'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1','PYTHONDONTWRITEBYTECODE':'1'},'cpu_quota_percent':100,'memory_max_bytes':2<<30,'nice':15,'timeout_seconds':300,'idempotency_key':'ndu-modal4-fragmentation-first-29c21622-20261226-v1'}
create(meta/'ROOT_ACTUAL_PUBLICATION.template.json',raw(pub));create(meta/'ROOT_INPUT_BINDING.template.json',raw(auth));create(meta/'NORMAL_START.template.json',raw(normal))
print(json.dumps({'source_manifest':pin(mf),'packet':pin((R/'SOURCE_PACKET.json').read_bytes()),'source_zip':pin(zpath.read_bytes()),'source_files':len(files)+1,'AST':len(asts),'actual_executions':0},sort_keys=True))
