"""One independent saved-only audit. Never imports or executes original science."""
import sys,time
STARTED=time.monotonic()
sys.dont_write_bytecode=True
import argparse,hashlib,json,math,os,platform,resource,signal,stat,traceback,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import audit_common as A
from saved_formats import FAMILIES,METHODS,family_inputs,read_trace,read_baseline_logs,archive_family
from saved_summary import audit_family
WALL=120
STARTUP_SYS_PATH=tuple(sys.path)
SOURCE=Path(__file__).resolve().parent
FORBIDDEN=('numpy','scipy','torch','random','secrets','diagnostic_contract','family_trace','verify_saved',
           'independent_reference','gaussian_node_filter','direct_complement_count','hia_agent_service')
def checks_cpu_wall():
    A.tick()
    u=resource.getrusage(resource.RUSAGE_SELF)
    A.need(u.ru_utime+u.ru_stime<=90,'SAVED_AUDIT_CPU_90_SECONDS')
    return u.ru_utime+u.ru_stime
def install_guard(out):
    def guard(event,args):
        if event=='import':
            name=args[0]
            A.need(not any(name==p or name.startswith(p+'.') for p in FORBIDDEN),'FORBIDDEN_TARGET_IMPORT')
        if event in ('subprocess.Popen','os.system','os.posix_spawn','os.fork','os.exec') or event.startswith('socket.'):
            raise PermissionError('NO_PROCESS_NETWORK_MODEL_OR_SDK')
        if event=='open':
            name,mode,flags=args
            write=bool(flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND))
            if write:
                A.need(isinstance(name,(str,bytes,os.PathLike)),'NO_UNKNOWN_WRITE_FD')
                p=Path(os.fsdecode(name)).resolve()
                A.need(p.is_relative_to(out),'WRITE_OUTSIDE_NEW_AUDIT_OUTPUT')
        if event in ('os.remove','os.rmdir','os.rename','os.link','os.symlink'):
            raise PermissionError('NO_DELETE_RENAME_LINK')
    sys.addaudithook(guard)
def source_check(wanted):
    raw=A.read(SOURCE/'SOURCE_FREEZE.json',65536)
    A.need(A.sha(raw)==wanted,'AUDIT_SOURCE_FREEZE_IDENTITY')
    f=A.loads(raw);A.need(f['schema']=='hepta.pred-v4-saved-audit-source-freeze.v1','AUDIT_FREEZE_SCHEMA')
    expected={d['path']:{k:d[k] for k in ('bytes','sha256')} for d in f['files']}
    got=A.inventory(SOURCE,8*A.MIB,32)
    A.need({k:v for k,v in got.items() if k!='SOURCE_FREEZE.json'}==expected,'COMPLETE_AUDIT_SOURCE_CLOSURE')
    return got
def external_binding(c):
    p=A.descriptor(c['provider_observation'],8*A.MIB);raw=A.document(p)
    A.need(p.is_relative_to(A.CASE),'ORIGINAL_PROVIDER_RECORD_IN_CASE_CUSTODY')
    fields=c['provider_field_paths']
    required={'job_id','status','exit_code','timed_out','complete','durable','terminal_confirmed','request_digest'}
    A.need(set(fields)==required,'EXPLICIT_ALL_PROVIDER_FIELDS')
    observed={k:A.at(raw,v) for k,v in fields.items()}
    allowed={'job_id':(A.JOB,), 'status':('succeeded',), 'exit_code':(0,), 'timed_out':(False,),
             'complete':(True,'complete'), 'durable':(True,'complete','durable'), 'terminal_confirmed':(True,)}
    for k,choices in allowed.items():
        A.need(any(type(observed[k])is type(v) and observed[k]==v for v in choices),'AUTHORITATIVE_PROVIDER_FIELD:'+k)
    digest=c['provider_request_digest']
    A.need(type(digest)is str and len(digest)==64 and set(digest)<=(set('0123456789abcdef')) and digest!='0'*64,'REAL_PROVIDER_DIGEST')
    A.need(observed['request_digest']==digest,'EXACT_PROVIDER_SCIENTIFIC_REQUEST')
    return observed
