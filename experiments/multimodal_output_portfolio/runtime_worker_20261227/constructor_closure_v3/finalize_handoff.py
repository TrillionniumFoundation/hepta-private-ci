from pathlib import Path
import ast,hashlib,json,difflib,shutil,zipfile
P=Path(__file__).resolve().parent;BASE=P.parent;OLD=BASE/'runtime_hia_numeric_dispatch_profile_v2'
REMOTE='/home/qian-qi/work/ndu-numeric-dispatch-profile-29c21622-20261226-v3'
def ref(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def canon(v):return (json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)+'\n').encode()
def save(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b)
 assert p.read_bytes()==b
 return {'path':str(p),**ref(b)}
def info(p):return {'path':str(p),**ref(p.read_bytes())}
checks=[]
def check(name,actual,expected=True):
 ok=actual==expected;checks.append({'check':name,'passed':ok,'actual':actual,'expected':expected})
 if not ok:raise AssertionError(name)
def tool(name):
 v=json.loads((P/'normal_static'/name).read_bytes());return json.loads(v['content'][0]['text'])
normal=P/'normal_static';originals=normal/'originals';remote={}
for row in tool('CONTROLS_READ.tool-result.json')['files']:
 b=row['text'].encode();check('original '+row['path'],ref(b),{'bytes':row['size'],'sha256':row['sha256']});check('complete '+row['path'],row['eof'])
 name=Path(row['path']).name;save(originals/name,b);remote[name]={k:row[k] for k in ('path','size','sha256','version','eof')}
source=json.loads((P/'PREPARATION_MANIFEST.json').read_bytes())['files'];check('241 source members',len(source),241)
for name,identity in source.items():check('local frozen source '+name,ref((P/name).read_bytes()),identity)
after=json.loads((originals/'SOURCE_AFTER.json').read_bytes());check('source_after identical',after['files'],source);check('source_after unchanged',after['unchanged'])
for row in tool('SOURCE_READS.tool-result.json')['files']:
 n=row['path'].split(REMOTE+'/source/',1)[1];check('direct remote source '+n,row['text'].encode(),(P/n).read_bytes())
 # Original content is already bound by the full tool result and the published source.
checks=[dict(r,actual=ref(r['actual']) if type(r['actual']) is bytes else r['actual'],expected=ref(r['expected']) if type(r['expected']) is bytes else r['expected']) for r in checks]
static=json.loads((originals/'STATIC_RESULT.json').read_bytes());local=json.loads((P/'STATIC_SOURCE_REVIEW.json').read_bytes())
check('116 actual AST files',static['AST_compile_only_count'],116);check('exact actual AST membership',sorted(static['AST_compile_only_files']),sorted(local['AST_only_files']))
for key in ('candidate_imports','new_constructor_calls','new_numeric_dispatches','new_Rust_compiles','new_identity_tests','new_model_native_FD_VJP_target_calls'):check('actual static '+key,static[key],0)
outer=json.loads((originals/'OUTER_RESULT.json').read_bytes());process=json.loads((originals/'PROCESS.json').read_bytes());receipt=json.loads((originals/'ARCHIVE_RECEIPT.json').read_bytes());af=tool('ARCHIVE_INFO.tool-result.json')
check('outer passed',outer['passed']);check('outer error',outer['error'],None);check('outer final errors',outer['finalization_errors'],[])
check('process body',process['body_passed']);check('process errors',process['error'],None);check('process final errors',process['finalization_errors'],[])
check('independent archive whole identity',{'bytes':af['size'],'sha256':af['sha256']},{k:receipt[k] for k in ('bytes','sha256')});check('archive normal receipt',outer['archive'],receipt)
check('archive members',receipt['members'],251);check('operator full archive validation',receipt['full_SHA_CRC_EOF'])
mf=json.loads((originals/'FILE_MANIFEST.json').read_bytes())['files']
for n,r in source.items():check('actual archive source '+n,mf['source/'+n],r)
check('actual request identity',mf['NORMAL_SOURCE_REQUEST.original.json'],ref((normal/'REQUEST.original.json').read_bytes()))
status=json.loads((normal/'STATUS.original.json').read_bytes());logs=json.loads((normal/'LOGS.original.json').read_bytes())
check('normal job',status['job_id'],'1a2b619df14-d253-3a954');check('normal same logs',logs['job_id'],status['job_id']);check('normal exit',status['exit_code'],0)
for k in ('output_complete','output_durable','terminal_publication_confirmed'):check('normal '+k,status[k])
check('normal not timeout',status['timed_out'],False)
for s in ('stdout','stderr'):
 r=logs[s];raw=bytes.fromhex(r['bytes_hex']);check(s+' original exact',raw,(normal/(s+'.original')).read_bytes());check(s+' eof',r['eof']);check(s+' offset',r['offset'],0)
 check(s+' complete bytes',len(raw),r['next_offset']);check(s+' seen',len(raw),status['log_bytes'][s]['seen']);check(s+' stored',len(raw),status['log_bytes'][s]['stored'])
 check(s+' synced',status['log_synced'][s]);check(s+' untruncated',status['log_truncated'][s],False)
