"""One exact reachable-support ray proposal; no original BLAS or probability work."""
from pathlib import Path
import hashlib
import json
import os
import resource
import signal
import stat
import sys
import time

ROOT=Path(__file__).resolve().parent
EVENT='wsp0b80-development177-reachable-safe-ray-proposal-once-v1'
CAP=16<<20
RESERVE=1<<20


def bounded_source(name, expected_bytes=None):
    if type(name) is not str or '/' in name or name in ('','.','..'):
        raise ValueError('fixed source basename')
    path=ROOT/name
    for ancestor in (path,*path.parents):
        if ancestor.is_symlink():
            raise ValueError('no source path symlink')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        before=os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or not 0<=before.st_size<=1<<20:
            raise ValueError('bounded regular source extent before allocation')
        if expected_bytes is not None and before.st_size!=expected_bytes:
            raise ValueError('exact source extent before allocation')
        chunks,left=[],before.st_size
        while left:
            part=os.read(fd,min(left,65536))
            if not part:
                raise ValueError('complete bounded source read')
            chunks.append(part)
            left-=len(part)
        after=os.fstat(fd)
        fields=('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')
        if any(getattr(before,k)!=getattr(after,k) for k in fields):
            raise ValueError('stable source descriptor')
        return b''.join(chunks)
    finally:
        os.close(fd)


def main(expected):
    wall=time.monotonic()
    os.umask(0o077)
    sys.set_int_max_str_digits(20000)
    resource.setrlimit(resource.RLIMIT_CPU,(180,181))
    resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20))
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    if os.getpriority(os.PRIO_PROCESS,0)<15:
        raise ValueError('nice15 required')
    signal.alarm(220)
    raw=bounded_source('PROTOCOL_FROZEN.json')
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError('one exact frozen protocol')
    protocol=json.loads(raw)
    if protocol['event']!=EVENT or protocol['status']!='FROZEN_REVIEWED_ONCE' or protocol['remote_root']!=str(ROOT):
        raise ValueError('one exact reviewed event/root')
    for name,identity in protocol['sources'].items():
        body=bounded_source(name,identity['bytes'])
        if hashlib.sha256(body).hexdigest()!=identity['sha256']:
            raise ValueError('pinned source '+name)
    sys.path.insert(0,str(ROOT))
    from input_io import need,pin
    from reachable_pipeline import run
    output=ROOT/'reachable_once'
    output.mkdir(mode=0o700,exist_ok=False)
    allowed=set()
    opens={}
    read_log=[]
    def hook(event,args):
        if event=='open':
            path,mode,flags=args
            need(isinstance(path,(str,bytes,os.PathLike)), 'no arbitrary descriptor open')
            name=os.path.abspath(os.fsdecode(path))
            writing=bool(flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND))
            need(name.startswith(str(output)+os.sep) if writing else name in allowed or name in (str(ROOT),str(output)), 'closed read/write domain')
            need(name in opens or len(opens)<2048, 'bounded open accounting')
            entry=opens.setdefault(name,dict(reads=0,writes=0))
            entry['writes' if writing else 'reads']+=1
        elif event.startswith(('socket.','subprocess.')) or event in ('os.system','os.fork','os.posix_spawn','os.exec'):
            raise ValueError('no network or child execution')
    class Writer:
        def __init__(self):
            self.total=0
            self.files=[]
        def save(self,name,body,terminal=False):
            need(type(body) is bytes and '/' not in name and name not in ('','.','..') and
                 len(body)<=4<<20 and self.total+len(body)<=CAP-(0 if terminal else RESERVE), 'precharged output budget')
            need(len(self.files)<256, 'output count cap')
            self.total+=len(body)
            with (output/name).open('xb') as file:
                file.write(body)
                file.flush()
                os.fsync(file.fileno())
            row=dict(name=name,**pin(body))
            self.files.append(row)
            return row
        def json(self,name,value,terminal=False):
            body=(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
            return self.save(name,body,terminal)
    writer=Writer()
    sys.addaudithook(hook)
    writer.save('EVENT_LOCK.json',raw)
    def budget():
        need(time.process_time()<170 and time.monotonic()-wall<195, 'scientific CPU/wall budget')
    writer.json('START.json',dict(event=EVENT,protocol_sha256=expected,source_files=protocol['sources'],
        metadata_inputs=protocol['metadata_inputs'],python=sys.version,affinity=sorted(os.sched_getaffinity(0)),
        initial_allowed_actual_input_files=0))
    try:
        result=run(protocol,allowed,read_log,writer,budget)
        budget()
        result.update(event=EVENT,CPU_before_result=time.process_time(),wall_before_result=time.monotonic()-wall,
            peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            metadata_inputs=protocol['metadata_inputs'],source_files=protocol['sources'])
        result_pin=writer.json('RESULT.json',result,True)
        writer.json('FIXED_READ_LOG.json',read_log,True)
        writer.json('OPEN_ACCOUNTING.json',opens.copy(),True)
        writer.json('OUTPUT_MANIFEST.json',writer.files.copy(),True)
    except BaseException as error:
        frames=[]
        trace=error.__traceback__
        while trace is not None and len(frames)<64:
            frames.append(dict(file=trace.tb_frame.f_code.co_filename,line=trace.tb_lineno,function=trace.tb_frame.f_code.co_name))
            trace=trace.tb_next
        failure=dict(complete=False,error_type=type(error).__name__,error=str(error)[:2000],frames=frames,
                     CPU=time.process_time(),wall=time.monotonic()-wall)
        try:
            writer.json('STOPPED.json',failure,True)
        except BaseException:
            pass
        print(json.dumps(failure),file=sys.stderr,flush=True)
        return 1
    for path in (output,ROOT):
        fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
        os.fsync(fd)
        os.close(fd)
    print(json.dumps(dict(event=EVENT,complete=True,result=result_pin,CPU_after_fsync=time.process_time(),
        wall_after_fsync=time.monotonic()-wall,output_bytes_including_lock=writer.total)),flush=True)
    need(time.process_time()<180 and time.monotonic()-wall<220,'post-fsync/post-stdout final resource gate')
    return 0


if __name__=='__main__':
    if len(sys.argv)!=2:
        raise SystemExit('one frozen protocol SHA required')
    sys.exit(main(sys.argv[1]))
