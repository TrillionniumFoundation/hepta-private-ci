"""Create-only three-phase controller, with no matrix or model operation."""
import time
CPU0,WALL0=time.process_time(),time.monotonic()
from pathlib import Path
import ctypes,hashlib,json,os,re,resource,selectors,signal,stat,subprocess,sys,types
ROOT=Path(__file__).absolute().parent
REMOTE='/home/qian-qi/wsp0b80-b49-shared-head-feasibility-v1'
KEY='wsp0b80-b49-shared-head-real-once-v1'
PHASES=('prepare','solve','actual')
NAMES={'bounded_io.py','exact_budget.py','predecessor_checks.py','terminal_action_interval.py',
    'body_geometry.py','export_inputs.py','rational_logit_bounds.py','modular_zero_rank.py',
    'logit_system.py','saved_inputs.py','phase_tasks.py','dual_projection.py','convex_proposal.py',
    'cached_program.py','actual_producer.py','qualification.py','event_common.py','numeric_profile.py',
    'joint_deploy.original.py','phase_entry.py','run_real_once.py','run_real_once.sh',
    'run_synthetic_once.sh','verify_qualification.py'}
BOOT_BYTES=0


def need(ok,message):
    if not ok:raise ValueError(message)


def bootstrap(path,expected=None):
    global BOOT_BYTES
    path=Path(path)
    for part in (path,*path.parents):need(not part.is_symlink(),'no source symlink')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        before=os.fstat(fd);n=before.st_size
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and n<=1<<20 and BOOT_BYTES+n<=2<<20,'bounded source extent')
        BOOT_BYTES+=n;parts=[];left=n
        while left:
            raw=os.read(fd,min(left,65536));need(bool(raw),'complete source bytes');parts.append(raw);left-=len(raw)
        after=os.fstat(fd);need(all(getattr(before,k)==getattr(after,k) for k in
            ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')),'stable source descriptor')
    finally:os.close(fd)
    raw=b''.join(parts)
    if expected is not None:need(expected==dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()),'complete source SHA')
    return raw


def main():
    need(len(sys.argv)==2 and re.fullmatch('[0-9a-f]{64}',sys.argv[1]),'one frozen protocol SHA')
    digest=sys.argv[1];need(str(ROOT)==REMOTE and sys.flags.isolated and sys.flags.dont_write_bytecode,'pinned isolated root')
    os.umask(0o077);sys.set_int_max_str_digits(10000)
    resource.setrlimit(resource.RLIMIT_CPU,(5,41))
    signal.signal(signal.SIGXCPU,signal.SIG_DFL)
    resource.setrlimit(resource.RLIMIT_AS,(768<<20,)*2);resource.setrlimit(resource.RLIMIT_FSIZE,(8<<20,)*2)
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    allowed=os.sched_getaffinity(0);os.sched_setaffinity(0,{min(allowed)})
    need(os.getpriority(os.PRIO_PROCESS,0)>=15,'one CPU and inherited nice15')
    def expired(signum,_frame):raise TimeoutError('controller signal '+str(signum))
    for name in ('SIGALRM','SIGTERM','SIGINT'):signal.signal(getattr(signal,name),expired)
    signal.alarm(100)
    raw=bootstrap(ROOT/'REAL_PROTOCOL_FROZEN.json');need(hashlib.sha256(raw).hexdigest()==digest,'protocol SHA')
    protocol=json.loads(raw);need(set(protocol['source_files'])==NAMES,'complete24 source names')
    buffers={name:bootstrap(ROOT/name,protocol['source_files'][name]) for name in sorted(NAMES)}
    module=types.ModuleType('event_common');module.__file__=str(ROOT/'event_common.py');sys.modules['event_common']=module
    exec(compile(buffers['event_common.py'],module.__file__,'exec'),module.__dict__);c=module
    protocol=c.unique(raw)
    need(protocol['status']=='FROZEN_REVIEWED_ONCE' and protocol['execution_authorized'] is True
        and protocol['event_key']==KEY and protocol['root']==REMOTE and protocol['resources']==c.resources(),
        'exact reviewed source/data/resources event')
    need(all(os.environ.get(k)=='1' for k in c.THREADS),'six fixed numerical environment values')
    def budget():need(time.process_time()<4 and time.monotonic()-WALL0<98,'controller active reserve')
    reads=c.Bytes(64<<20,budget);reads.charged=reads.completed=BOOT_BYTES
    for name in ('bounded_io','predecessor_checks','verify_qualification'):c.load(name,buffers[name+'.py'],ROOT)
    qualified=sys.modules['verify_qualification'].verify(protocol,reads.read)
    out=ROOT/'real_once';out.mkdir(mode=0o700)
    parent_files=[];parent_used=0
    def save(name,value):
        nonlocal parent_used
        data=c.encode(value);need(parent_used+len(data)<=6<<20,'bounded parent control output')
        parent_used+=len(data);ref=c.write(out/name,data);parent_files.append(ref);return ref
    save('ONCE.lock',dict(event_key=KEY,protocol_sha256=digest,pid=os.getpid()))
    c.sync(out);c.sync(ROOT)
    save('START.json',dict(event_key=KEY,protocol_sha256=digest,source_files=protocol['source_files'],
        synthetic_qualification=qualified,resources=protocol['resources'],parent_pid=os.getpid()))
    children={};phase_results={};seals={};log_used=0;failure=None
    libc=ctypes.CDLL(None);parent_pid=os.getpid()
    def owned_child():
        if libc.prctl(1,signal.SIGKILL,0,0,0)!=0 or os.getppid()!=parent_pid:os._exit(125)
    def stop_child(row):
        p=row.get('process')
        if p is not None and p.poll() is None:
            try:os.killpg(p.pid,signal.SIGKILL)
            except ProcessLookupError:pass
            p.wait(timeout=3)

    def finish_child(name,message):
        nonlocal log_used
        row=children[name];p=row['process']
        selector=selectors.DefaultSelector();channels={'stdout':p.stdout,'stderr':p.stderr}
        data={k:bytearray() for k in channels};fds={}
        try:
            for channel,stream in channels.items():
                fds[channel]=os.open(out/(name+'_'+channel+'.log'),os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
                selector.register(stream,selectors.EVENT_READ,channel)
            row['log_setup_complete']=True
            row['release']=message
            p.stdin.write(c.encode(message));p.stdin.flush();p.stdin.close()
            while selector.get_map():
                budget();need(time.monotonic()-WALL0<98,'whole controller deadline')
                for key,_mask in selector.select(.1):
                    piece=os.read(key.fileobj.fileno(),4096);channel=key.data
                    if not piece:selector.unregister(key.fileobj);continue
                    remaining=(64<<10)-sum(len(x) for x in data.values())
                    kept=piece[:remaining];data[channel].extend(kept);log_used+=len(kept)
                    view=memoryview(kept)
                    while view:
                        n=os.write(fds[channel],view);need(n>0,'whole child log write');view=view[n:]
                    if len(kept)!=len(piece):
                        row['log_truncated']=True;stop_child(row);raise ValueError('child log cap; prefix retained')
            remaining=98-(time.monotonic()-WALL0);need(remaining>0,'remaining reap wall')
            p.wait(timeout=remaining)
            row['returncode']=p.returncode;row['log_truncated']=False;row['logs_complete']=True
        finally:
            selector.close()
            for fd in fds.values():os.fsync(fd);os.close(fd)
            for stream in channels.values():stream.close()
            row['logs']={k:dict(path=str(out/(name+'_'+k+'.log')),**c.pin(bytes(v))) for k,v in data.items()}
        save(name+'_CHILD_END.json',{k:v for k,v in row.items() if k!='process'})
        need(p.returncode==0 and row['logs_complete'] and not row['log_truncated'],'complete child exit0')
        stdout=bytes(data['stdout']);need(not data['stderr'],'child stderr empty')
        response=c.unique(stdout)
        if message['action']=='CANCEL':
            need(response==dict(phase=name,cancelled_before_source_load=True,science_started=False),'explicit unused phase cancellation')
            return None
        need(response['phase']==name and response['complete'] is True,'complete phase stdout')
        return response

    def verify_phase(name,response):
        ref=response['seal'];need(ref['path']==str(out/name/'PHASE_SEAL.json'),'original phase seal path')
        seal=c.unique(reads.read(ref['path'],ref))
        need(seal['phase']==name and seal['event_key']==KEY and seal['protocol_sha256']==digest
            and seal['complete'] is True and seal['result']==response['result'],'complete matching seal')
        members=seal['files'];need(type(members) is list and 1<=len(members)<=64,'bounded complete outputs')
        names=set();saved={};total=0;result_identity=None
        for member in members:
            need(member['name'] not in names and Path(member['name']).name==member['name']
                and member['path']==str(out/name/member['name']),'unique phase output basename')
            names.add(member['name']);raw=reads.read(member['path'],member);total+=len(raw)
            if member['name']=='RESULT.json':result_identity=c.pin(raw)
            if member['name'] in ('RESULT.json','OUTPUT_MANIFEST.json','NUMERIC_PROFILES.json'):
                saved[member['name']]=c.unique(raw)
        need({'RESULT.json','OUTPUT_MANIFEST.json','IO_LEDGER.private.json','ONCE.lock','START.json'}<=names,
            'mandatory phase artifacts')
        need(saved['OUTPUT_MANIFEST.json']==[r for r in members if r['name']!='OUTPUT_MANIFEST.json'],
            'original whole manifest members')
        result=saved['RESULT.json'];need(result['complete'] is True and result['phase']==name
            and result['event_key']==KEY and result['protocol_sha256']==digest
            and result_identity=={k:seal['result'][k] for k in ('bytes','sha256')},'whole result identity')
        limits=c.PHASE_LIMITS[name];stats=response['after_all_artifact_fsync']
        need(stats['artifact_bytes']==total+ref['bytes'] and stats['artifact_bytes']<=limits[3]
            and stats['cpu']<=limits[0] and stats['wall']<=limits[2],'complete phase resource gate')
        if name!='prepare':
            expected=c.unique(reads.read(protocol['original_numeric_profile']['path'],protocol['original_numeric_profile']))
            need(result['numerical_profiles_complete']==2 and saved['NUMERIC_PROFILES.json']==[expected,expected],
                'same complete original numerical profile before and after')
        analysis=result['analysis'];need(analysis['complete'] is True and analysis['phase']==name,'complete analysis')
        for artifact in analysis.get('files',{}).values():
            need(any(all(row[k]==artifact[k] for k in ('path','bytes','sha256')) for row in members),
                'every later artifact belongs to this complete sealed output')
        save(name+'_VERIFIED.json',dict(phase=name,seal=ref,result=seal['result'],full_byte_files=len(members),
            full_byte_total=total+ref['bytes'],parent_observed_returncode=children[name]['returncode'],
            original_logs=children[name]['logs'],complete=True))
        phase_results[name]=analysis;seals[name]=ref
        return analysis
    try:
        for name in PHASES:
            budget();row=dict(phase=name,release=None,logs_complete=False,log_setup_complete=False)
            children[name]=row
            argv=['/usr/bin/python3','-I','-B',str(ROOT/'phase_entry.py'),name,digest]
            p=subprocess.Popen(argv,cwd=str(ROOT),env=dict(os.environ),stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True,preexec_fn=owned_child)
            row.update(process=p,pid=p.pid,argv=argv)
            save(name+'_CHILD_START.json',{k:v for k,v in row.items() if k!='process'})
        resource.setrlimit(resource.RLIMIT_CPU,(5,6));signal.signal(signal.SIGXCPU,expired)
        save('CHILDREN_WAITING.json',dict(phases=list(PHASES),all_created_before_parent_hard6=True,
            waiting_on_explicit_stdin_release=True,each_has_parent_death_SIGKILL=True))
        prepared=verify_phase('prepare',finish_child('prepare',dict(action='RELEASE',previous={})))
        if prepared['branch']=='IDEAL_LOGIT_FAMILY_EXCLUDED_BY_ZERO_RANK':
            finish_child('solve',dict(action='CANCEL'));finish_child('actual',dict(action='CANCEL'))
        else:
            solved=verify_phase('solve',finish_child('solve',dict(action='RELEASE',previous={'prepare':seals['prepare']})))
            if solved['producer_eligible']:
                verify_phase('actual',finish_child('actual',dict(action='RELEASE',previous=dict(seals))))
            else:finish_child('actual',dict(action='CANCEL'))
    except BaseException as exc:
        failure=dict(error_type=type(exc).__name__,error=str(exc)[:2048],no_retry=True)
    finally:
        for name,row in children.items():
            try:stop_child(row)
            except BaseException as exc:row['cleanup_error']=type(exc).__name__+': '+str(exc)[:256]
            p=row.get('process')
            if p is not None:
                row['observed_final_returncode']=p.poll()
                for stream in (p.stdin,p.stdout,p.stderr):
                    if stream is not None and not stream.closed:stream.close()
        c.sync(out)
    child_rows={k:{x:y for x,y in v.items() if x!='process'} for k,v in children.items()}
    all_terminal=len(children)==3 and all(r.get('observed_final_returncode') is not None for r in children.values())
    whole_cpu=time.process_time()+resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime+resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime
    complete=failure is None and all_terminal
    source_result=dict(schema='hepta.b49-shared-head-real-result.v1',complete=complete,event_key=KEY,
        protocol_sha256=digest,synthetic_qualification=qualified,phase_seals=seals,phases=phase_results,
        children=child_rows,failure=failure,teacher='filtered_direct_belief49',worlds=177,support_states=1236,
        actual_teacher_realized=phase_results.get('actual',{}).get('accepted',False),
        ideal_family_excluded=phase_results.get('prepare',{}).get('ideal_family_excluded',False),
        actual_F64_family_excluded=False,no_new_encoder_BFS_DP_or_PMF=True,
        post_hoc_exposed_development_only=True,production_NDU=False,
        resources_before_final_write=dict(controller_cpu=time.process_time(),combined_reaped_cpu=whole_cpu,
            wall=time.monotonic()-WALL0,controller_read_bytes=reads.charged,log_bytes=log_used),
        original_H_durable_exit_zero_and_complete_logs_still_required=True)
    # No more science releases after this point, even if finalization fails.
    need(time.process_time()<=5 and whole_cpu<=75 and time.monotonic()-WALL0<=100,'complete combined time acceptance')
    result_ref=save('RESULT.json',source_result)
    save('CONTROL_IO.json',dict(reads=reads.rows,charged=reads.charged,completed=reads.completed))
    save('PARENT_OUTPUT_MANIFEST.json',parent_files.copy());c.sync(out);c.sync(ROOT)
    actual_output=0;output_paths=0
    for path in out.rglob('*'):
        output_paths+=1;need(output_paths<=256,'complete bounded own-output scan')
        need(not path.is_symlink(),'own output contains no symlink')
        if path.is_file():actual_output+=path.stat().st_size
    need(actual_output<=32<<20 and parent_used+log_used<=8<<20,'whole32MiB output and8MiB control/log caps')
    receipt=dict(complete=complete,event_key=KEY,result=result_ref,after_artifact_fsync=dict(
        controller_cpu=time.process_time(),combined_reaped_cpu=time.process_time()+
        resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime+resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime,
        wall=time.monotonic()-WALL0,all_output_bytes=actual_output),no_retry=True)
    final=c.encode(receipt);need(len(final)<=64<<10,'bounded final parent stdout');sys.stdout.buffer.write(final);sys.stdout.flush()
    need(time.process_time()<=5 and time.monotonic()-WALL0<=100 and time.process_time()+
        resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime+resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime<=75,
        'post-final-flush combined controller time')
    return 0 if complete else 1


if __name__=='__main__':
    try:code=main()
    except BaseException as exc:
        try:print(json.dumps(dict(complete=False,event_key=KEY,error_type=type(exc).__name__,
            error=str(exc)[:2048],no_retry=True,no_complete_controller_receipt_established=True)),flush=True)
        except BaseException:pass
        code=1
    raise SystemExit(code)
