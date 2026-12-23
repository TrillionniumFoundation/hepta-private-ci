"""One fixed four-phase confirmation; parent only verifies sources and evidence bytes."""
import time
CPU0,WALL0=time.process_time(),time.monotonic()
from pathlib import Path
import ctypes,hashlib,json,os,re,resource,selectors,signal,stat,subprocess,sys,types
ROOT=Path(__file__).absolute().parent
REMOTE='/home/qian-qi/wsp0b80-b49-fresh512-confirmation-v1'
KEY='wsp0b80-b49-fresh512-five-arm-confirmation-once-v1'
BOOT_BYTES=0

def need(ok,message):
    if not ok:raise ValueError(message)

def stable(s):return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

def bootstrap(path,expected=None):
    global BOOT_BYTES
    path=Path(path)
    need(path.is_absolute() and '..' not in path.parts,'absolute source path')
    for part in (path,*path.parents):need(not part.is_symlink(),'no source symlink')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        before=os.fstat(fd);n=before.st_size
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<=n<=1<<20
             and BOOT_BYTES+n<=4<<20,'bounded source extent')
        BOOT_BYTES+=n;parts=[];left=n
        while left:
            piece=os.read(fd,min(left,65536));need(bool(piece),'whole source read')
            parts.append(piece);left-=len(piece)
        need(stable(before)==stable(os.fstat(fd))==stable(path.lstat()),'stable source fd and path')
    finally:os.close(fd)
    raw=b''.join(parts)
    if expected is not None:
        need({k:expected[k] for k in ('bytes','sha256')}==dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()),'whole source identity')
    return raw

def install(name,raw):
    need(name not in sys.modules,'one metadata module initialization')
    module=types.ModuleType(name);module.__file__=str(ROOT/(name+'.py'));module.__package__=''
    sys.modules[name]=module;exec(compile(raw,module.__file__,'exec'),module.__dict__);return module