def original_source(package,protocol):
    A.need(A.hash_file(package/'SOURCE_FREEZE.v4.json')['sha256']==A.SOURCE_FREEZE_SHA,'ORIGINAL_V4_SOURCE_FREEZE')
    freeze=A.document(package/'SOURCE_FREEZE.v4.json',65536)
    expected={d['path']:{k:d[k] for k in ('bytes','sha256')} for d in freeze['files']}
    original=A.inventory(package,4*A.MIB,40)
    A.need(len(expected)==34 and {k:v for k,v in original.items() if k!='SOURCE_FREEZE.v4.json'}==expected,'ALL_35_ORIGINAL_PACKAGE_BYTES')
    scientific={k.removeprefix('source/'):v for k,v in original.items() if k.startswith('source/')}
    A.need(scientific==protocol['sources'] and len(scientific)==18,'18_UNCHANGED_SCIENTIFIC_INPUTS')
    A.COUNTS['source_members_checked']=len(original)
    return original
def runtime_check(e):
    files=e['snapshot']['runtime_files']
    A.need(len(files)==2076 and e['runtime_files']==2076 and e['runtime_bytes']==126123507,'ACTUAL_FIXED_ENVIRONMENT_COUNTS')
    seen=set();size=0
    for d in files:
        A.need(d['path'] not in seen,'UNIQUE_RUNTIME_FILE');seen.add(d['path'])
        A.descriptor(d,128*A.MIB);size+=d['bytes'];A.COUNTS['runtime_files_hashed']+=1
    A.need(size==126123507,'ACTUAL_RUNTIME_BYTES')
    return {'files':len(files),'bytes':size,'current_bytes_match_saved_metadata':True,
            'historical_owner_before_after_flags_verified_separately':True}
def verify_lifecycle(run,e,protocol,c):
    t=A.document(run/'OWNER_TERMINAL.json',65536)
    A.need(t['schema']=='hepta.pred-fresh-owned-terminal.v4' and t['status']=='completed','COMPLETED_OWNER')
    st=t['state']
    A.need(st['popen_attempts']==st['direct_children_created']==1 and st['reaped'] is True and st['child_exit_code']==0
           and st['group_cleanup_attempted'] is True and st['exit_observed_WNOWAIT'] is True,'SOLE_CHILD_TERMINAL_AND_CLEANUP')
    A.need(st['pid']==st['pgid'] and type(st['pid'])is int and st['pid']>0,'SAVED_CHILD_PGID')
    for k in ('source_postcheck','runtime_postcheck','actual_seed_identity_check','old_run_statuses_unchanged'):A.need(t[k] is True,'OWNER_GATE:'+k)
    A.need(t['production_adoption'] is False and t['automatic_retry'] is False,'UNPROMOTED_NO_RETRY')
    A.need(0<=t['aggregate_cpu_seconds']<=300 and 0<=t['elapsed_before_terminal_fsync_seconds']<390,'RECORDED_OWNER_BOUNDS')
    A.need(A.finite(t['owner_cpu_seconds'])>=0 and A.finite(st['child_cpu_seconds'])>=0
           and t['aggregate_cpu_seconds']>=t['owner_cpu_seconds']+st['child_cpu_seconds'],
           'ORDERED_NONNEGATIVE_CPU_SNAPSHOTS')
    # The original owner samples self CPU twice while constructing its terminal.
    # There is no source-backed 10-microsecond bound between those two samples.
    cpu_snapshot_gap=t['aggregate_cpu_seconds']-(t['owner_cpu_seconds']+st['child_cpu_seconds'])
    intent=A.document(run/'DISPATCH_INTENT.json',65536);started=A.document(run/'PROCESS_STARTED.json',65536)
    A.need(intent['schema']=='hepta.pred-fresh-owned-intent.v4' and intent['source_freeze_sha256']==A.SOURCE_FREEZE_SHA,'ORIGINAL_OWNER_INTENT')
    A.need(intent['planned_scientific_children']==1 and intent['automatic_retry'] is False and intent['full_main_wall_seconds']==360 and intent['outer_total_seconds']==390,'ORIGINAL_UNCHANGED_ATTEMPT_LIMITS')
    A.need(intent['environment']['sha256']==A.ENV_SHA and intent['protocol']['sha256']==A.PROTOCOL_SHA,'OWNER_INPUT_BINDING')
    for k in ('environment','independent_execution_review','root_admission'):A.descriptor(intent[k],8*A.MIB)
    A.need(started['pid']==st['pid'] and started['pgid']==st['pgid'],'PROCESS_STARTED_SAME_CHILD')
    command=started['command'];interpreter=e['snapshot']['interpreter']
    A.need(command[:4]==[interpreter['invocation_executable'],'-I','-B',str(A.CASE/'package/control/scientific_entry.py')],'NOMINAL_VENV_USED_FOR_ACTUAL_CHILD')
    ci=A.document(run/'CHILD_INTERPRETER.json',8*A.MIB)
    A.need(ci['schema']=='hepta.pred-fresh-child-interpreter.v4' and ci['pre_science_startup_verified'] is True
           and ci['interpreter']==interpreter and ci['environment']==intent['environment'],'ACTUAL_CHILD_STARTUP_IDENTITY')
    A.need((run/'stdout.log').stat().st_size+(run/'stderr.log').stat().st_size<=8*A.MIB,'FINAL_LOG_SIZE')
    public_owner={k:t[k] for k in ('schema','status','source_postcheck','runtime_postcheck',
                 'actual_seed_identity_check','old_run_statuses_unchanged','automatic_retry','production_adoption',
                 'child_wall_before_owner_checks_seconds','owner_cpu_seconds','aggregate_cpu_seconds',
                 'elapsed_before_terminal_fsync_seconds','success_also_requires_external_exit0_and_deadline_receipt')}
    public_owner['state']={k:st[k] for k in ('popen_attempts','direct_children_created','group_cleanup_attempted',
                 'group_cleanup_signal_sent','group_absent_at_cleanup','reaped','child_exit_code',
                 'child_cpu_seconds','child_maxrss_bytes','pid','pgid','exit_observed_WNOWAIT') if k in st}
    return {'owner':public_owner,'aggregate_minus_earlier_component_snapshot_seconds':cpu_snapshot_gap,
            'sequential_CPU_snapshots_not_an_exact_simultaneous_sum':True,'child_interpreter_matches_metadata':True,'nominal_child_command_verified':True,
            'running_cgroup_quota_observation_present':False,'late_inactive_cgroup_observation_not_admission':True,
            'requested_limits_and_recorded_usage_are_not_a_claim_of_observed_live_cgroup_limits':True}
