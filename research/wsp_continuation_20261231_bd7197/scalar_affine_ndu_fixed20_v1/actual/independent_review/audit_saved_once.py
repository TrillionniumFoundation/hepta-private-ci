import os,sys,json,hashlib,stat,signal,resource,time,shlex
from pathlib import Path
START=time.monotonic()
signal.signal(signal.SIGALRM,lambda *_:os._exit(124))
signal.alarm(20)
resource.setrlimit(resource.RLIMIT_CPU,(10,11))
resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
ROOT=Path('/dev/shm/bd719729_wsp/scalar_affine_ndu_fixed20_local_v1')
EXT=Path('/dev/shm/bd719729_wsp/scalar20_external_v1')
OUT=Path('/dev/shm/bd719729_wsp/scalar20_independent_actual_review_v1')
EXEC='wsp-bd719729-scalar-affine-ndu-fixed20-local-v1'
FREEZE='c7573be16757f11365fbce94eba7831ba33ecad918faad418e8f2828bbd40e02'
READ=0
FILES={}
def reject_constant(x):raise ValueError('NONFINITE_JSON')
def unique(pairs):
    d={}
    for k,v in pairs:
        assert k not in d
        d[k]=v
    return d
def parse(b):return json.loads(b,object_pairs_hook=unique,parse_constant=reject_constant)
def raw(p):
    global READ
    s=p.lstat();assert stat.S_ISREG(s.st_mode) and s.st_size<=2097152,str(p)
    b=p.read_bytes();assert len(b)==s.st_size
    READ+=len(b);assert READ<=8388608
    key=('source_root/'+str(p.relative_to(ROOT))) if p.is_relative_to(ROOT) else ('external/'+str(p.relative_to(EXT)))
    FILES[key]={'path':key,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
    return b
def get(p):return parse(raw(p))
def eq(a,b):
    if type(a) is not type(b):return False
    if isinstance(a,dict):return a.keys()==b.keys() and all(eq(a[k],b[k]) for k in a)
    if isinstance(a,list):return len(a)==len(b) and all(eq(x,y) for x,y in zip(a,b))
    return a==b
def bound(p,d):
    b=raw(p);assert len(b)==d['bytes'] and hashlib.sha256(b).hexdigest()==d['sha256'],str(p)
    return b
def absbound(d):
    p=Path(d['path']);assert p.is_relative_to(ROOT) or p.is_relative_to(EXT)
    return bound(p,d)
fb=raw(ROOT/'SOURCE_FREEZE.json');assert hashlib.sha256(fb).hexdigest()==FREEZE;f=parse(fb)
assert f['execution_id']==EXEC and f['file_count']==23 and f['total_bytes']==139578
for d in f['files']:bound(ROOT/d['path'],d)
assert sum(d['bytes'] for d in f['files'])==139578
review=get(ROOT/'INDEPENDENT_SOURCE_REVIEW.json')
assert review['source_freeze_sha256']==FREEZE and review['review_pass'] is True and review['owner_source_eligible'] is True
assert hashlib.sha256(raw(ROOT/'INDEPENDENT_SOURCE_REVIEW.json')).hexdigest()=='abb25e83cdbb859830a03718ed54bafe930669faafc152c2b7c69d427fcdb76f'
ad=get(ROOT/'ROOT_ADMISSION.json');assert ad['execution_id']==EXEC and ad['source_freeze_sha256']==FREEZE
assert ad['component_execution_admitted'] is True and ad['production_adoption_admitted'] is False and ad['no_replay'] is True
for k in ('independent_review','environment','external_limit_binding'):absbound(ad[k])
env=get(ROOT/'ENVIRONMENT.json');meta=get(ROOT/'metadata_once/METADATA_RESULT.json')
assert env['execution_id']==EXEC and env['selected_cpu']==0 and env['runtime_identity']['version_info'][:3]==[3,12,16]
assert len(env['runtime_key_files'])==20 and sum(x['bytes'] for x in env['runtime_key_files'])==23181034
assert meta['verified_source_files']==23 and meta['verified_runtime_key_files']==20 and meta['runtime_key_bytes']==23181034
assert meta['target_source_imports']==meta['cases_executed']==meta['component_API_calls']==0
absbound(meta['environment']);absbound(meta['source_freeze'])
limit=get(ROOT/'EXTERNAL_LIMIT_BINDING.json');outer=get(EXT/'OUTER_CONTRACT.json')
assert limit['independent_wall_limit_seconds']==10 and limit['automatic_retry'] is False
absbound(limit['plan_or_outer_contract_evidence'])
assert outer['timeout']['signal']=='KILL' and outer['timeout']['seconds']==10
assert outer['worker_limits']=={'cpu_soft':5,'cpu_hard':6,'address_space_bytes':268435456,'alarm_seconds':8,'success_seconds':8}
obs=get(EXT/'EXTERNAL_OBSERVATION.json')
assert obs['execution_id']==EXEC and obs['external_completion_observed'] is True and obs['not_inferred_from_internal_terminal'] is True
assert obs['tool_return_objects_original'] is True
py=env['runtime_identity']['python_executable_nominal']
for phase,script,arg,chunk in [('metadata','prepare_environment.py',FREEZE,'2035f8'),('science','run_once.py',hashlib.sha256(raw(ROOT/'ROOT_ADMISSION.json')).hexdigest(),'b74a8d')]:
    o=obs[phase];assert o['result']['exit_code']==0 and o['result']['chunk_id']==chunk
    expect=['/usr/bin/timeout','--signal=KILL','10s',py,'-I','-B',str(ROOT/'source'/script),arg,'>',str(EXT/(phase+'.stdout.original.log')),'2>',str(EXT/(phase+'.stderr.original.log'))]
    assert shlex.split(o['command'])==expect
    assert raw(EXT/(phase+'.stderr.original.log'))==b''
ms=get(EXT/'metadata.stdout.original.log');ss=get(EXT/'science.stdout.original.log')
absbound(ms['environment']);absbound(ms['metadata_result']);assert ms['target_execution'] is False
actual=ROOT/'actual_once'
names=sorted(p.name for p in actual.iterdir())
assert names==['ARTIFACT_MANIFEST.json','INTENT.json','RECORDS.jsonl','RESULT.json','TERMINAL.json']
intent=get(actual/'INTENT.json');result=get(actual/'RESULT.json');manifest=get(actual/'ARTIFACT_MANIFEST.json');terminal=get(actual/'TERMINAL.json')
assert intent['execution_id']==result['execution_id']==terminal['execution_id']==EXEC
assert intent['counts_state']=='NO_TARGET_MODULE_LOADED_OR_CASE_CALLED'
absbound(intent['root_admission'])
assert result['status']=='FIXED_20_CASES_COMPLETED_PENDING_EXTERNAL_EXIT'
assert terminal['status']=='WORKER_COMPLETION_RECORDED_PENDING_EXTERNAL_EXIT'
assert result['source_freeze_sha256']==FREEZE and result['source_and_listed_runtime_key_bytes_unchanged'] is True
assert result['source_file_count']==23 and result['listed_runtime_key_count']==20
assert result['source_load_counts']=={'compile_started':3,'compile_completed':3,'exec_started':3,'exec_completed':3}
assert result['SDK_VM_HIA_native_model_forward_gradient_RNG_calls']==0
assert result['candidate_materializations']==0 and result['production_adoption_admitted'] is False and result['quality_improvement_claimed'] is False and result['actual_F64_consumer_checked'] is False
for d in result['module_bindings']:absbound(d)
for d in manifest['members']:bound(actual/d['path'],d)
for d in (terminal['artifact_manifest'],terminal['result'],ss['result'],ss['terminal'],result['records']):bound(actual/d['path'],d)
rb=raw(actual/'RECORDS.jsonl')
assert len(rb)==31463 and hashlib.sha256(rb).hexdigest()=='886b81cb6d1b8bc4dba6d533cc6d8add95abfc9a6dfc8466fe6087709232e0ab'
assert rb.endswith(b'\n') and len(rb)<=1048576
lines=rb.splitlines();assert len(lines)==20 and all(0<len(x)<=65536 for x in lines)
rows=[parse(x) for x in lines];spec=get(ROOT/'upstream/ORACLE_CASES.json')['cases']
assert len(spec)==20 and [x['id'] for x in spec]==[x['id'] for x in rows]
sums={'F32_decodes':0,'bisection_comparisons':0,'derivative_sign_calls':0,'objective_difference_calls':0}
returns=rejects=0;table=[]
for i,(row,case) in enumerate(zip(rows,spec),1):
    assert row['sequence']==i
    rid=row['id'];a=row['actual_result'];e=row['expected']
    if rid.startswith('S'):
        assert row['status']=='CHECKED_RETURN' and row['actual_error'] is None and type(a) is dict
        assert all(eq(a[k],v) for k,v in e.items())
        assert format(a['word'],'08x')==case['expected_word']
        assert [format(x,'08x') for x in row['arguments'][1:]]==case['interval']
        if 'tie' in case:assert eq(a['objective_tie'],case['tie'])
        if 'candidate_words' in case:assert [format(x,'08x') for x in a['candidate_words']]==case['candidate_words']
        for k in ('complete_payoff_law_authenticated','protected_word_interval_authenticated','whole_network_optimality_claimed'):assert a[k] is False
        for k in ('gradient_calls','model_calls','weight_bytes_written'):assert type(a[k]) is int and a[k]==0
        assert a['tie_rule']=='LOWEST_WORD'
        c=a['counts'];assert c.keys()==sums.keys()
        assert all(type(v) is int and v>=0 for v in c.values())
        for k in sums:sums[k]+=c[k]
        returns+=1;table.append({'id':rid,'status':row['status'],'word_hex':format(a['word'],'08x'),'objective_tie':a['objective_tie'],'reported_internal_counts':c})
    elif rid.startswith('E'):
        assert row['status']=='EXPECTED_REJECTION' and a is None
        assert row['actual_error']==e['error']==case['expected_error']
        rejects+=1;table.append({'id':rid,'status':row['status'],'error':row['actual_error']})
    else:
        assert rid.startswith('R') and row['status']=='CHECKED_RETURN' and row['actual_error'] is None
        assert type(a) is int and eq(a,e['sign']) and eq(a,case['expected_sign'])
        returns+=1;table.append({'id':rid,'status':row['status'],'sign':a})
    assert row['counts']=={'case_records_persisted':i-1,'cases_completed':i,'cases_started':i,'expected_rejections':rejects,'returned':returns}
assert returns==17 and rejects==3
assert sums=={'F32_decodes':172,'bisection_comparisons':123,'derivative_sign_calls':142,'objective_difference_calls':8}
assert result['fixture_counts']=={'case_records_persisted':20,'cases_completed':20,'cases_started':20,'expected_rejections':3,'returned':17}
assert result['fixture_entry_boundary']['entry_attempts']==result['fixture_entry_boundary']['entry_completed']==1
assert result['fixture_entry_boundary']['last_emitted_counts']==rows[-1]['counts']
assert result['observed_returned_object_counts']=={'case_records':20,'checked_returns':17,'expected_rejections':3,'internal_F32_decodes_reported':172,'internal_bisection_comparisons_reported':123,'internal_derivative_sign_calls_reported':142,'internal_objective_difference_calls_reported':8,'maximizer_API_outcome_records':17,'maximizer_returns':14,'radical_API_outcome_records':3,'radical_returns':3}
assert terminal['records_durable']==terminal['cases_completed']==20
files=[{'path':p.name,'bytes':p.lstat().st_size} for p in sorted(actual.iterdir())]
assert ss['inventory']['files']==files and ss['inventory']['total_bytes']==sum(x['bytes'] for x in files)==38288
assert ss['worker_exit_intended']==0 and sum(x['bytes'] for x in files)<2097152
assert all(x['bytes']<=(1048576 if x['path']=='RECORDS.jsonl' else 65536) for x in files)
report={
 'schema':'hepta.scalar-affine-ndu.fixed20-saved-byte-record-audit.v1',
 'audit_pass':True,'execution_id':EXEC,
 'scope':'Saved byte identities, descriptor closure, record schemas/expected-field equality and integer counters only. No Fraction, F32 decode, scalar objective, derivative or fixture is recomputed.',
 'source_freeze_sha256':FREEZE,
 'source_files_verified':23,'source_file_bytes':139578,
 'source_review_sha256':'abb25e83cdbb859830a03718ed54bafe930669faafc152c2b7c69d427fcdb76f',
 'actual_namespace':{'files':files,'file_count':5,'total_bytes':38288,'failure_file_present':False},
 'case_records':20,'returns':17,'expected_rejections':3,
 'maximizer_api_outcomes':17,'maximizer_returns':14,'maximizer_rejections':3,'radical_returns':3,
 'returned_internal_counts_summed_from_saved_records':sums,
 'ordered_fixed_ids_and_hand_oracle_words_errors_signs_equal':True,
 'saved_expected_fields_equal_saved_results':True,
 'saved_fixture_counter_prefixes_equal':True,
 'module_definition_compile_exec_recorded_each':3,
 'environment':{'python_version':env['runtime_identity']['python_version'],'version_info':env['runtime_identity']['version_info'],'selected_cpu':env['selected_cpu'],'listed_key_count':20,'listed_key_bytes':23181034,'scope':env['binding_scope'],'runtime_file_content_not_reread_by_this_audit':True},
 'original_metadata':{'external_chunk':'2035f8','external_exit':0,'target_source_imports':0,'component_API_calls':0,'source_hashes_verified':23,'runtime_hashes_reported_verified':20},
 'original_execution':{'external_chunk':'b74a8d','external_exit':0,'original_tool_return_objects_serialized':True,'outer_command_matches_bound_GNU_KILL_10s':True,'stdout_descriptors_verified':True,'both_stderr_empty':True,'internal_status_requires_external_combination':True},
 'cost_observations':{'metadata_wall_prefix':meta['elapsed_wall_prefix_seconds'],'metadata_cpu_process_origin_prefix':meta['cpu_seconds_from_process_creation_prefix'],'science_result_wall_prefix':result['wall_seconds_from_first_monotonic_prefix'],'science_terminal_wall_prefix':terminal['wall_seconds_from_first_monotonic_prefix'],'science_cpu_process_origin_prefix':result['cpu_seconds_from_process_start_prefix'],'tool_reported_metadata_wall':obs['metadata']['result']['wall_time_seconds'],'tool_reported_science_wall':obs['science']['result']['wall_time_seconds'],'science_explicit_io_final_prefix':ss['explicit_io_final_prefix'],'origins_and_nested_intervals_not_additive':True,'whole_process_wall_not_reconstructed':True,'peak_RSS_observed':None},
 'scope_flags':{'actual_F64_consumer_checked':False,'complete_payoff_law_authenticated':False,'protected_word_interval_authenticated':False,'whole_network_optimality_claimed':False,'candidate_materializations':0,'production_adoption_admitted':False},
 'case_outcome_inventory':table,
 'files':list(FILES.values()),
 'new_audit_calls':{'target_imports':0,'Fraction_or_scalar_math':0,'fixture':0,'H_SDK_VM_native':0,'model_forward_gradient_RNG':0},
 'audit_input_read_bytes':READ,
 'audit_wall_prefix_seconds':time.monotonic()-START,
 'audit_cpu_process_origin_prefix_seconds':time.process_time()
}
OUT.mkdir(mode=0o700,parents=True,exist_ok=True)
b=(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
assert len(b)<1048576
p=OUT/'SAVED_BYTE_RECORD_AUDIT.json'
with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
fd=os.open(OUT,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
print(json.dumps({'audit_pass':True,'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'records':20,'returns':17,'rejects':3,'new_target_calls':0,'saved_record_internal_counts':sums}))
