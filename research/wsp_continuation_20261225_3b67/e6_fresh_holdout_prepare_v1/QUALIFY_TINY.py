"""Prepared one-shot synthetic NumPy/statistics qualification; no Actor or fresh world."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback
import types

HERE=Path(__file__).resolve().parent
OPERATION='wsp-3b67-e6-fresh-holdout-contract-tiny-v1-q1'
LIMITS={'CPU_soft_seconds':30,'CPU_hard_seconds':35,'alarm_seconds':45,
        'outer_seconds':60,'outer_grace_seconds':3,'address_space_bytes':536870912,
        'cgroup_memory_max_bytes':536870912,'cgroup_cpu_percent_max':100,
        'nice_minimum':19,'artifact_file_bytes':4194304,'artifact_total_bytes':8388608}


def need(ok,message):
    if not ok:raise ValueError(message)


def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def doc(raw):
    def pairs(items):
        value={}
        for key,item in items:
            need(key not in value,'DUPLICATE_KEY');value[key]=item
        return value
    def bad(_):raise ValueError('NONFINITE_JSON')
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)


def ver(s):return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode,s.st_nlink)


def read(path,cap):
    need(path.is_absolute() and path.resolve(strict=True)==path,'CANONICAL_SOURCE')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as f:
        a=os.fstat(f.fileno());need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size<=cap,'SOURCE_BOUND')
        raw=f.read(cap+1);b=os.fstat(f.fileno())
    need(ver(a)==ver(b)==ver(path.lstat()) and len(raw)==a.st_size<=cap,'STABLE_READ')
    return raw,ver(a)


def load(name,raw,path):
    need(name not in sys.modules,'FRESH_SOURCE_MODULE')
    m=types.ModuleType(name);m.__file__=str(path);sys.modules[name]=m
    exec(compile(raw,str(path),'exec'),m.__dict__)
    return m


def limits():
    for key,a,b in ((resource.RLIMIT_CPU,30,35),(resource.RLIMIT_AS,512<<20,512<<20),
                    (resource.RLIMIT_FSIZE,4<<20,4<<20)):
        old=resource.getrlimit(key)
        need((old[0]==resource.RLIM_INFINITY or old[0]>=a)
             and (old[1]==resource.RLIM_INFINITY or old[1]>=b),'NO_LIMIT_WEAKENING')
        resource.setrlimit(key,(a,b))
    need(os.getpriority(os.PRIO_PROCESS,0)>=19,'SUPERVISED_NICE')
    allowed=os.sched_getaffinity(0);need(bool(allowed),'AFFINITY')
    os.sched_setaffinity(0,{min(allowed)})
    def expired(*_):raise TimeoutError('TINY_BOUNDED_TIME')
    signal.signal(signal.SIGALRM,expired);signal.signal(signal.SIGXCPU,expired);signal.alarm(45)


def resources():
    def small(path):
        with open(path,'rb') as f:raw=f.read(65537)
        need(len(raw)<=65536,'RESOURCE_READ_CAP');return raw.decode('ascii').strip()
    rows=small('/proc/self/cgroup').splitlines();cg=[v[3:] for v in rows if v.startswith('0::')]
    need(len(cg)==1 and cg[0].startswith('/') and '..' not in Path(cg[0]).parts,'CGROUP_V2')
    p=Path('/sys/fs/cgroup')/cg[0].lstrip('/')
    values={n:small(p/n) for n in ('memory.max','memory.current','cpu.max')}
    cpu=values['cpu.max'].split()
    need(values['memory.max'].isdigit() and 0<int(values['memory.max'])<=512<<20
         and len(cpu)==2 and all(v.isdigit() for v in cpu) and 0<int(cpu[0])<=int(cpu[1]),
         'ACTUAL_TINY_CGROUP_CAPS')
    return {'path':str(p),'files':values,'affinity':sorted(os.sched_getaffinity(0)),
            'nice':os.getpriority(os.PRIO_PROCESS,0),
            'rlimits':{k:list(resource.getrlimit(getattr(resource,k))) for k in ('RLIMIT_CPU','RLIMIT_AS','RLIMIT_FSIZE')}}


def no_other_model_imports():
    need(not any(n.split('.')[0] in {'torch','jax','scipy','tensorflow'} for n in sys.modules),
         'NO_MODEL_OR_SOLVER_FRAMEWORK')


def main():
    from collections import Counter
    need(len(sys.argv)==3 and all(len(v)==64 and all(c in '0123456789abcdef' for c in v)
                                for v in sys.argv[1:]),'REQUEST_AND_APPROVAL_SHA')
    need(sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode
         and not sys.flags.optimize,'ISOLATED_SYNTHETIC_ENTRY')
    request_raw,rv=read(HERE/'TINY_REQUEST.json',1<<20)
    approval_raw,av=read(HERE/'ROOT_TINY_EXECUTION_APPROVAL.json',1<<20)
    need(pin(request_raw)['sha256']==sys.argv[1] and pin(approval_raw)['sha256']==sys.argv[2], 'PINNED_CONTROLS')
    request,approval=doc(request_raw),doc(approval_raw)
    need(request['schema']=='hepta.e6.fresh-holdout.tiny-request.v1'
         and request['operation_key']==OPERATION and request['limits']==LIMITS
         and approval['schema']=='hepta.e6.fresh-holdout.tiny-root-approval.v1'
         and approval['operation_key']==OPERATION and approval['authorized'] is True
         and type(approval['allowed_runs']) is int and approval['allowed_runs']==1
         and approval['request']==pin(request_raw) and approval['entry']==request['entry']
         and approval['freeze']==request['freeze'],'ONE_APPROVED_SYNTHETIC_RUN')
    out=HERE/'tiny_q1';out.mkdir(mode=0o700,exist_ok=False)
    start,cpu=time.monotonic(),time.process_time()
    guard=np=env=profile=env_contract=fenv_module=fenv=fenv_before=dependency=fenv_contract=None
    fixture_result=expected=failure=None
    counts=Counter();after_errors=[];before_resource=after_resource=None;after={}
    numeric_profile_before=numeric_profile_after=fenv_after=None
    try:
        limits();sys.set_int_max_str_digits(100000);no_other_model_imports();before_resource=resources()
        need('numpy' not in sys.modules,'NEW_FIXED_NUMPY_IMPORT')
        freeze_raw,fv=read(HERE/'FREEZE_PREPARED.json',2<<20)
        need(pin(freeze_raw)==request['freeze'],'SOURCE_FREEZE')
        freeze=doc(freeze_raw);entries={r['path']:{k:r[k] for k in ('bytes','sha256')} for r in freeze['members']}
        need(len(entries)==len(freeze['members']) and entries['QUALIFY_TINY.py']==request['entry']
             and entries['PROTOCOL_PREPARED.json']==request['protocol'], 'TINY_ENTRY_AND_PROTOCOL_PIN')
        bootstrap={}
        for name in ('QUALIFY_TINY.py','RUN.py','evidence_io.py','bound_io.py'):
            raw,v=read(HERE/name,2<<20);need(pin(raw)==entries[name],'BOOTSTRAP_PIN');bootstrap[name]=(raw,v)
        load('evidence_io',bootstrap['evidence_io.py'][0],HERE/'evidence_io.py')
        bounded=load('bound_io',bootstrap['bound_io.py'][0],HERE/'bound_io.py');guard=bounded.Guard()
        for name,raw,v,cap in (('TINY_REQUEST.json',request_raw,rv,1<<20),
             ('ROOT_TINY_EXECUTION_APPROVAL.json',approval_raw,av,1<<20),('FREEZE_PREPARED.json',freeze_raw,fv,2<<20)):
            guard.remember(HERE/name,raw,v,cap)
        for name,(raw,v) in bootstrap.items():guard.remember(HERE/name,raw,v,2<<20)
        entry=guard.load_checked_module('prepared_fresh_entry',bootstrap['RUN.py'][0],HERE/'RUN.py')
        source=entry.source_bytes(guard,freeze)
        env_contract=doc(source['ENVIRONMENT_CONTRACT.private.json'])
        dependency=doc(source['DEPENDENCY_BINARIES.private.json']);fenv_contract=doc(source['FENV_CONTRACT.private.json'])
        env=guard.load_checked_module('environment',source['environment.py'],HERE/'environment.py')
        np,profile,numeric_profile_before=env.open_numpy(guard,HERE,source,env_contract,counts)
        fenv_module=guard.load_checked_module('fp_environment',source['fp_environment.py'],HERE/'fp_environment.py')
        fenv,fenv_before=fenv_module.before(guard,dependency,fenv_contract,counts)
        expected=doc(source['TINY_EXPECTED.json'])
        need(expected['methods']==16 and expected['counts']=={
            'top_level_attempts':40,'returns':17,'expected_refusals':23}
            and expected['conditional_manual_PMFS']==4 and expected['actual_entropy_calls']==0,
            'FIXED_HAND_MENU')
        for name,path in (('rn64_reference','reference/rn64_reference.py'),
             ('selection_contract','selection_contract.py'),('capture_head','reference/capture_head.py'),
             ('actor_check','actor_check.py'),('domain','domain.py'),('controls','controls.py'),
             ('policy_flow','policy_flow.py'),('empirical','empirical.py'),('sampling','sampling.py'),
             ('one_pair_statistics','one_pair_statistics.py'),('actual_policy','actual_policy.py'),
             ('orchestrate','orchestrate.py'),('test_tiny','test_tiny.py')):
            guard.load_checked_module(name,source[path],HERE/path)
        fixture_result=sys.modules['test_tiny'].run_prepared_suite()
        observed=[{k:row[k] for k in ('case','outcome')} for row in fixture_result['top_level_cases']]
        need(fixture_result['methods']==16 and fixture_result['failures']==[] and fixture_result['errors']==[]
             and fixture_result['counts']==expected['counts'] and observed==expected['top_level_cases']
             and fixture_result['conditional_manual_PMFS']==4
             and fixture_result['synthetic_helper_counters'].get('FAKE_entropy_callback_calls')==1
             and all(fixture_result[k]==0 for k in ('actual_Actor_calls','actual_entropy_calls',
                 'generated_worlds','TRAIN_TEST_reads','real_world_PMFS','Core_calls','native_calls'))
             and fixture_result['decision'] is None and fixture_result['adoption_authorized'] is False,
             'ALL_FROZEN_HAND_EXPECTATIONS')
    except BaseException as exc:
        failure={'type':type(exc).__name__,'message':str(exc)[:8192],
                 'traceback':traceback.format_exc(limit=18)[-16384:]}
    finally:
        remaining=signal.alarm(0)
        if np is not None and profile is not None:
            try:numeric_profile_after=env.after(guard,np,profile,env_contract,counts)
            except BaseException as exc:after_errors.append({'gate':'numpy','type':type(exc).__name__,'message':str(exc)[:2048]})
        if fenv is not None:
            try:fenv_after=fenv_module.after(guard,dependency,fenv_contract,counts,fenv,fenv_before)
            except BaseException as exc:after_errors.append({'gate':'fenv','type':type(exc).__name__,'message':str(exc)[:2048]})
        if guard is not None:
            after,file_errors=guard.after();after_errors.extend(file_errors)
        try:
            no_other_model_imports();after_resource=resources()
            if before_resource is not None:
                need(before_resource['path']==after_resource['path'] and all(
                    before_resource['files'][k]==after_resource['files'][k] for k in ('memory.max','cpu.max')), 'RESOURCE_AFTER')
        except BaseException as exc:after_errors.append({'gate':'final','type':type(exc).__name__,'message':str(exc)[:2048]})
        complete=failure is None and fixture_result is not None and not after_errors
        if complete and not (counts['numpy_import_attempts']==counts['numpy_imports']==1
                            and counts['fenv_observations']==2 and counts['numeric_profile_observations']==2):
            complete=False;after_errors.append({'gate':'actual_numeric_counts','message':'NUMERIC_PROFILE_COUNT'})
        output={'schema':'hepta.e6.fresh-holdout.tiny-result.v1','operation_key':OPERATION,
            'passed':complete,'fixture_result':fixture_result,'failure':failure,'after_errors':after_errors,
            'source_before':{} if guard is None else guard.records,'source_after':after,
            'source_after_equal':guard is not None and not after_errors,
            'before_resource':before_resource,'after_resource':after_resource,
            'numeric_profile_before':numeric_profile_before,'numeric_profile_after':numeric_profile_after,
            'floating_controls_before':fenv_before,'floating_controls_after':fenv_after,'environment_counts':dict(counts),
            'actual_python':sys.version,'actual_executable':sys.executable,
            'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-start,
            'maxrss_KiB_linux':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            'alarm_remaining_when_cancelled':remaining,'alarm_excludes_final_hash_and_publication':True,
            'actual_Actor_calls':0,'actual_entropy_calls':0,'fresh_worlds':0,'actual_TRAIN_TEST_reads':0,
            'Core_calls':0,'HIA_native_calls':0,'decision':None,'adoption_authorized':False,
            'original_outer_trusted_terminal_required':True,
            'count_scope':'40 selected top-level checks; nested statistics helpers are not separately instrumented. CPU/wall include them.'}
        raw=(json.dumps(output,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
        need(len(raw)<=4<<20,'TINY_OUTPUT_CAP')
        with (out/'RESULT.json').open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        print(json.dumps({'operation_key':OPERATION,'passed':complete,'RESULT':pin(raw)},sort_keys=True))
    return 0 if complete else 1


if __name__=='__main__':raise SystemExit(main())