def numeric_receipts(science,protocol):
    raw=A.read(science/'RESULT.json',A.MIB);A.need(A.sha(raw)==A.RESULT_SHA,'ROOT_OBSERVED_RESULT_IDENTITY')
    r=A.loads(raw);closed=A.document(science/'CLOSED.json',A.MIB);saved=A.document(science/'SAVED_CHECK.json',A.MIB)
    A.need(r['schema']=='hepta.pred-new-seed.gaussian-direct.r1' and r['completed_diagnostic'] is True and r['production_adoption'] is False,'COMPLETE_UNPROMOTED_DIAGNOSTIC')
    A.need(closed['complete'] is True and closed['source_unchanged'] is True and closed['protocol_sha256']==A.PROTOCOL_SHA,'ORIGINAL_CLOSED_RECEIPT')
    A.need(closed['result']=={'bytes':len(raw),'sha256':A.RESULT_SHA} and closed['artifacts']==r['archives'] and closed['actual_calls']==r['actual_calls'],'CLOSED_EXACT_RESULT_COUNTS_ARCHIVES')
    calls=r['actual_calls'];expected=protocol['maximum_calls'];A.need(len(expected)==29,'29_FIXED_API_CLASSES')
    A.need(set(calls['entered'])==set(calls['completed'])==set(expected),'NO_EXTRA_OR_MISSING_INTERFACE_CALL')
    A.need(set(calls['failed'])<=set(expected) and all(type(x)is int and x==0 for x in calls['failed'].values()),'NO_RECORDED_FAILED_CALLS')
    for k,v in expected.items():A.need(type(calls['entered'][k])is int and calls['entered'][k]==calls['completed'][k]==v,'FROZEN_COMPLETE_CALL_COUNT:'+k)
    A.need(r['generation_counts']=={'rng_instances':32,'categorical_draws':4096,'base_observations':2048,'delivered_mirrored_observations':4096},'ORIGINAL_GENERATOR_COUNTS')
    A.need(r['statistics_counts']=={'rng_instances':2,'categorical_draws':64000,'bootstrap_replicates':4000,'intervals_are_descriptive':True},'ORIGINAL_STATISTICS_COUNTS')
    A.need((r['independent_seed_pairs'],r['dependent_flows'],r['delivered_observations'],r['new_base_observations'])==(32,64,4096,2048),'DEPENDENT_MIRROR_ACCOUNTING')
    A.need(r['baseline_weights_changed'] is False and r['numpy_version']=='2.3.5' and r['old_unknown_executions_unchanged'] is True,'ORIGINAL_SCOPE')
    A.need(r['primitive_branches']['gaussian']==17702784 and r['primitive_branches']['direct']<=22364288,'ORIGINAL_PRIMITIVE_ACCOUNTING')
    A.need(r['original_runtime_id']=='f1b54ab0345706c54a24475c4f2d20455d913887754a55edbe886bb1fe174768','ORIGINAL_BASELINE_RUNTIME_ID')
    A.need(r['model_ids']['rho_1_128']=='ee218ed3b6e446a3fbe01cb81e78d32b629785e012e0adfe596476fa07055630'
           and r['model_ids']['rho_0']=='019133f85985f0b9b4095eba0c79855ea2edbe33d83fe8691e33df87a33b3b61','TWO_FIXED_BASELINE_MODEL_IDS')
    A.need(r['primary']==['gaussian','rho_1_128','latent_nll'] and r['new_observation_laws'] is False,'PREDECLARED_PRIMARY_AND_TASK_SCOPE')
    A.need(set(r['numerical_consistency'])=={'summary_absolute','forecast_absolute','evidence_relative'},'ALL_ORIGINAL_NUMERIC_GATES')
    for k,limit in [('summary_absolute',2e-12),('forecast_absolute',2e-12),('evidence_relative',2e-11)]:
        A.need(0<=A.finite(r['numerical_consistency'][k])<=limit,'ORIGINAL_NUMERIC_RECEIPT:'+k)
    A.need(saved==r['saved_verification'] and saved['accepted_saved_states'] is True,'ORIGINAL_SAVED_CHECK_EXACT_COPY')
    fixed={'frames':8320,'slots':20775168,'exact_integer_oracle_steps':4096,'independent_continuous_transitions':8192,
           'independent_baseline_transitions':8192,'complete_records':64,'independent_score_rows':20480,
           'actor_imports_by_verifier':0,'actor_calls_by_verifier':0,'regenerated_observations':0}
    for k,v in fixed.items():A.need(saved[k]==v,'SAVED_CHECK_RECORDED_COUNT:'+k)
    limits={k:2e-12 for k in ('baseline_prediction','baseline_joint','gaussian_prediction','direct_prediction','gaussian_joint','direct_joint','gaussian_summary','direct_summary')}
    limits.update(original_baseline_nll=1e-10,saved_step_scores=1e-10,saved_stream_metrics=1e-10)
    A.need(set(saved['maximum_errors'])==set(limits),'ALL_SAVED_NUMERICAL_MAXIMA')
    for k,tol in limits.items():A.need(0<=A.finite(saved['maximum_errors'][k])<=tol,'SAVED_NUMERICAL_MAXIMUM:'+k)
    A.need(set(r['families'])=={x[0] for x in FAMILIES} and set(r['model_ids'])==set(METHODS[:4]),'COMPLETE_FIXED_FAMILIES_MODELS')
    return r,saved
