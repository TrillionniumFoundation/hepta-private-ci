"""One isolated phase, released once by its frozen controller."""
import time
CPU0,WALL0=time.process_time(),time.monotonic()
from pathlib import Path
from collections import Counter
from fractions import Fraction
import ast,copy,ctypes,dataclasses,decimal,hashlib,importlib.util,json,math,os,platform,re,resource,signal,stat,struct,sys,types,zlib
ROOT=Path(__file__).absolute().parent
REMOTE='/home/qian-qi/wsp0b80-b49-shared-head-feasibility-v1'
COMMON=('bounded_io','exact_budget','predecessor_checks','terminal_action_interval','body_geometry','export_inputs')
MODULES=dict(prepare=('rational_logit_bounds','modular_zero_rank','logit_system','saved_inputs','phase_tasks'),
    solve=('dual_projection','convex_proposal','logit_system','phase_tasks'),
    actual=('cached_program','actual_producer','phase_tasks'),
    synthetic=('rational_logit_bounds','modular_zero_rank','logit_system','dual_projection','convex_proposal','qualification'))
SOURCE_NAMES={x+'.py' for x in set(COMMON).union(*MODULES.values())}|{
    'event_common.py','numeric_profile.py','joint_deploy.original.py','phase_entry.py',
    'run_real_once.py','run_real_once.sh','run_synthetic_once.sh','verify_qualification.py'}
BOOT={'charged':0,'completed':0,'rows':[]};LOG={'bytes':0}


def need(ok,message):
    if not ok:raise ValueError(message)


