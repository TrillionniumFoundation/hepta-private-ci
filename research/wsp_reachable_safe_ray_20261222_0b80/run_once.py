"""One bounded synthetic qualification, with no actual-data read domain."""
from pathlib import Path
import hashlib,json,os,resource,signal,stat,sys,time
ROOT=Path(__file__).resolve().parent
EVENT='wsp0b80-reachable-affine-ray-synthetic-once-v1'

def need(ok,message):
    if not ok:raise ValueError(message)

def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())

def source(name):
    need(type(name) is str and Path(name).name==name,'source basename')
    path=ROOT/name
    need(not any(p.is_symlink() for p in (path,*path.parents)),'no source symlink')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        before=os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size<=65536,'bounded regular source before allocation')
        with os.fdopen(fd,'rb',closefd=False) as file:raw=file.read(before.st_size+1)
        after=os.fstat(fd)
        need(len(raw)==before.st_size and all(getattr(before,k)==getattr(after,k) for k in
            ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')),'complete stable source')
        return raw
    finally:os.close(fd)

def main(expected):
    started=time.monotonic();os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU,(20,21));resource.setrlimit(resource.RLIMIT_AS,(256<<20,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(1<<20,)*2);resource.setrlimit(resource.RLIMIT_NOFILE,(32,32))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    current=os.getpriority(os.PRIO_PROCESS,0)
    if current<15:os.nice(15-current)
    signal.alarm(25);raw=source('PROTOCOL_FROZEN.json')
    need(pin(raw)['sha256']==expected,'one exact protocol');protocol=json.loads(raw)
    need(protocol['event']==EVENT and protocol['status']=='FROZEN_REVIEWED_ONCE','frozen once-only event')
    for name,identity in protocol['sources'].items():need(pin(source(name))==identity,'exact source identity '+name)
    sys.path.insert(0,str(ROOT))
    from qualify import run
    output=ROOT/'synthetic_once';output.mkdir(mode=0o700,exist_ok=False)
    written,count=0,0
    def hook(event,args):
        if event=='open':
            path,mode,flags=args
            need(isinstance(path,(str,bytes,os.PathLike)),'no arbitrary fd opens');name=os.path.abspath(os.fsdecode(path))
            writing=bool(flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND))
            need(name.startswith(str(output)+os.sep) if writing else name in (str(output),str(ROOT)),'no scientific or other input reads')
        elif event.startswith(('socket.','subprocess.')) or event in ('os.system','os.fork','os.posix_spawn','os.exec'):
            raise ValueError('no network or child process')
    def save(name,body):
        nonlocal written,count
        need(Path(name).name==name and len(body)<=1<<20 and written+len(body)<=2<<20 and count<8,'precharged complete output budget')
        written+=len(body);count+=1
        with (output/name).open('xb') as file:file.write(body);file.flush();os.fsync(file.fileno())
        return pin(body)
    def budget():need(time.process_time()<18 and time.monotonic()-started<22,'qualification CPU/wall budget')
    sys.addaudithook(hook);save('EVENT_LOCK.json',raw)
    try:
        result=run(budget);budget()
        result.update(event=EVENT,protocol=pin(raw),source_files=protocol['sources'],CPU_before_result=time.process_time(),
            wall_before_result=time.monotonic()-started,peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        result_pin=save('RESULT.json',(json.dumps(result,sort_keys=True,indent=2)+'\n').encode())
    except BaseException as error:
        failure=dict(complete=False,error_type=type(error).__name__,error=str(error),CPU=time.process_time(),wall=time.monotonic()-started)
        save('STOPPED.json',(json.dumps(failure,sort_keys=True)+'\n').encode());print(json.dumps(failure),file=sys.stderr,flush=True);return 1
    for path in (output,ROOT):
        fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
    print(json.dumps(dict(complete=True,event=EVENT,result=result_pin,counts=result['counts'],
        CPU_after_fsync=time.process_time(),wall_after_fsync=time.monotonic()-started,output_bytes=written)),flush=True)
    need(time.process_time()<20 and time.monotonic()-started<25,'complete post-flush budget');return 0

if __name__=='__main__':
    need(len(sys.argv)==2,'one frozen protocol SHA argument');sys.exit(main(sys.argv[1]))