def make_archive(out,case_files,audit_files,source_files):
    target=out/'PRED_V4_SAVED_AUDIT_COMPLETE.private.zip'
    members=[]
    for name,d in case_files.items():members.append(('original_case/'+name,A.CASE/name,d))
    for name,d in source_files.items():members.append(('audit_source/'+name,SOURCE/name,d))
    for name,d in audit_files.items():members.append(('audit_actual/'+name,out/name,d))
    config=out/'CONFIG.private.json';members.append(('audit_control/CONFIG.private.json',config,A.hash_file(config,8*A.MIB)))
    index={name:d for name,p,d in members}
    A.need(len(index)==len(members)<=640,'UNIQUE_BOUNDED_PRIVATE_MEMBERS')
    A.create(out/'PRIVATE_ARCHIVE_CONTENTS.json',A.wire(index))
    members.append(('audit_actual/PRIVATE_ARCHIVE_CONTENTS.json',out/'PRIVATE_ARCHIVE_CONTENTS.json',A.hash_file(out/'PRIVATE_ARCHIVE_CONTENTS.json',8*A.MIB)))
    with zipfile.ZipFile(target,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=1,allowZip64=False) as z:
        for name,p,d in members:
            checks_cpu_wall()
            zi=zipfile.ZipInfo(name);zi.date_time=(1980,1,1,0,0,0);zi.external_attr=(stat.S_IFREG|0o600)<<16;zi.compress_type=zipfile.ZIP_DEFLATED;zi._compresslevel=1
            h=hashlib.sha256();n=0
            with p.open('rb') as f,z.open(zi,'w') as w:
                while True:
                    b=A.read_part(f,A.MIB)
                    if not b:break
                    h.update(b);n+=len(b);w.write(b)
            A.need({'bytes':n,'sha256':h.hexdigest()}==d,'PRIVATE_ARCHIVE_SOURCE_BYTES_CHANGED')
    os.chmod(target,0o600)
    with target.open('rb') as f:os.fsync(f.fileno())
    with zipfile.ZipFile(target) as z:
        A.need(len(z.infolist())==len(members) and set(z.namelist())=={x[0] for x in members},'PRIVATE_COMPLETE_MEMBER_SET')
        for name,p,d in members:
            h=hashlib.sha256();n=0
            with z.open(name) as f:
                while True:
                    b=A.read_part(f,A.MIB)
                    if not b:break
                    n+=len(b);h.update(b)
            A.need({'bytes':n,'sha256':h.hexdigest()}==d,'PRIVATE_FULL_CRC_SHA_READBACK')
    return {'path':str(target),**A.hash_file(target,512*A.MIB),'members':len(members),
            'all_original_case_files_included_directly':True,'compressed_container_is_new_not_original_run_ZIP':True}

