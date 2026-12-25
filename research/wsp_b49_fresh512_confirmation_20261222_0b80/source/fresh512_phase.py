"""One explicitly released phase; no model or input is opened while waiting."""
import time
CPU0,WALL0=time.process_time(),time.monotonic()
from pathlib import Path
import ast,copy,ctypes,encodings.cp437,functools,gzip,hashlib,importlib.metadata,io,json,math,os,pickle,re,resource,signal,stat,struct,sys,types,zipfile,zlib
ROOT=Path(__file__).absolute().parent
BOOT_BYTES=0


def need(ok,message):
    if not ok:raise ValueError(message)


def boot(path,expected=None,limit=1<<20):
    global BOOT_BYTES
    path=Path(path)
    for p in (path,*path.parents):need(not p.is_symlink(),'bootstrap no symlink')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        a=os.fstat(fd);n=a.st_size
        need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and n<=limit and BOOT_BYTES+n<=4<<20,'bounded bootstrap')
        BOOT_BYTES+=n;parts=[];left=n
        while left:
            b=os.read(fd,min(left,65536));need(bool(b),'bootstrap complete');parts.append(b);left-=len(b)
        b=os.fstat(fd);need(all(getattr(a,k)==getattr(b,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')),'bootstrap stable fd')
    finally:os.close(fd)
    raw=b''.join(parts)
    if expected:need(expected==dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()),'bootstrap whole SHA')
    return raw


def load(name,raw):
    need(name not in sys.modules,'one exact phase module')
    mod=types.ModuleType(name);mod.__file__=str(ROOT/(name+'.py'));mod.__package__='';sys.modules[name]=mod
    exec(compile(raw,mod.__file__,'exec'),mod.__dict__);return mod


def main():
    need(len(sys.argv)==3 and sys.argv[1] in ('generation','actor','evaluation','statistics')
        and re.fullmatch('[0-9a-f]{64}',sys.argv[2]),'fixed phase and protocol SHA')
    phase,digest=sys.argv[1:];os.umask(0o077);sys.set_int_max_str_digits(10000)
    line=sys.stdin.buffer.readline(65537);need(len(line)<=65536 and line.endswith(b'\n'),'bounded parent release')
    message=json.loads(line)
    if message.get('action')=='CANCEL':
        print(json.dumps(dict(phase=phase,cancelled_before_source_load=True,science_started=False)),flush=True);return 0
    need(message.get('action')=='RELEASE' and type(message.get('remaining_wall')) in (int,float)
        and 5<message['remaining_wall']<=1180,'explicit bounded release')
    start=time.monotonic()
    limits=dict(generation=(180,181,260),actor=(500,501,680),evaluation=(180,181,240),statistics=(25,26,40))[phase]
    resource.setrlimit(resource.RLIMIT_CPU,limits[:2]);resource.setrlimit(resource.RLIMIT_AS,(1<<30,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(8<<20,)*2);resource.setrlimit(resource.RLIMIT_NOFILE,(64,64));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    affinity=os.sched_getaffinity(0);os.sched_setaffinity(0,{min(affinity)});need(os.nice(0)>=15,'inherited nice15')
    def expired(signum,_frame):raise TimeoutError('phase signal '+str(signum))
    for name in ('SIGALRM','SIGXCPU','SIGTERM','SIGINT'):signal.signal(getattr(signal,name),expired)
    wall_cap=min(limits[2],int(message['remaining_wall'])-1);need(wall_cap>4,'phase finalization reserve')
    signal.alarm(wall_cap);signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGXCPU})
    raw=boot(ROOT/'PROTOCOL_FROZEN.json');need(hashlib.sha256(raw).hexdigest()==digest,'fixed protocol SHA')
    p=json.loads(raw);buffers={n:boot(ROOT/n,v) for n,v in p['source_files'].items()}
    f=load('fresh512_io',buffers['fresh512_io.py']);c=load('fresh512_event',buffers['fresh512_event.py'])
    p=f.parse(raw);need(set(buffers)==c.SOURCES and p['resources']==c.resources() and str(ROOT)==c.ROOT
        and p['status']=='FROZEN_REVIEWED_ONCE' and p['execution_authorized'] is True and p['event_key']==c.KEY,
        'same reviewed source/resources/event')
    need(all(os.environ.get(k)=='1' for k in c.THREADS),'six numerical thread values')
    index_ref=p['input_index'];need(index_ref['path']==str(ROOT/'INPUT_INDEX_FROZEN.json'),'fixed input index name')
    index=f.parse(boot(index_ref['path'],{k:index_ref[k] for k in ('bytes','sha256')}))
    stage=p['resources']['phases'][phase]
    def check():need(time.process_time()<stage['cpu']-2 and time.monotonic()-start<wall_cap-3,'phase scientific reserve')
    def final_check():need(time.process_time()<stage['cpu'] and time.monotonic()-start<wall_cap,'phase terminal budget')
    np=None;numeric=None
    if phase in ('generation','actor'):
        import numpy as np
        import numpy.linalg
        if phase=='generation':import numpy.random
        if sys.version_info>=(3,14):import _ast_unparse
    load('exact_budget',buffers['exact_budget.py']);load('export_inputs',buffers['export_inputs.py'])
    if np is not None:numeric=load('numeric_profile',buffers['numeric_profile.py'])
    scope=f.Scope(ROOT/'confirmation_once'/phase,stage['read'])
    reader=f.Reader(scope,stage['read'],stage['expand'],check)
    reader.charged=reader.completed=BOOT_BYTES
    out=f.Writer(ROOT/'confirmation_once'/phase,scope,stage['output'],4<<20,check)
    load('fresh512_actor',buffers['fresh512_actor.py']);load('fresh512_core',buffers['fresh512_core.py'])
    if phase=='generation':
        for name in ('fresh512_sampler','fresh_interfaces_4304','fresh512_generation'):load(name,buffers[name+'.py'])
    elif phase in ('evaluation','statistics'):
        if phase=='statistics':
            load('directed_mixture_512',buffers['directed_mixture_512.py']);load('fresh512_statistics',buffers['fresh512_statistics.py'])
        load('fresh512_evaluation',buffers['fresh512_evaluation.py'])
    work=sys.modules['exact_budget'].ExactBudget(operations=stage['operations'],cpu_seconds=max(.01,stage['cpu']-2-time.process_time()),
        wall_seconds=max(.01,wall_cap-3-(time.monotonic()-start)))
    ctx=c.Context(reader,p,digest);ctx.work=work
    profiles=[];expected=None;counts={};failure=None;analysis=None
    if numeric:
        ref=index['numeric_profile'];scope.admit(ref['path'],ref);expected=reader.json(ref['path'],ref)
        scope.runtime={str(Path(sys.executable).resolve()),str(Path(np._core._multiarray_umath.__file__).resolve()),'/proc/self/maps'}
        scope.runtime.update(str(Path(x).resolve()) for x in expected['loaded_libraries'])
    sys.addaudithook(scope.audit)
    try:
        out.json('ONCE.lock',dict(event_key=c.KEY,phase=phase,protocol_sha256=digest,pid=os.getpid()))
        out.json('START.json',dict(phase=phase,source_files=p['source_files'],input_index=index_ref,
            previous=message['previous'],resources=stage,started_cpu=time.process_time(),bootstrap_bytes=BOOT_BYTES))
        if numeric:
            before=numeric.profile(np);profiles.append(before);need(before==expected,'original numerical profile before phase')
        if phase=='generation':target=sys.modules['fresh512_generation'].run
        elif phase=='actor':target=sys.modules['fresh512_actor'].run
        elif phase=='evaluation':target=sys.modules['fresh512_evaluation'].run
        else:target=sys.modules['fresh512_evaluation'].statistics
        counts['target_started']=True
        analysis=target(np,ctx,reader,out,p,index,message['previous'],counts,check)
        counts['target_returned']=True
        need(analysis['complete'] is True and analysis['phase']==phase,'phase complete target return')
        if numeric:
            after=numeric.profile(np);profiles.append(after);need(after==expected,'original numerical profile after phase')
        check()
    except BaseException as exc:failure=f.error_record(exc)
    out.check=final_check;reader.check=final_check
    if profiles:out.json('NUMERIC_PROFILES.json',profiles,terminal=True)
    ledger=f.encode(dict(reader=reader.rows,read_charged=reader.charged,read_verified=reader.completed,
        expanded_bytes=reader.expanded,opened=scope.opened.copy(),opened_input_extent_charged=scope.extent_charged,
        open_charge_is_declared_extent_not_physical_OS_byte_count=True))
    need(len(ledger)<=32<<20,'bounded IO ledger raw serialization')
    io_ref=out.raw('IO_LEDGER.private.json.gz',gzip.compress(ledger,mtime=0),terminal=True)
    result=dict(schema='hepta.b49-fresh512-phase-result.v1',complete=failure is None,phase=phase,event_key=c.KEY,
        protocol_sha256=digest,analysis=analysis,counts=counts,failure=failure,io=io_ref,
        exact_work=dict(arithmetic_method_calls=work.operations,max_value_bits=work.max_value_bits,
            max_preoperation_bits=work.max_pre_bits,all_Fraction_comparisons_counted=False),
        numeric_profiles=len(profiles),runtime_file_hash_charged=numeric.HASH_BYTES_CHARGED if numeric else 0,
        runtime_file_hash_completed=numeric.HASH_BYTES_COMPLETED if numeric else 0,
        cpu_before_final_writes=time.process_time(),wall_before_final_writes=time.monotonic()-start)
    rr=out.json('RESULT.json',result,terminal=True,limit=128<<10)
    out.json('OUTPUT_MANIFEST.json',out.files.copy(),terminal=True,limit=4<<20)
    sr=out.json('PHASE_SEAL.json',dict(complete=failure is None,phase=phase,event_key=c.KEY,
        protocol_sha256=digest,result=rr,files=out.files.copy()),terminal=True,limit=4<<20)
    out.sync();final_check()
    response=dict(complete=failure is None,phase=phase,result=rr,seal=sr,after_artifact_fsync=dict(
        cpu=time.process_time(),wall=time.monotonic()-start,artifact_bytes=out.used,
        max_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,affinity=sorted(os.sched_getaffinity(0))))
    print(json.dumps(response,separators=(',',':')),flush=True)
    final_check()
    signal.alarm(0)
    return 0 if failure is None else 1


if __name__=='__main__':raise SystemExit(main())