def main():
    need(len(sys.argv)==2 and re.fullmatch('[0-9a-f]{64}',sys.argv[1]),'one frozen protocol SHA')
    digest=sys.argv[1]
    need(str(ROOT)==REMOTE and sys.flags.isolated and sys.flags.dont_write_bytecode,'fixed isolated root')
    os.umask(0o077);sys.set_int_max_str_digits(10000)
    resource.setrlimit(resource.RLIMIT_CPU,(9,501))
    resource.setrlimit(resource.RLIMIT_AS,(1<<30,)*2);resource.setrlimit(resource.RLIMIT_FSIZE,(8<<20,)*2)
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    cpus=os.sched_getaffinity(0);need(bool(cpus),'inherited CPU set')
    os.sched_setaffinity(0,{min(cpus)});need(os.getpriority(os.PRIO_PROCESS,0)>=15,'inherited nice15')
    def expired(signum,_frame):raise TimeoutError('controller signal '+str(signum))
    for name in ('SIGALRM','SIGTERM','SIGINT','SIGXCPU'):signal.signal(getattr(signal,name),expired)
    signal.alarm(1180)
    raw=bootstrap(ROOT/'PROTOCOL_FROZEN.json')
    need(hashlib.sha256(raw).hexdigest()==digest,'frozen protocol identity')
    preliminary=json.loads(raw);sources=preliminary['source_files']
    need(type(sources) is dict and len(sources)==16 and all(Path(n).name==n and
         not Path(n).is_absolute() and len(n)<=128 for n in sources),'complete16 source entries')
    buffers={name:bootstrap(ROOT/name,identity) for name,identity in sorted(sources.items())}
    io=install('fresh512_io',buffers['fresh512_io.py'])
    event=install('fresh512_event',buffers['fresh512_event.py'])
    protocol=io.parse(raw);limits=event.resources();phases=event.PHASES
    need(set(sources)==event.SOURCES and event.ROOT==REMOTE and event.KEY==KEY,'fixed source closure')
    need(protocol['status']=='FROZEN_REVIEWED_ONCE' and protocol['execution_authorized'] is True
         and protocol['event_key']==KEY and protocol['root']==REMOTE and protocol['resources']==limits,
         'fixed reviewed scientific protocol')
    need(all(os.environ.get(k)=='1' for k in event.THREADS),'six fixed thread environment values')
    need(phases==('generation','actor','evaluation','statistics'),'fixed four-phase order')
    def budget():need(time.process_time()<8 and time.monotonic()-WALL0<1170,'parent active reserve')
    out=ROOT/'confirmation_once';out.mkdir(mode=0o700)
    parent_files=[];parent_used=log_used=0;read_used=BOOT_BYTES;boot_initial=BOOT_BYTES;reads=[];known_files=set()
    def sync(path):
        fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:os.fsync(fd)
        finally:os.close(fd)
    def save(name,value,cap=8<<20):
        nonlocal parent_used
        data=io.encode(value)
        need(Path(name).name==name and len(data)<=cap
             and parent_used+log_used+len(data)<=limits['controller_output_bytes'],'bounded create-only control output')
        parent_used+=len(data);target=out/name
        fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        try:
            view=memoryview(data)
            while view:
                n=os.write(fd,view[:65536]);need(n>0,'whole control write');view=view[n:]
            os.fsync(fd)
        finally:os.close(fd)
        ref=dict(name=name,path=str(target),**io.pin(data));parent_files.append(ref);known_files.add(str(target));return ref
    def read_output(reference,keep=False):
        nonlocal read_used
        budget();path=Path(reference['path']);need(path.is_relative_to(out),'owned phase output path')
        for part in (path,*path.parents):need(not part.is_symlink(),'no output symlink')
        expected={k:reference[k] for k in ('bytes','sha256')}
        need(type(expected['bytes']) is int and 0<=expected['bytes']<=8<<20
             and read_used+expected['bytes']<=limits['controller_read_cap'],'bounded whole-output read')
        read_used+=expected['bytes'];fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
        digestor=hashlib.sha256();parts=[]
        try:
            before=os.fstat(fd);need(stat.S_ISREG(before.st_mode) and before.st_nlink==1
                and before.st_size==expected['bytes'],'declared regular extent')
            remaining=expected['bytes']
            while remaining:
                budget();piece=os.read(fd,min(remaining,65536));need(bool(piece),'whole streamed output')
                digestor.update(piece);remaining-=len(piece)
                if keep:parts.append(piece)
            need(stable(before)==stable(os.fstat(fd))==stable(path.lstat()),'stable whole output')
        finally:os.close(fd)
        need(digestor.hexdigest()==expected['sha256'],'full streamed output SHA')
        reads.append(dict(path=str(path),**expected));known_files.add(str(path))
        return b''.join(parts) if keep else None
    save('ONCE.lock',dict(event_key=KEY,protocol_sha256=digest,parent_pid=os.getpid()));sync(out);sync(ROOT)
    save('START.json',dict(event_key=KEY,protocol_sha256=digest,source_files=sources,resources=limits))
    children={};seals={};verified={};failure=None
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
        row=children[name];p=row['process'];row['dispatch_attempted']=True
        selector=selectors.DefaultSelector();streams={'stdout':p.stdout,'stderr':p.stderr}
        data={k:bytearray() for k in streams};fds={}
        try:
            for channel,stream in streams.items():
                target=out/(name+'_'+channel+'.log')
                fds[channel]=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
                known_files.add(str(target));selector.register(stream,selectors.EVENT_READ,channel)
            row['release']=message;p.stdin.write(io.encode(message));p.stdin.flush();p.stdin.close()
            while selector.get_map():
                budget()
                for key,_mask in selector.select(.2):
                    piece=os.read(key.fileobj.fileno(),4096);channel=key.data
                    if not piece:selector.unregister(key.fileobj);continue
                    remaining=limits['child_log_bytes']-sum(len(v) for v in data.values())
                    kept=piece[:remaining]
                    need(parent_used+log_used+len(kept)<=limits['controller_output_bytes'],'control/log combined cap')
                    data[channel].extend(kept);log_used+=len(kept);view=memoryview(kept)
                    while view:
                        n=os.write(fds[channel],view);need(n>0,'whole child log write');view=view[n:]
                    if len(kept)!=len(piece):
                        row['log_truncated']=True;stop_child(row);raise ValueError('child log cap; prefix retained')
            remaining=1170-(time.monotonic()-WALL0);need(remaining>0,'remaining child reap wall')
            p.wait(timeout=remaining);row.update(returncode=p.returncode,logs_complete=True,log_truncated=False)
        finally:
            selector.close()
            for fd in fds.values():os.fsync(fd);os.close(fd)
            for stream in streams.values():stream.close()
            row['logs']={k:dict(path=str(out/(name+'_'+k+'.log')),**io.pin(bytes(v))) for k,v in data.items()}
            save(name+'_CHILD_END.json',{k:v for k,v in row.items() if k!='process'},128<<10)
        need(p.returncode==0 and row['logs_complete'] and not row['log_truncated'],'whole child exit0')
        need(not data['stderr'],'empty child stderr');response=io.parse(bytes(data['stdout']))
        if message['action']=='CANCEL':
            need(response==dict(phase=name,cancelled_before_source_load=True,science_started=False),'unused phase cancelled')
            return None
        need(response['complete'] is True and response['phase']==name,'complete phase stdout')
        return response
    def verify_phase(name,response):
        ref=response['seal'];need(ref['path']==str(out/name/'PHASE_SEAL.json'),'fixed phase seal path')
        seal=io.parse(read_output(ref,True))
        need(seal['complete'] is True and seal['phase']==name and seal['event_key']==KEY
             and seal['protocol_sha256']==digest and seal['result']==response['result'],'complete same-event seal')
        members=seal['files'];need(type(members) is list and 2<=len(members)<=16000,'bounded phase file list')
        names=set();metadata={};total=0
        for member in members:
            relative=Path(member['name'])
            need(member['name'] not in names and not relative.is_absolute() and '..' not in relative.parts
                 and str(relative)==member['name'] and member['path']==str(out/name/relative),'unique canonical owned member')
            names.add(member['name']);keep=member['name'] in ('RESULT.json','OUTPUT_MANIFEST.json')
            data=read_output(member,keep);total+=member['bytes']
            if keep:metadata[member['name']]=io.parse(data)
        need({'RESULT.json','OUTPUT_MANIFEST.json'}<=names,'phase result and manifest')
        need(metadata['OUTPUT_MANIFEST.json']==[r for r in members if r['name']!='OUTPUT_MANIFEST.json'],'whole manifest membership')
        result=metadata['RESULT.json']
        need(result['complete'] is True and result['phase']==name and result['event_key']==KEY
             and result['protocol_sha256']==digest,'same complete phase result')
        need(any(row==seal['result'] for row in members),'result is complete sealed member')
        stats=response['after_artifact_fsync'];bound=event.LIMITS[name]
        need(stats['artifact_bytes']==total+ref['bytes'] and stats['artifact_bytes']<=bound['output']
             and 0<=stats['cpu']<=bound['cpu'] and 0<=stats['wall']<=bound['wall'],'actual phase resource gate')
        entry=dict(phase=name,complete=True,seal=ref,result=seal['result'],full_byte_files=len(members)+1,
            full_byte_total=total+ref['bytes'],after_artifact_fsync=stats,
            parent_observed_returncode=children[name]['returncode'],original_logs=children[name]['logs'])
        save(name+'_VERIFIED.json',entry,128<<10);verified[name]=entry;seals[name]=ref
    try:
        for name in phases:
            budget();row=dict(phase=name,release=None,dispatch_attempted=False,logs_complete=False)
            children[name]=row;argv=['/usr/bin/python3','-I','-B',str(ROOT/'fresh512_phase.py'),name,digest]
            p=subprocess.Popen(argv,cwd=str(ROOT),env=dict(os.environ),stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,start_new_session=True,preexec_fn=owned_child)
            row.update(process=p,pid=p.pid,argv=argv)
            save(name+'_CHILD_START.json',{k:v for k,v in row.items() if k!='process'},128<<10)
        resource.setrlimit(resource.RLIMIT_CPU,(9,10))
        save('CHILDREN_WAITING.json',dict(phases=list(phases),all_created_before_parent_hard10=True,
            waiting_on_explicit_stdin_release=True,each_has_parent_death_SIGKILL=True))
        for name in phases:
            budget();remaining=1170-(time.monotonic()-WALL0)
            verify_phase(name,finish_child(name,dict(action='RELEASE',previous=dict(seals),remaining_wall=remaining)))
        for name,identity in sorted(sources.items()):bootstrap(ROOT/name,identity)
        need(bootstrap(ROOT/'PROTOCOL_FROZEN.json')==raw,'protocol unchanged after all phases')
    except BaseException as exc:failure=io.error_record(exc)
    finally:
        for name,row in children.items():
            try:
                if not row['dispatch_attempted'] and row['process'].poll() is None:
                    finish_child(name,dict(action='CANCEL'))
            except BaseException as exc:row['cancel_error']=io.error_record(exc)
            try:stop_child(row)
            except BaseException as exc:row['cleanup_error']=io.error_record(exc)
            p=row.get('process')
            if p is not None:
                row['observed_final_returncode']=p.poll()
                for stream in (p.stdin,p.stdout,p.stderr):
                    if stream is not None and not stream.closed:stream.close()
        sync(out)
    all_terminal=len(children)==4 and all(r.get('observed_final_returncode') is not None for r in children.values())
    combined=lambda:time.process_time()+resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime+resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime
    complete=failure is None and all_terminal and tuple(seals)==phases
    total_reads=read_used+BOOT_BYTES-boot_initial
    result=dict(schema='hepta.b49-fresh512-controller-result.v1',complete=complete,event_key=KEY,
        protocol_sha256=digest,phase_seals=seals,phases=verified,failure=failure,no_retry=True,
        children={k:{a:b for a,b in v.items() if a!='process'} for k,v in children.items()},
        scientific_counts_retained_in_each_original_phase_result=True,new_model_or_sampling_in_parent=0,
        production_NDU=False,production_adoption=False,
        resources_before_final_write=dict(controller_cpu=time.process_time(),combined_reaped_CPU=combined(),
            wall=time.monotonic()-WALL0,controller_read_bytes=total_reads,bootstrap_read_bytes=BOOT_BYTES,child_log_bytes=log_used),
        original_H_durable_exit0_and_whole_logs_required=True)
    need(time.process_time()<=9 and combined()<=900 and time.monotonic()-WALL0<1180
         and total_reads<=limits['controller_read_cap'],'combined terminal resource gate')
    result_ref=save('RESULT.json',result,128<<10)
    save('CONTROL_IO.json',dict(reads=reads,charged_output_reads=read_used-boot_initial,
        charged_bootstrap_reads=BOOT_BYTES,total_charged=total_reads,streaming_no_scientific_array_parse=True))
    save('PARENT_OUTPUT_MANIFEST.json',parent_files.copy());sync(out);sync(ROOT)
    actual_output=paths=0;actual_files=set()
    for path in out.rglob('*'):
        paths+=1;need(paths<=limits['controller_final_scan_files'] and not path.is_symlink(),'bounded complete own-output scan')
        if path.is_file():
            st=path.stat();need(stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_size<=8<<20,'bounded own regular artifact')
            actual_output+=st.st_size;actual_files.add(str(path))
    need(actual_output<=limits['total_output_bytes'] and parent_used+log_used<=limits['controller_output_bytes'],'whole output caps')
    if complete:need(actual_files==known_files,'all successful output files sealed or explicitly controlled')
    receipt=dict(complete=complete,event_key=KEY,result=result_ref,no_retry=True,
        after_artifact_fsync=dict(controller_cpu=time.process_time(),combined_reaped_CPU=combined(),
            wall=time.monotonic()-WALL0,all_output_bytes=actual_output,output_files=len(actual_files)))
    final=io.encode(receipt);need(len(final)<=64<<10,'bounded controller stdout')
    sys.stdout.buffer.write(final);sys.stdout.buffer.flush()
    need(time.process_time()<=9 and combined()<=900 and time.monotonic()-WALL0<1180,'post-flush resources')
    return 0 if complete else 1

if __name__=='__main__':
    try:code=main()
    except BaseException as exc:
        try:print(json.dumps(dict(complete=False,event_key=KEY,error_type=type(exc).__name__,
            error=str(exc)[:2048],no_retry=True,no_complete_controller_receipt_established=True)),flush=True)
        except BaseException:pass
        code=1
    raise SystemExit(code)