def main():
    resource.setrlimit(resource.RLIMIT_CPU,(90,95))
    resource.setrlimit(resource.RLIMIT_AS,(512*A.MIB,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(512*A.MIB,)*2)
    A.DEADLINE=STARTED+WALL
    def alarm(*_):raise TimeoutError('SAVED_ONLY_AUDIT_120_SECONDS')
    signal.signal(signal.SIGALRM,alarm)
    signal.setitimer(signal.ITIMER_REAL,max(.001,A.DEADLINE-time.monotonic()))
    p=argparse.ArgumentParser()
    p.add_argument('--config',required=True);p.add_argument('--config-sha256',required=True)
    args=p.parse_args();out=None
    try:
        config_raw=A.read(A.path(args.config),2*A.MIB)
        A.need(A.sha(config_raw)==args.config_sha256,'AUDIT_CONFIG_IDENTITY')
        c=A.loads(config_raw)
        A.need(c['schema']=='hepta.pred-v4-saved-audit-config.v1' and c['case_root']==str(A.CASE),'FIXED_ACTUAL_CASE')
        frozen=source_check(c['audit_source_freeze_sha256'])
        admission_path=A.descriptor(c['root_readonly_admission'],65536)
        admission=A.document(admission_path,65536)
        A.need(admission['schema']=='hepta.pred-v4-readonly-audit-admission.v1' and admission['admitted'] is True
               and admission['audit_source_freeze_sha256']==c['audit_source_freeze_sha256']
               and admission['case_root']==str(A.CASE) and admission['provider_job_id']==A.JOB
               and admission['scientific_calls_admitted']==0 and admission['audit_attempts_admitted']==1
               and admission['automatic_retries']==0,'ROOT_ONCE_SAVED_ONLY_AUTHORITY')
        out=A.path(c['output_root'])
        expected=Path('/home/qian-qi/HeptaRuntimeTasks/wsp-pred-v4-saved-audit-bd719729-v2/actual_once')
        A.need(out==expected and not out.exists() and not out.is_relative_to(A.CASE)
               and admission['output_root']==str(out),'FRESH_SEPARATE_AUDIT_OUTPUT')
        limits={'cpu_quota_percent':100,'memory_max_bytes':536870912,'nice':15,'timeout_seconds':125}
        A.need(c['provider_request']==admission['provider_request']==limits,'EXACT_READONLY_RESOURCE_REQUEST')
        A.need(sys.implementation.name=='cpython' and sys.version_info[:3]==(3,12,3)
               and sys.platform=='linux' and platform.machine()=='x86_64' and sys.byteorder=='little','FIXED_STDLIB_AUDITOR_PLATFORM')
        A.need(not any(k in sys.modules for k in FORBIDDEN),'NO_TARGET_MODULE_PRELOADED')
        out.mkdir(mode=0o700,parents=False);A.dirsync(out.parent)
        install_guard(out)
        A.create(out/'CONFIG.private.json',config_raw,2*A.MIB)
        A.create(out/'ROOT_AUDIT_ADMISSION.private.json',A.read(admission_path,65536),65536)
        A.create(out/'AUDIT_INTENT.json',A.wire({'schema':'hepta.pred-v4-saved-audit-intent.v1',
             'configuration_sha256':args.config_sha256,'audit_source_freeze_sha256':c['audit_source_freeze_sha256'],
             'original_provider_job_id':A.JOB,'case_root':str(A.CASE),'one_readonly_audit_attempt':True,
             'target_processes_or_calls_admitted':0,'original_run_files_must_remain_unchanged':True}))
        original=A.inventory(A.CASE)
        provider=external_binding(c)
        package=A.CASE/'package';run=A.CASE/'science_once';science=run/'science'
        envraw=A.read(A.CASE/'metadata_once/ENVIRONMENT.json',8*A.MIB)
        A.need(len(envraw)==831413 and A.sha(envraw)==A.ENV_SHA,'ACTUAL_SUCCESSFUL_METADATA_BYTES')
        env=A.loads(envraw)
        A.need(env['schema']=='hepta.pred-fresh-environment.v4' and env['status']=='METADATA_PREPARED'
               and env['source_postcheck'] is True and env['source_freeze_sha256']==A.SOURCE_FREEZE_SHA,'ACTUAL_ORIGINAL_ENVIRONMENT')
        inter=env['snapshot']['interpreter']
        A.need(sys.version==inter['python_version'] and sys.executable==inter['invocation_executable']
               and sys.prefix==inter['prefixes']['prefix'] and sys.base_prefix==inter['prefixes']['base_prefix'],'AUDITOR_USES_QUALIFIED_NOMINAL_VENV')
        flags={k:getattr(sys.flags,k) for k in ('isolated','ignore_environment','no_user_site','no_site','safe_path','dont_write_bytecode','optimize')}
        A.need(flags==inter['startup_flags'] and list(STARTUP_SYS_PATH[1:])==inter['startup_sys_path'],
               'SAME_ISOLATED_IMPORT_PATH_EXCEPT_EXPLICIT_AUDIT_SOURCE_PREFIX')
        protocol_raw=A.read(package/'PROTOCOL.v3.json',65536)
        A.need(A.sha(protocol_raw)==A.PROTOCOL_SHA,'ORIGINAL_SCIENCE_PROTOCOL')
        protocol=A.loads(protocol_raw)
        original_source(package,protocol)
        registration=A.document(package/'SEED_REGISTRATION.v3.json',65536)
        A.need(registration['original_freshness_gate_pass'] is False
               and registration['original_overlap_seed_count']==32 and registration['original_overlap_mirrored_flows']==64
               and registration['all_known_listed_ranges_disjoint'] is True
               and registration['new_seed_base']==202701030900000,'OLD_EXPOSURE_AND_NEW_REGISTERED_RANGE')
        wanted_seeds=[202701030900000+10000*g+i for g in range(2) for i in range(16)]
        A.need(registration['new_ordered_seed_ids']==wanted_seeds,'COMPLETE_NEW_SEED_REGISTRATION')
        A.need(protocol['sampling']['seed_base']==202701030900000
               and protocol['sampling']['family_seed_offset']==10000
               and protocol['sampling']['pairs_per_family']==16
               and protocol['sampling']['observations_per_flow']==64,'ORIGINAL_SEED_ONLY_PROTOCOL')
        runtime_before=runtime_check(env)
        lifecycle=verify_lifecycle(run,env,protocol,c)
        result,saved=numeric_receipts(science,protocol)
        intent=A.document(science/'INTENT.json',A.MIB)
        A.need(intent['protocol_sha256']==A.PROTOCOL_SHA and intent['source_before']==protocol['sources']
               and intent['expected_calls']==protocol['maximum_calls'],'ORIGINAL_CHILD_INTENT')
        manifest=A.document(run/'ARTIFACT_MANIFEST.json',A.MIB)
        actual={k.removeprefix('science_once/'):v for k,v in original.items() if k.startswith('science_once/')}
        A.need(set(actual)==set(manifest)|{'ARTIFACT_MANIFEST.json','OWNER_TERMINAL.json'},'EXACT_OWNER_FINAL_FILE_SET')
        A.need(all(actual[k]==v for k,v in manifest.items()),'ORIGINAL_OWNER_MANIFEST_ALL_BYTES')
        expected_science={'INTENT.json','SAVED_CHECK.json','RESULT.json','CLOSED.json',
                          'markov_iid.RAW.zip','markov_high_hazard.RAW.zip'}
        actual_science={p.name for p in science.iterdir() if p.is_file()}
        A.need(actual_science==expected_science,'NO_MISSING_OR_EXTRA_SCIENCE_ROOT_ARTIFACT')
        summaries={};trace_receipts={};archive_receipts={}
        for group,(family,_) in enumerate(FAMILIES):
            A.tick();folder=science/family
            A.need(A.read(folder/'PROTOCOL.json',65536)==A.canonical(protocol)+b'\n','FAMILY_CANONICAL_SERIALIZATION_OF_FROZEN_PROTOCOL')
            records=family_inputs(folder,group)
            trace_receipts[family]=read_trace(folder/'STATES.f64b',group,result['model_ids'],A.document(folder/'TRACE_INFO.json',4096))
            A.need(trace_receipts[family]['original_state_bits_sha256']==saved['original_state_bits_sha256'][family],'ORIGINAL_SAVED_VERIFIER_LOGICAL_BIT_IDENTITY')
            read_baseline_logs(folder/'BASELINE_LOG_JOINT.npy',records)
            summaries[family]=audit_family(records,result['families'][family])
            archive_receipts[family]=archive_family(science,folder,result['archives'][family+'.RAW.zip'])
            del records
        fixed={'archive_members_checked':14,'source_members_checked':35,'trace_frames':8320,
               'trace_slots':20775168,'baseline_log_slabs':8320,'saved_records':64,
               'saved_score_rows_aggregated':20480,'pair_metric_values':2240}
        for k,v in fixed.items():A.need(A.COUNTS[k]==v,'COMPLETE_AUDIT_ACCOUNTING:'+k)
        A.need(sum(v['archive']['bytes'] for v in archive_receipts.values())+
               sum(p.stat().st_size for p in science.iterdir() if p.is_file() and p.suffix!='.zip')<=256*A.MIB,'ORIGINAL_COMPLETE_ARTIFACT_CAP')
        runtime_after=runtime_check(env)
        A.need(runtime_before==runtime_after,'RUNTIME_RECHECK_BEFORE_AFTER')
        A.need(A.inventory(A.CASE)==original,'ORIGINAL_CASE_ALL_BYTES_UNCHANGED_AFTER_AUDIT')
        A.need(source_check(c['audit_source_freeze_sha256'])==frozen,'AUDIT_SOURCE_UNCHANGED')
        A.need(not any(k in sys.modules for k in FORBIDDEN),'NO_TARGET_MODULE_IMPORTED')
        A.create(out/'INPUT_CUSTODY_MANIFEST.json',A.wire(original))
        A.create(out/'RUNTIME_RECHECK.json',A.wire({'before':runtime_before,'after':runtime_after,
                'owner_historical_runtime_postcheck_flag':True,'unused_base_executable_is_only_hashed_not_executed':True,
                'runtime_binary_payloads_not_copied_to_archive':True,'all_runtime_descriptors_preserved_in_original_ENVIRONMENT':True}))
        A.create(out/'PAIR_AGGREGATES.json',A.wire(summaries))
        public={'schema':'hepta.pred-v4-saved-independent-review.v1','status':'CHECKS_COMPLETE_CUSTODY_PENDING',
                'original_job_id':A.JOB,'original_result':{'bytes':187727,'sha256':A.RESULT_SHA},
                'source_freeze_sha256':A.SOURCE_FREEZE_SHA,'environment_sha256':A.ENV_SHA,
                'provider_selected_fields_verified_from_frozen_original_record':provider,
                'provider_field_paths_must_be_independently_checked_by_Root':True,
                'owner_child_lifecycle':lifecycle,'original_API_counts':result['actual_calls'],
                'original_generation_counts':result['generation_counts'],'original_statistics_counts':result['statistics_counts'],
                'original_numerical_consistency':result['numerical_consistency'],
                'original_saved_reference_verifier_receipt':saved,
                'new_audit_does_not_rerun_that_verifier':True,'trace_layout_and_bits':trace_receipts,
                'complete_original_archives':archive_receipts,
                'independent_random_seed_units_total':32,'units_per_family':16,'dependent_mirrored_flows':64,
                'PRNG_independence_is_task_model_assumption_not_proven_from_distinct_seeds':True,
                'family_summaries':{k:{a:b for a,b in v.items() if a!='exact_pairs'} for k,v in summaries.items()},
                'bootstrap_exact_reproduction':False,'bootstrap_missing_resampling_matrix_explicit':True,
                'classification_and_terminal_adverse_results_not_dropped':True,
                'new_target_calls':{'actor':0,'model':0,'score_function':0,'reference_transition':0,
                                    'RNG':0,'bootstrap':0,'training':0,'SDK':0,'VM':0,'native':0,'process_spawn':0},
                'saved_float_scalars_aggregated_as_exact_rationals':True,
                'original_score_math_not_recomputed_from_predictions':True,
                'actual_running_cgroup_quota_not_observed':True,'production_adoption_admitted':False,
                'old_12_gates_or_Pocket_quality_not_replaced':True,
                'requires_final_audit_exit0_and_custody_receipt':True}
        A.create(out/'SAVED_REVIEW.public.json',A.wire(public))
        audit_members={p.name:A.hash_file(p,8*A.MIB) for p in sorted(out.iterdir()) if p.is_file() and p.name!='CONFIG.private.json'}
        archive=make_archive(out,original,audit_members,frozen)
        A.need(A.inventory(A.CASE)==original,'ORIGINAL_CASE_UNCHANGED_AFTER_FULL_ARCHIVE')
        A.need(source_check(c['audit_source_freeze_sha256'])==frozen,'AUDIT_CODE_UNCHANGED_AFTER_CUSTODY')
        cpu=checks_cpu_wall()
        terminal={'schema':'hepta.pred-v4-saved-audit-terminal.v1','status':'completed','saved_audit_pass':True,
                  'original_provider_job_id':A.JOB,'private_archive':archive,
                  'original_case_files':len(original),'original_case_bytes':sum(x['bytes'] for x in original.values()),
                  'counters':dict(A.COUNTS),'counts_are_completed_instrumented_operations_not_OS_syscall_tracing':True,
                  'counter_snapshot_precedes_terminal_hash_and_serialization_reads':True,
                  'original_source_runtime_and_case_unchanged':True,'no_original_file_writes':True,
                  'new_target_calls_all_zero':True,'all_saved_metrics_and_original_traces_retained':True,
                  'audit_result':A.hash_file(out/'SAVED_REVIEW.public.json',8*A.MIB),
                  'pair_aggregates':A.hash_file(out/'PAIR_AGGREGATES.json',8*A.MIB),
                  'elapsed_before_final_fsync_seconds':time.monotonic()-STARTED,'process_cpu_seconds':cpu,
                  'maxrss_bytes':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
                  'private_capability_values_not_published':True,
                  'authoritative_audit_external_exit0_still_required':True,'production_adoption_admitted':False}
        A.create(out/'AUDIT_TERMINAL.json',A.wire(terminal));A.dirsync(out)
        checks_cpu_wall();signal.setitimer(signal.ITIMER_REAL,0)
        print(A.wire({'completed':True,'terminal':A.hash_file(out/'AUDIT_TERMINAL.json',8*A.MIB),'private_archive':archive,'new_scientific_calls':0}).decode(),end='',flush=True)
        return 0
    except BaseException as exc:
        signal.setitimer(signal.ITIMER_REAL,0)
        if out is not None and out.is_dir():
            failure={'schema':'hepta.pred-v4-saved-audit-failure.v1','status':'failed_or_incomplete','error':repr(exc),
                     'traceback':traceback.format_exc(),'elapsed_seconds':time.monotonic()-STARTED,
                     'counters_partial_completed_operations_lower_bound':dict(A.COUNTS),
                     'no_automatic_retry':True,'partial_custody_preserved':True,'original_run_status_not_rewritten':True,
                     'does_not_infer_zero_reads_from_missing_counters':True,'scientific_result_not_recomputed':True}
            if not (out/'FAILURE.json').exists():
                try:A.create(out/'FAILURE.json',A.wire(failure))
                except BaseException:pass
        raise

if __name__=='__main__':raise SystemExit(main())