oldwmf=json.loads((OLD/'worker_v5/SOURCE_MANIFEST.json').read_bytes());newwmf=json.loads((P/'worker_v6/SOURCE_MANIFEST.json').read_bytes())
changed=[b['path'] for a,b in zip(oldwmf['members'],newwmf['members']) if a!=b];check('one worker implementation delta',changed,['python/worker_ndu.py'])
unchanged=[b['path'] for a,b in zip(oldwmf['members'],newwmf['members']) if a==b];check('224 unchanged worker members',len(unchanged),224)
check('136 exact numerical members',sum(n.startswith('vendor_science/') for n in unchanged),136);check('57 exact main members',sum(n.startswith('pinned_main/') for n in unchanged),57)
def literal(raw,name):
 t=ast.parse(raw);nodes=[n for n in t.body if isinstance(n,ast.Assign) and any(isinstance(x,ast.Name) and x.id==name for x in n.targets)];assert len(nodes)==1;return ast.literal_eval(nodes[0].value)
oldops=literal((OLD/'worker_v5/python/worker_ndu.py').read_bytes(),'EXTRA_OPERATIONS');newops=literal((P/'worker_v6/python/worker_ndu.py').read_bytes(),'EXTRA_OPERATIONS')
check('exact three new allowed labels',list(newops[len(oldops):]),['input_owner','head_owner','walsh_initial_owner']);check('old operation prefix unchanged',newops[:len(oldops)],oldops)
counts=json.loads((P/'EXPECTED_CALLS.source_analysis.json').read_bytes());check('610 source-derived calls',sum(counts.values()),610)
check('5 constructor each one',{k:counts[k] for k in ('input_owner','head_owner','walsh_initial_owner','readout_owner','learned_core_owner')},{k:1 for k in ('input_owner','head_owner','walsh_initial_owner','readout_owner','learned_core_owner')})
check('source-derived captures',2*sum(counts.values())-counts['q_step']+211,1111);check('source-derived events',counts['q_step']+2,322);check('source-derived frames',1111+322,1433)
oldplan=json.loads((OLD/'r2/host_profile_v2r2/HOST_PLAN.json').read_bytes());plan=json.loads((P/'host_profile_v3/HOST_PLAN.json').read_bytes())
for k in ('resources','outer','dispatcher','dispatcher_build','metadata','source_cas','python','input_recovery'):check('unchanged '+k,plan[k],oldplan[k])
check('explicit next generation',plan['stable_ids']['generation'],3);check('same operation',plan['stable_ids']['operation_id'],oldplan['stable_ids']['operation_id'])
check('retained V2 failure job',plan['prior_failure']['normal_job_id'],'1a2b60c35d3-d253-3a66f');check('V1 provenance retained',plan['prior_failure']['ancestor_prior_failure'],oldplan['prior_failure'])
previous=json.loads((P/'failure_v2/originals/ACTUAL_COUNTS_FINALLY.json').read_bytes());close=json.loads((P/'failure_v2/originals/CLOSE_PREFIX.json').read_bytes())
for k in ('actual_returned_calls','recorded_return_calls','durable_return_calls'):check('V2 paid prefix '+k,previous[k],20)
check('V2 input_owner refused',previous['calls']['worker:input_owner'],{'requested':1,'attempted':0,'returned':0,'failed':0,'refused_before_call':1})
check('V2 worker_owner failed',previous['calls']['worker:worker_owner'],{'requested':1,'attempted':1,'returned':0,'failed':1,'refused_before_call':0})
q=OLD/'actual_v2r2/originals/runtime_identity_qualification_v2r2/RESULT.json';qualification=json.loads(q.read_bytes());check('inherited qualification passed',qualification['passed']);check('not new qualification',qualification['scientific_calls'],0)
for k in ('worker_manifest','host_manifest'):check('exact qualification source inheritance '+k,plan['runtime_identity_source_inheritance'][k],qualification['source_bindings'][k])
peer=BASE/'ndu_numeric_constructor_narrow_review_v1/REVIEW.json';check('independent peer identity',ref(peer.read_bytes()),{'bytes':4253,'sha256':'adfd328b761388007d407e4150b873c3a2da0bb3bca2fc781d975ac157a2e880'});save(P/'INDEPENDENT_CONSTRUCTOR_REVIEW.original.json',peer.read_bytes())
for n in ('ROOT_FAILURE_REVIEW.json','ARCHIVE_AUDIT.original.json'):
 src=BASE/'root_runtime_numeric_actual_v2'/n;save(P/'failure_v2/root_review'/n,src.read_bytes())