def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def bootstrap(path,expected=None):
    path=Path(path);need(path.is_absolute() and '..' not in path.parts,'absolute startup path')
    for p in (path,*path.parents):need(not p.is_symlink(),'no startup symlink')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        a=os.fstat(fd);n=a.st_size
        need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and n<=1<<20 and BOOT['charged']+n<=2<<20,'startup size')
        if expected is not None:need(n==expected['bytes'],'startup expected size')
        BOOT['charged']+=n;parts=[];left=n
        while left:
            part=os.read(fd,min(left,65536));need(bool(part),'complete startup read')
            parts.append(part);left-=len(part);BOOT['completed']+=len(part)
        b=os.fstat(fd);need(all(getattr(a,k)==getattr(b,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')),'stable startup fd')
    finally:os.close(fd)
    raw=b''.join(parts);identity=pin(raw)
    need(expected is None or identity=={k:expected[k] for k in ('bytes','sha256')},'startup SHA')
    BOOT['rows'].append(dict(path=str(path),**identity));return raw


def module(name,raw):
    need(type(raw) is bytes and name not in sys.modules,'one preverified source module')
    result=types.ModuleType(name);result.__file__=str(ROOT/(name+'.py'));result.__package__=''
    sys.modules[name]=result;exec(compile(raw,result.__file__,'exec'),result.__dict__);return result


class Console:
    encoding='utf-8';errors='strict'
    def __init__(self,fd):self.fd,self.buffer=fd,self
    def write(self,value):
        raw=value.encode() if type(value) is str else value
        need(type(raw) is bytes and LOG['bytes']+len(raw)<=64<<10,'whole child log cap')
        LOG['bytes']+=len(raw);v=memoryview(raw)
        while v:
            n=os.write(self.fd,v);need(n>0,'complete stdout/stderr');v=v[n:]
        return len(value)
    def flush(self):pass
    def isatty(self):return False
    def fileno(self):return self.fd


def main():
    sys.stdout,sys.stderr=Console(1),Console(2)
    need(len(sys.argv)==3 and sys.argv[1] in MODULES,'one phase and protocol SHA')
    phase,digest=sys.argv[1:];need(re.fullmatch('[0-9a-f]{64}',digest),'full protocol SHA')
    os.umask(0o077);sys.set_int_max_str_digits(10000)
    need(sys.flags.isolated and sys.flags.dont_write_bytecode and str(ROOT)==REMOTE,'isolated pinned root')
    caps={'prepare':(40,41),'solve':(15,16),'actual':(15,16),'synthetic':(15,16)}[phase]
    resource.setrlimit(resource.RLIMIT_CPU,caps);resource.setrlimit(resource.RLIMIT_AS,(768<<20,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(8<<20,)*2);resource.setrlimit(resource.RLIMIT_NOFILE,(64,64));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    def expired(signum,_frame):raise TimeoutError('fixed phase signal '+str(signum))
    for name in ('SIGALRM','SIGXCPU','SIGTERM','SIGINT'):signal.signal(getattr(signal,name),expired)
    signal.alarm(110)
    allowed=os.sched_getaffinity(0);os.sched_setaffinity(0,{min(allowed)})
    need(os.getpriority(os.PRIO_PROCESS,0)>=15,'inherited nice15')
    raw=sys.stdin.buffer.readline((1<<20)+1)
    need(len(raw)<=1<<20 and raw.endswith(b'\n'),'one bounded parent release line')
    release=json.loads(raw)
    if release=={'action':'CANCEL'}:
        print(json.dumps(dict(phase=phase,cancelled_before_source_load=True,science_started=False)),flush=True);return 0
    need(type(release) is dict and set(release)=={'action','previous'} and release['action']=='RELEASE','sole release')
    active_wall=time.monotonic();signal.alarm({'prepare':60,'solve':25,'actual':25,'synthetic':20}[phase])
    pfile='SYNTHETIC_PROTOCOL_FROZEN.json' if phase=='synthetic' else 'REAL_PROTOCOL_FROZEN.json'
    praw=bootstrap(ROOT/pfile);need(pin(praw)['sha256']==digest,'original protocol hash')
    protocol=json.loads(praw);sources=protocol['source_files'];need(set(sources)==SOURCE_NAMES,'fixed source closure')
    buffers={name:bootstrap(ROOT/name,sources[name]) for name in sorted(sources)}
    c=module('event_common',buffers['event_common.py']);protocol=c.unique(praw)
    need(protocol['status']=='FROZEN_REVIEWED_ONCE' and protocol['execution_authorized'] is True
        and protocol['root']==REMOTE and protocol['resources']==c.resources(),'reviewed resource contract')
    event=c.SYNTHETIC_KEY if phase=='synthetic' else c.REAL_KEY
    need(protocol['event_key']==event,'fixed phase identity')
    soft,hard,wall,outcap,readcap,opcap=c.PHASE_LIMITS[phase]
    def budget():
        need(time.process_time()<soft-1 and time.monotonic()-active_wall<wall-2,'active phase budget with terminal reserve')
    def terminal_budget():
        need(time.process_time()<=soft and time.monotonic()-active_wall<=wall,'whole phase acceptance')
    index=None
    if phase=='prepare':
        ref=protocol['input_index'];need(ref['path']==str(ROOT/'INPUT_INDEX_FROZEN.json'),'fixed input index path')
        index=c.unique(bootstrap(ref['path'],ref))
    loaded={name:module(name,buffers[name+'.py']) for name in COMMON}
    io=loaded['bounded_io'];np=None;runtime_hash_charged=runtime_hash_verified=0;profiles=[]
    runtime_paths=set();runtime_dlopen=[];expected_profile=None;profile_module=None
    warnings_seen=[]
    import warnings
    def warning_sink(message,category,filename,lineno,file=None,line=None):
        need(len(warnings_seen)<32,'fixed bounded warning sink')
        warnings_seen.append(dict(category=category.__name__,message=str(message)[:1024],filename=str(filename)[:512],line=lineno))
    warnings.showwarning=warning_sink
    if phase!='prepare':
        need(all(os.environ.get(k)=='1' for k in c.THREADS),'all six numerical threads fixed1')
        import numpy as np
        import numpy.linalg._linalg
        import numpy.linalg._umath_linalg
        if sys.version_info[:2]>=(3,14):import _ast_unparse
        need(not any(k=='scipy' or k.startswith('scipy.') for k in sys.modules),'no SciPy in numerical phase')
        profile_module=module('numeric_profile',buffers['numeric_profile.py'])
        pref=protocol['original_numeric_profile']
        need(pref['path']==str(ROOT/'metadata/ORIGINAL_NUMERIC_PROFILE.json'),'original profile path')
        expected_profile=c.unique(bootstrap(pref['path'],pref))
        runtime_paths=set(expected_profile['loaded_libraries'])|{'/proc/self/maps',
            str(Path(sys.executable).resolve()),str(Path(np._core._multiarray_umath.__file__).resolve())}
        runtime_paths.update(str(Path(p).resolve()) for p in expected_profile['loaded_libraries'])
        runtime_dlopen=list(expected_profile['loaded_libraries'])

    def numeric_profile_once():
        nonlocal runtime_hash_charged,runtime_hash_verified
        budget()
        paths=sorted({line.split()[-1] for line in profile_module.maps_text().splitlines()
            if '/' in line and any(t in line for t in ('libblas','liblapack','openblas','libm.so','libgomp','libgfortran','libquadmath'))})
        need(paths==sorted(expected_profile['loaded_libraries']),'complete exact pre-hash library path set')
        files={**expected_profile['loaded_libraries'],str(Path(sys.executable).resolve()):expected_profile['executable'],
            str(Path(np._core._multiarray_umath.__file__).resolve()):expected_profile['numpy_core']}
        need(all(Path(path).stat().st_size==ref['bytes'] for path,ref in files.items()),'pre-hash actual runtime extents')
        amount=sum(ref['bytes'] for ref in files.values())
        need(runtime_hash_charged+amount<=256<<20,'separate complete runtime-binary hash cap')
        runtime_hash_charged+=amount;got=profile_module.profile(np)
        need(got==expected_profile,'original complete numerical producer identity')
        runtime_hash_verified+=amount;profiles.append(got);return got

    if np is not None:numeric_profile_once()
    out=ROOT/('synthetic_once' if phase=='synthetic' else 'real_once/'+phase)
    out.mkdir(mode=0o700)
    scope=io.ClosedScope(runtime_paths,dlopen=runtime_dlopen);sys.addaudithook(scope.audit)
    writer=io.Writer(out,scope,budget,total_cap=outcap,reserve=512<<10,file_cap=8<<20)
    reader=io.Reader(scope,budget,file_cap=8<<20,bytes_cap=readcap,reads_cap=1024)
    reader.bytes_read=BOOT['charged'];reader.log=list(BOOT['rows'])
    budget()
    work=loaded['exact_budget'].ExactBudget(operations=opcap,cpu_seconds=soft-1-time.process_time(),
        wall_seconds=wall-2-(time.monotonic()-active_wall),value_bits=16384,intermediate_bits=32770)
    ledger=dict(phase=phase,target_started=False,target_returned=False,solver_calls_started=0,
        original_phase_sources_loaded=False,new_BFS=0,new_DP=0,new_PMF=0)
    try:
        writer.json('ONCE.lock',dict(event_key=event,phase=phase,protocol_sha256=digest,pid=os.getpid()))
        writer.sync_directory()
        for name in MODULES[phase]:loaded[name]=module(name,buffers[name+'.py'])
        ledger['original_phase_sources_loaded']=True
        writer.json('START.json',dict(phase=phase,event_key=event,protocol_sha256=digest,source_files=sources,
            startup=BOOT,resources=protocol['resources'],no_actual_payload_before_release=True,
            numerical_profile_before=None if np is None else profiles[0]))
        previous={}
        expected_previous={'prepare':set(),'solve':{'prepare'},'actual':{'prepare','solve'},'synthetic':set()}[phase]
        need(set(release['previous'])==expected_previous,'exact preceding phase release axis')
        for name,ref in release['previous'].items():
            need(ref['path']==str(ROOT/'real_once'/name/'PHASE_SEAL.json'),'fixed preceding seal path')
            scope.reads.add(ref['path']);seal=io.unique(reader.read(ref))
            need(seal['phase']==name and seal['protocol_sha256']==digest and seal['event_key']==event
                and seal['complete'] is True,'same complete preceding phase identity')
            rref=seal['result'];need(rref['path']==str(ROOT/'real_once'/name/'RESULT.json'),'fixed preceding result path')
            scope.reads.add(rref['path']);pr=io.unique(reader.read(rref))
            need(pr['complete'] is True and pr['phase']==name and pr['protocol_sha256']==digest,
                'preceding complete analysis result')
            previous[name]=pr['analysis']
        ledger['target_started']=True
        if phase=='synthetic':
            need(not previous and index is None,'no actual input in synthetic event')
            analysis=loaded['qualification'].run(np,work,budget,source_bytes=buffers['joint_deploy.original.py'])
            ledger['target_returned']=True
            need(analysis.get('passed') is True and analysis['schema']=='hepta.b49.shared49.synthetic-qualification.v1'
                and analysis['actual_payload_reads']==analysis['model_calls']==analysis['synthetic_head_calls']==0,
                'complete fixed synthetic qualification')
        else:
            ctx=dict(protocol=protocol,index=index,reader=reader,writer=writer,budget=budget,work=work,
                source_bytes=buffers,previous=previous,ledger=ledger,np=np)
            analysis=getattr(loaded['phase_tasks'],phase)(ctx)
            ledger['target_returned']=True
            need(analysis['complete'] is True and analysis['phase']==phase,'whole prescribed phase analysis')
        if np is not None:numeric_profile_once()
        result=dict(complete=True,phase=phase,event_key=event,protocol_sha256=digest,analysis=analysis)
    except BaseException as exc:
        result=dict(complete=False,phase=phase,event_key=event,protocol_sha256=digest,
            error_type=type(exc).__name__,error=str(exc)[:2048],failure_boundary=ledger.copy(),
            partial_qualification=getattr(exc,'partial_report',None),no_retry=True,
            failed_event_is_not_a_feasibility_or_infeasibility_conclusion=True)
    writer.budget=terminal_budget
    result.update(ledger=ledger,guarded_arithmetic=dict(method_calls=work.operations,cap=work.cap,
        max_value_bits=work.max_value_bits,max_preoperation_bits=work.max_pre_bits,
        every_comparison_counted=False),warnings=warnings_seen,
        numerical_profiles_complete=len(profiles),runtime_binary_hash_bytes_charged=runtime_hash_charged,
        runtime_binary_hash_bytes_verified=runtime_hash_verified,
        runtime_IO_guards=None if profile_module is None else dict(
            binary_bytes_precharged_including_EOF_probes=profile_module.HASH_BYTES_CHARGED,
            binary_bytes_actually_read=profile_module.HASH_BYTES_COMPLETED,
            proc_maps_bytes_actually_read=profile_module.MAP_BYTES_COMPLETED,
            binary_precharge_cap=256<<20,maps_cap_per_read=1<<20),
        runtime_import_IO_not_in_binary_hash_byte_counter=True)
    io_ref=writer.json('IO_LEDGER.private.json',dict(boot=BOOT,reads=reader.log,opens=scope.opens,
        charged_research_bytes=reader.bytes_read,verified_research_bytes=sum(x['bytes'] for x in reader.log),
        produced_expanded_bytes=reader.expanded_bytes),terminal=True)
    if profiles:writer.json('NUMERIC_PROFILES.json',profiles,terminal=True)
    result_ref=writer.json('RESULT.json',result,terminal=True)
    manifest_ref=writer.json('OUTPUT_MANIFEST.json',writer.files.copy(),terminal=True)
    writer.sync_directory();terminal_budget()
    resources_now=dict(cpu_process_total=time.process_time(),wall_active=time.monotonic()-active_wall,
        wall_since_process_entry=time.monotonic()-WALL0,max_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        research_bytes_charged=reader.bytes_read,research_bytes_verified=sum(x['bytes'] for x in reader.log),
        expanded_bytes=reader.expanded_bytes,artifact_bytes_before_seal=writer.used,logs_bytes_before_seal=LOG['bytes'])
    seal=dict(schema='hepta.b49-shared-head-phase-seal.v1',phase=phase,event_key=event,protocol_sha256=digest,
        complete=result['complete'],result=result_ref,manifest=manifest_ref,io_ledger=io_ref,
        files=writer.files.copy(),resources_after_result_fsync=resources_now,
        snapshot_before_seal_and_final_stdout=True,requires_parent_observed_exit_zero_and_full_logs=True)
    seal_ref=writer.json('PHASE_SEAL.json',seal,terminal=True);writer.sync_directory();terminal_budget()
    print(c.encode(dict(phase=phase,complete=result['complete'],seal=seal_ref,result=result_ref,
        after_all_artifact_fsync=dict(cpu=time.process_time(),wall=time.monotonic()-active_wall,
            artifact_bytes=writer.used),no_retry=True)).decode(),end='',flush=True)
    terminal_budget();need(writer.used<=outcap and LOG['bytes']<=64<<10,'final output and log caps')
    return 0 if result['complete'] else 1


if __name__=='__main__':
    try:code=main()
    except BaseException as exc:
        try:print(json.dumps(dict(complete=False,error_type=type(exc).__name__,error=str(exc)[:2048],
            bootstrap=BOOT,no_complete_phase_seal_established=True,no_retry=True)),flush=True)
        except BaseException:pass
        code=1
    raise SystemExit(code)
