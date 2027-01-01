"""One fresh run, one owned child PGID. No automatic scientific retry."""
import sys
STARTUP_SYS_PATH=tuple(sys.path)
sys.dont_write_bytecode=True
import time
STARTED=time.monotonic()
import argparse,os,resource,signal,subprocess,traceback
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import PACKAGE,MIB,need,wire,sha,loads,identity,read_desc,create,package_check,runtime_check,tree_sizes,fsync_dir,exact_path,require_interpreter

HARD=STARTED+390
CHILD_WALL=360
CONSOLE_CAP=8*MIB
OWNED_SIGNALS={signal.SIGALRM,signal.SIGTERM,signal.SIGINT,signal.SIGXCPU}

def alarm(*_):raise TimeoutError('OWNER_ABSOLUTE_390_SECONDS')

def child_limits():
    # POSIX signal masks survive exec. Never leave the worker alarm/CPU/stop
    # signals blocked by the parent's short process-registration critical section.
    signal.pthread_sigmask(signal.SIG_UNBLOCK,OWNED_SIGNALS)
    resource.setrlimit(resource.RLIMIT_CPU,(300,330))
    resource.setrlimit(resource.RLIMIT_AS,(1024*MIB,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(128*MIB,)*2)

def cpu_self():
    r=resource.getrusage(resource.RUSAGE_SELF);return r.ru_utime+r.ru_stime

def cpu_live(pid):
    raw=Path('/proc',str(pid),'stat').read_text()
    tail=raw.rsplit(')',1)[1].strip().split()
    need(len(tail)>12,'PROC_STAT_LAYOUT')
    return (int(tail[11])+int(tail[12]))/os.sysconf('SC_CLK_TCK')

def exited_without_reap(p):
    return os.waitid(os.P_PID,p.pid,os.WEXITED|os.WNOHANG|os.WNOWAIT)

def cleanup(p,state):
    """Retain our direct child's PID until the single group cleanup then wait4."""
    if state['reaped']:return
    need(time.monotonic()<HARD,'CLEANUP_WITHIN_ORIGINAL_OUTER_DEADLINE')
    if not state['group_cleanup_attempted']:
        # Popen has not been polled/reaped. Its direct-child PID cannot be reused.
        state['group_cleanup_attempted']=True
        try:os.killpg(p.pid,signal.SIGKILL);state['group_cleanup_signal_sent']=True
        except ProcessLookupError:state['group_absent_at_cleanup']=True
    while exited_without_reap(p) is None:
        need(time.monotonic()<HARD,'CLEANUP_HARD_DEADLINE')
        time.sleep(min(.01,max(0,HARD-time.monotonic())))
    pid,status,usage=os.wait4(p.pid,0)
    need(pid==p.pid,'SOLE_DIRECT_CHILD_REAP')
    p.returncode=os.waitstatus_to_exitcode(status)
    state.update(reaped=True,child_exit_code=p.returncode,child_cpu_seconds=usage.ru_utime+usage.ru_stime,
                 child_maxrss_bytes=usage.ru_maxrss*1024)

def main():
    need(not (signal.pthread_sigmask(signal.SIG_BLOCK,set()) & OWNED_SIGNALS),'ENTRY_OWNED_SIGNALS_UNBLOCKED')
    for sig in OWNED_SIGNALS:signal.signal(sig,alarm)
    signal.setitimer(signal.ITIMER_REAL,max(.001,HARD-time.monotonic()))
    resource.setrlimit(resource.RLIMIT_CPU,(300,330))
    resource.setrlimit(resource.RLIMIT_AS,(1024*MIB,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(128*MIB,)*2)
    parser=argparse.ArgumentParser();parser.add_argument('--config',required=True);parser.add_argument('--config-sha256',required=True)
    args=parser.parse_args();p=None;out=None;stdout=stderr=None
    state={'popen_attempts':0,'direct_children_created':0,'group_cleanup_attempted':False,
           'group_cleanup_signal_sent':False,'group_absent_at_cleanup':False,'reaped':False,
           'child_exit_code':None,'child_cpu_seconds':None,'child_maxrss_bytes':None}
    try:
        raw=Path(args.config).read_bytes();need(len(raw)<=65536 and sha(raw)==args.config_sha256,'CONFIG_IDENTITY')
        c=loads(raw);need(c['schema']=='hepta.pred-fresh-owned-run-config.v4','CONFIG_SCHEMA')
        need(c['package_root']==str(PACKAGE),'EXACT_PACKAGE_ROOT')
        freeze=package_check(c['source_freeze_sha256'])
        protocol=loads((PACKAGE/'PROTOCOL.v3.json').read_bytes())
        registration=loads((PACKAGE/'SEED_REGISTRATION.v3.json').read_bytes())
        need(protocol['sampling']['seed_base']==202701030900000 and registration['new_seed_base']==202701030900000,
             'FIXED_FRESH_SEED_ONLY_NAMESPACE')
        need(registration['original_freshness_gate_pass'] is False and registration['all_known_listed_ranges_disjoint'] is True,
             'OLD_EXPOSURE_PRESERVED_AND_LISTED_DISJOINTNESS')
        e=loads(read_desc(c['environment']))
        need(e['schema']=='hepta.pred-fresh-environment.v4' and e['status']=='METADATA_PREPARED'
             and e['source_freeze_sha256']==c['source_freeze_sha256'] and e['source_postcheck'] is True,'ACTUAL_PREPARED_ENVIRONMENT')
        need(e['source_protocol']==identity(PACKAGE/'PROTOCOL.v3.json') and e['package_root']==str(PACKAGE),'ACTUAL_ENVIRONMENT_SOURCE_BINDING')
        require_interpreter(e['snapshot'],STARTUP_SYS_PATH)
        review=loads(read_desc(c['independent_execution_review']))
        need(review['schema']=='hepta.pred-fresh-execution-review.v4' and review['review_pass'] is True
             and review['source_freeze_sha256']==c['source_freeze_sha256'] and review['environment_sha256']==c['environment']['sha256']
             and review['exact_original_scientific_budgets_preserved'] is True and review['fresh_seed_registration_verified'] is True
             and review['production_adoption_admitted'] is False,'INDEPENDENT_SOURCE_ENVIRONMENT_OWNER_REVIEW')
        a=loads(read_desc(c['root_admission']))
        need(a['schema']=='hepta.pred-fresh-root-admission.v4' and a['admitted'] is True
             and a['source_freeze_sha256']==c['source_freeze_sha256'] and a['environment_sha256']==c['environment']['sha256']
             and a['execution_review_sha256']==c['independent_execution_review']['sha256']
             and a['scientific_attempts_admitted']==1 and a['automatic_retries']==0 and a['production_adoption_admitted'] is False,
             'ROOT_UNIQUE_SCIENTIFIC_DISPATCH_AUTHORITY')
        need(c['provider_request']=={'route':'ROG_ISOLATED_CPU_ORIGINAL_BUDGET','host':'rog','timeout_seconds':390,
             'cpu_quota_percent':100,'memory_max_bytes':1073741824,'nice':15},'UNCHANGED_EXPLICIT_PROVIDER_RESOURCE_REQUEST')
        need(a['provider_request']==c['provider_request'] and a['normal_route_mismatch_evidence_bound'] is True,'ROOT_ACTUAL_RESOURCE_ROUTE_BINDING')
        before_runtime=runtime_check(e['snapshot']['runtime_files'])
        out=exact_path(c['run_root']);need(not out.exists() and not out.is_relative_to(PACKAGE),'FRESH_CREATE_ONLY_RUN_ROOT')
        need(a['run_root']==str(out),'ROOT_EXACT_NEW_RUN_ROOT')
        need(HARD-time.monotonic()>CHILD_WALL+2,'FULL_UNCHANGED_MAIN_BUDGET_AVAILABLE')
        out.mkdir(mode=0o700,parents=False);fsync_dir(out.parent)
        intent={'schema':'hepta.pred-fresh-owned-intent.v4','configuration_sha256':args.config_sha256,
          'source_freeze_sha256':c['source_freeze_sha256'],'protocol':identity(PACKAGE/'PROTOCOL.v3.json'),
          'environment':c['environment'],'independent_execution_review':c['independent_execution_review'],
          'root_admission':c['root_admission'],'provider_request':c['provider_request'],
          'planned_scientific_children':1,'automatic_retry':False,'full_main_wall_seconds':360,
          'outer_total_seconds':390,'old_duplicate_protocol_not_executed':True}
        create(out/'DISPATCH_INTENT.json',wire(intent))
        env=dict(os.environ);env.update(protocol['thread_environment'])
        for k in ('LD_PRELOAD','LD_LIBRARY_PATH','PYTHONPATH','PYTHONHOME'):need(not env.get(k),'UNCHANGED_EMPTY_LOADER_ENVIRONMENT')
        stdout=(out/'stdout.log').open('xb');stderr=(out/'stderr.log').open('xb')
        os.fchmod(stdout.fileno(),0o600);os.fchmod(stderr.fileno(),0o600)
        command=[e['snapshot']['interpreter']['invocation_executable'],'-I','-B',str(PACKAGE/'control/scientific_entry.py'),
                 '--environment',c['environment']['path'],'--environment-bytes',str(c['environment']['bytes']),
                 '--environment-sha256',c['environment']['sha256'],'--freeze-sha256',c['source_freeze_sha256'],
                 '--output',str(out/'science'),'--startup-receipt',str(out/'CHILD_INTERPRETER.json')]
        child_started=time.monotonic();child_deadline=min(child_started+CHILD_WALL,HARD-2)
        state['popen_attempts']=1
        previous_mask=signal.pthread_sigmask(signal.SIG_BLOCK,OWNED_SIGNALS)
        try:
            p=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,cwd=out,
                               env=env,start_new_session=True,preexec_fn=child_limits,close_fds=True)
            state['direct_children_created']=1;state['pid']=p.pid;state['pgid']=p.pid
        finally:signal.pthread_sigmask(signal.SIG_SETMASK,previous_mask)
        need(os.getpgid(p.pid)==p.pid,'ONE_OWNED_NEW_PGID')
        create(out/'PROCESS_STARTED.json',wire({'command':command,'pid':p.pid,'pgid':p.pid,
            'child_budget_includes_spawn_and_python_startup':True,'monotonic_child_deadline':child_deadline,
            'monotonic_outer_deadline':HARD,'owner_wall_before_spawn_seconds':child_started-STARTED}))
        while True:
            need(time.monotonic()<child_deadline,'MAIN_360_SECONDS_INCLUDING_STARTUP')
            need(os.fstat(stdout.fileno()).st_size+os.fstat(stderr.fileno()).st_size<=CONSOLE_CAP,'COMBINED_CONSOLE_CAP')
            # The original child RLIMIT remains 300/330. This extra aggregate
            # acceptance guard is stricter, never an enlargement of that budget.
            need(cpu_self()+cpu_live(p.pid)<=300,'AGGREGATE_OWNER_CHILD_CPU_SOFT_CAP')
            tree_sizes(out)
            if exited_without_reap(p) is not None:break
            time.sleep(.05)
        state['exit_observed_WNOWAIT']=True
        cleanup(p,state)
        need(p.returncode==0,'AUTHORITATIVE_CHILD_EXIT_ZERO')
        stdout.flush();stderr.flush();os.fsync(stdout.fileno());os.fsync(stderr.fileno())
        need(os.fstat(stdout.fileno()).st_size+os.fstat(stderr.fileno()).st_size<=CONSOLE_CAP,'FINAL_COMBINED_CONSOLE_CAP')
        stdout.close();stderr.close();stdout=stderr=None
        child_identity=loads((out/'CHILD_INTERPRETER.json').read_bytes())
        need(child_identity['schema']=='hepta.pred-fresh-child-interpreter.v4' and child_identity['pre_science_startup_verified'] is True
             and child_identity['source_freeze_sha256']==c['source_freeze_sha256'] and child_identity['environment']==c['environment']
             and child_identity['interpreter']==e['snapshot']['interpreter'],'ACTUAL_CHILD_USED_PINNED_NOMINAL_VENV')
        result=loads((out/'science/RESULT.json').read_bytes());closed=loads((out/'science/CLOSED.json').read_bytes())
        need(result['completed_diagnostic'] is True and result['production_adoption'] is False and closed['complete'] is True,'COMPLETE_UNPROMOTED_DIAGNOSTIC')
        need(closed['result']==identity(out/'science/RESULT.json') and closed['source_unchanged'] is True
             and closed['protocol_sha256']==identity(PACKAGE/'PROTOCOL.v3.json')['sha256'],'CLOSED_ARTIFACT_BINDING')
        need(result['generation_counts']=={'rng_instances':32,'categorical_draws':4096,'base_observations':2048,'delivered_mirrored_observations':4096},'EXACT_GENERATOR_COUNTS')
        for k,v in protocol['maximum_calls'].items():
            need(result['actual_calls']['entered'][k]==result['actual_calls']['completed'][k]==v
                 and result['actual_calls']['failed'].get(k,0)==0,'ALL_FROZEN_CALLS_COMPLETE:'+k)
        for g,f in enumerate(('markov_iid','markov_high_hazard')):
            rows=loads((out/'science'/f/'INPUTS.json').read_bytes())
            need([(r['family'],r['pair'],r['mirror'],r['seed']) for r in rows]==
                 [(f,i,m,202701030900000+10000*g+i) for i in range(16) for m in (1,-1)],'ACTUAL_FROZEN_FRESH_SEED_IDENTITIES')
            arc=out/'science'/(f+'.RAW.zip')
            need(identity(arc)==result['archives'][arc.name] and arc.stat().st_size<=120*MIB,'BOTH_COMPLETE_ORIGINAL_FAMILY_ARCHIVES')
        package_check(c['source_freeze_sha256']);require_interpreter(e['snapshot'],STARTUP_SYS_PATH)
        after_runtime=runtime_check(e['snapshot']['runtime_files'])
        need(before_runtime==after_runtime,'UNCHANGED_BOUND_RUNTIME')
        manifest={str(f.relative_to(out)):identity(f) for f in sorted(out.rglob('*')) if f.is_file()}
        create(out/'ARTIFACT_MANIFEST.json',wire(manifest));tree_sizes(out)
        need(time.monotonic()<HARD-1 and cpu_self()+state['child_cpu_seconds']<=300,'FINAL_WALL_AND_AGGREGATE_CPU_ELIGIBILITY')
        terminal={'schema':'hepta.pred-fresh-owned-terminal.v4','status':'completed','state':state,
          'source_postcheck':True,'runtime_postcheck':True,'actual_seed_identity_check':True,
          'old_run_statuses_unchanged':True,'automatic_retry':False,'production_adoption':False,
          'child_wall_before_owner_checks_seconds':time.monotonic()-child_started,
          'owner_cpu_seconds':cpu_self(),'aggregate_cpu_seconds':cpu_self()+state['child_cpu_seconds'],
          'elapsed_before_terminal_fsync_seconds':time.monotonic()-STARTED,
          'success_also_requires_external_exit0_and_deadline_receipt':True}
        create(out/'OWNER_TERMINAL.json',wire(terminal));fsync_dir(out)
        tree_sizes(out)
        need(time.monotonic()<HARD and cpu_self()+state['child_cpu_seconds']<=300,'AFTER_FSYNC_HARD_SUCCESS_GATE')
        signal.setitimer(signal.ITIMER_REAL,0)
        print(wire({'completed':True,'owner_terminal':identity(out/'OWNER_TERMINAL.json'),'production_adoption':False}).decode(),end='',flush=True)
        return 0
    except BaseException as exc:
        cleanup_error=None
        if p is not None and not state['reaped']:
            try:cleanup(p,state)
            except BaseException as cexc:cleanup_error=repr(cexc)
        for f in (stdout,stderr):
            if f is not None:
                try:f.flush();os.fsync(f.fileno());f.close()
                except BaseException:pass
        if out is not None and out.exists() and time.monotonic()<HARD:
            failure={'schema':'hepta.pred-fresh-owned-failure.v4','status':'failed_or_unknown','error':repr(exc),
                'traceback':traceback.format_exc(),'state':state,'cleanup_error':cleanup_error,
                'scientific_counts_require_original_child_files_and_provider_terminal':True,
                'missing_result_does_not_imply_zero_science':True,'partial_files_preserved':True,
                'no_retry':True,'production_adoption':False,'elapsed_before_failure_fsync_seconds':time.monotonic()-STARTED}
            if not (out/'OWNER_FAILURE.json').exists():create(out/'OWNER_FAILURE.json',wire(failure))
        signal.setitimer(signal.ITIMER_REAL,0)
        raise

if __name__=='__main__':raise SystemExit(main())