checks=[dict(r,actual=ref(r['actual']) if type(r['actual']) is bytes else r['actual'],expected=ref(r['expected']) if type(r['expected']) is bytes else r['expected']) for r in checks]
save(P/'SOURCE_AND_STATIC_CHECKS.json',canon({'checks':checks,'passed':all(r['passed'] for r in checks),'new_scientific_calls':0,'actual_static_job':status['job_id']}))
codepatch=[]
for newroot,oldroot in ((P/'worker_v6',OLD/'worker_v5'),(P/'host_profile_v3',OLD/'r2/host_profile_v2r2')):
 for p in sorted(newroot.rglob('*.py')):
  n=p.relative_to(newroot).as_posix()
  if n.startswith('provenance/'):continue
  old=oldroot/n;before=old.read_text() if old.exists() else '';after=p.read_text()
  if before!=after:codepatch.extend(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile='before/'+n,tofile='after/'+n))
save(P/'CODE_ONLY.patch',''.join(codepatch).encode())
packet={'schema':'ndu.numeric-hook.full-frozen-source.v3','files':{n:(P/n).read_text() for n in source},'file_identities':source,
        'metadata':{p.name:p.read_text() for p in sorted((P/'metadata').glob('*'))},'scientific_calls':0}
save(P/'FROZEN_SOURCE_PACKET.json',canon(packet))
review_names=['worker_v6/python/worker_ndu.py','worker_v6/SOURCE_MANIFEST.json',*[str(p.relative_to(P)) for p in sorted((P/'host_profile_v3').rglob('*')) if p.is_file()],
 'CODE_ONLY.patch','WORKER_MINIMAL.patch','INITIAL_MODE_SCOPE.json','EXPECTED_CALLS.source_analysis.json','INDEPENDENT_CONSTRUCTOR_REVIEW.original.json']
review={'schema':'ndu.numeric-hook.root-review.v3','files':{n:(P/n).read_text() for n in review_names},'file_identities':{n:ref((P/n).read_bytes()) for n in review_names},
        'actual_static':{'job':status['job_id'],'exit_code':0,'stdout_bytes':556,'stderr_bytes':0,'AST_count':116,'source_members':241,'checks_passed':len(checks)},'new_scientific_calls':0}
save(P/'ROOT_REVIEW_PACKET.json',canon(review))
manifest={}
for folder in (P/'worker_v6',P/'host_profile_v3',P/'metadata',P/'normal_static',P/'failure_v2'):
 for p in sorted(folder.rglob('*')):
  if p.is_file():manifest[p.relative_to(P).as_posix()]=ref(p.read_bytes())
for name in ('CODE_ONLY.patch','WORKER_MINIMAL.patch','MINIMAL_REVISION.patch','PREPARATION_MANIFEST.json','STATIC_SOURCE_REVIEW.json','SOURCE_AND_STATIC_CHECKS.json','SOURCE_PACKAGE_IDENTITY.json','INITIAL_MODE_SCOPE.json','INITIAL_MIX.original.f64le','INITIAL_MIX_READ.tool-result.json','EXPECTED_CALLS.source_analysis.json','INDEPENDENT_CONSTRUCTOR_REVIEW.original.json','materialize_source.py','build_revision.py','finalize_handoff.py'):
 manifest[name]=ref((P/name).read_bytes())
save(P/'COMPACT_FILE_MANIFEST.json',canon({'files':manifest,'source_and_actual_static_only':True}))
zpath=P/'SOURCE_AND_STATIC_COMPACT.zip'
with zipfile.ZipFile(zpath,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
 for name in manifest:z.write(P/name,name)
 z.write(P/'COMPACT_FILE_MANIFEST.json','COMPACT_FILE_MANIFEST.json')
with zipfile.ZipFile(zpath) as z:
 assert z.testzip() is None
 for name,identity in manifest.items():assert ref(z.read(name))==identity
pub={'files':[{'absolute_path':str(P/n),'relative_path':n,**r} for n,r in manifest.items()],
     'additional':[info(P/n) for n in ('FROZEN_SOURCE_PACKET.json','ROOT_REVIEW_PACKET.json','COMPACT_FILE_MANIFEST.json','SOURCE_AND_STATIC_COMPACT.zip')],
     'no_refs_modified':True}
save(P/'PUBLICATION_INDEX.json',canon(pub))
ready={'schema':'ndu.numeric-hook.ready.v3','ready_for_root_review_and_publication':True,'new_scientific_execution_started':False,
 'source':{'worker':{'local':str(P/'worker_v6'),'remote':REMOTE+'/source/worker_v6','members_with_manifest':226,**ref((P/'worker_v6/SOURCE_MANIFEST.json').read_bytes())},
           'host':{'local':str(P/'host_profile_v3'),'remote':REMOTE+'/source/host_profile_v3','members_with_manifest':15,**ref((P/'host_profile_v3/SOURCE_MANIFEST.json').read_bytes())}},
 'source_packet':info(P/'FROZEN_SOURCE_PACKET.json'),'review_packet':info(P/'ROOT_REVIEW_PACKET.json'),'publication_index':info(P/'PUBLICATION_INDEX.json'),
 'compact':dict(info(zpath),members=len(manifest)+1,local_full_SHA_CRC_EOF=True),
 'actual_static':{'job_id':status['job_id'],'state':status['state'],'exit_code':0,'output_complete':True,'output_durable':True,'stdout_bytes':556,'stderr_bytes':0,
                 'source_members':241,'AST_count':116,'new_candidate_imports':0,'new_constructor_calls':0,'new_scientific_calls':0,
                 'normal_originals':{n:info(normal/n) for n in ('REQUEST.original.json','START.original.json','STATUS.original.json','LOGS.original.json','stdout.original','stderr.original')},
                 'control_originals':remote,'whole_archive':dict(receipt,independent_whole_file_SHA=True,locally_downloaded=False)},
 'actual_qualification_inherited':{'job':'1a2b5f87867-d253-3a27b','result':info(q),'original_4_pure_plus_1_Rust_test':True,'new_N2_artifact_validation_in_V2r2':1,'new_tests_or_models_in_V3':0,
      'source_inheritance_checker':info(P/'host_profile_v3/identity_inheritance.py')},
 'original_failure':{'normal_job':'1a2b60c35d3-d253-3a66f','status':'FAILED','paid_actual_recorded_durable_calls':20,'captures':42,'events':4,'frames':46,'ACK_groups':3,
      'root_verified_archive':{'bytes':29041236,'sha256':'6aec07b2c7d3c6aec95d02c7c38410c7acf21413fd90d24d3475cbd0184bcb44','members':141},'root_review':info(P/'failure_v2/root_review/ROOT_FAILURE_REVIEW.json')},
 'repair':{'worker_changed_members':['python/worker_ndu.py'],'worker_unchanged_members':224,'numerical_unchanged_members':136,'main_unchanged_members':57,
           'newly_declared_operations':['input_owner','head_owner','walsh_initial_owner'],'success_requires_all_five_constructor_returns_plus_outer':True,
           'fixed_initial_scope':info(P/'INITIAL_MODE_SCOPE.json'),'independent_constructor_peer':info(P/'INDEPENDENT_CONSTRUCTOR_REVIEW.original.json')},
 'expected_success_from_source_only':{'named_calls':610,'snapshots':211,'captures':1111,'events':322,'frames':1433,'tree':1,'q_steps':320,'q_pullbacks':20,'full_VJP':1,'new_FD':0,
      'native_LINEARIZE':20,'native_VJP':20,'normal_native_stderr_records':0},
 'next_science':{'template':info(P/'metadata/NORMAL_SCIENTIFIC_REQUEST.template.json'),'operation_id':plan['stable_ids']['operation_id'],'generation':3,
      'idempotency_key':plan['stable_ids']['idempotency_key'],'output':REMOTE+'/'+plan['execution_output'],'automatic_retry':False,'root_only_after_publication':True},
 'budget':{'worker_seconds':600,'supervisor_seconds':780,'normal_seconds':900,'numeric_cpu_seconds':450,'numeric_split':'Python425 + native hard25',
      'supervisor_CPU':'separate soft60/hard450; not included in numeric450','worker_memory_bytes':3<<30,'normal_memory_bytes':4<<30,'retained_bytes':6<<30,'minimum_free_bytes':13<<30,'archive_cap_bytes':12<<30,'unchanged':True},
 'verification':{'source_and_static_checks':len(checks),'all_passed':True,'check_file':info(P/'SOURCE_AND_STATIC_CHECKS.json')},
 'claim_limit':'No V3 corrected scientific result, no new hard quality, no new tariff calibration, no arbitrary legacy/zero-mixture endpoint coverage, no latest-main CI.'}
save(P/'READY_HANDOFF.json',canon(ready));print(json.dumps({n:info(P/n) for n in ('READY_HANDOFF.json','FROZEN_SOURCE_PACKET.json','ROOT_REVIEW_PACKET.json','SOURCE_AND_STATIC_COMPACT.zip')}))
