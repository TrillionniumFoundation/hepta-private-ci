"""Once-only independent qualification, isolated from every actual input."""
from pathlib import Path
import hashlib
import json
import os
import resource
import signal
import sys
import time

ROOT=Path(__file__).resolve().parent
EVENT='wsp0b80-global-hinge-action-gate-synthetic-once-v1'
CAP=4<<20
RESERVE=256<<10


def main(expected):
    wall=time.monotonic();os.umask(0o077);sys.set_int_max_str_digits(20000)
    resource.setrlimit(resource.RLIMIT_CPU,(12,13))
    resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(2<<20,2<<20))
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    if os.getpriority(os.PRIO_PROCESS,0)<15:
        raise ValueError('nice15 required')
    signal.alarm(20)
    raw=(ROOT/'SYNTHETIC_PROTOCOL_FROZEN.json').read_bytes()
    if len(raw)>64<<10 or hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError('frozen source protocol identity')
    protocol=json.loads(raw)
    if protocol['event']!=EVENT or protocol['status']!='FROZEN_REVIEWED_ONCE':
        raise ValueError('fixed unique synthetic event')
    for name,pin in protocol['sources'].items():
        path=ROOT/name
        if path.is_symlink() or path.stat().st_size!=pin['bytes'] or \
           hashlib.sha256(path.read_bytes()).hexdigest()!=pin['sha256']:
            raise ValueError('source pin '+name)
    sys.path.insert(0,str(ROOT))
    from exact_math import Arithmetic,need
    from common_threshold import common_threshold
    from directed_mixture import envelopes
    from qualification import qualify
    with (ROOT/'SYNTHETIC_ONCE.lock').open('xb') as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    out=ROOT/'synthetic_once';out.mkdir(mode=0o700,exist_ok=False)
    opened={}
    def hook(event,args):
        if event=='open':
            path,mode,flags=args
            need(isinstance(path,(str,bytes,os.PathLike)),'no arbitrary descriptor opens')
            name=os.path.abspath(os.fsdecode(path))
            writing=bool(flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND))
            need(writing and name.startswith(str(out)+os.sep),'synthetic closed data domain')
            need(name in opened or len(opened)<128,'bounded synthetic open log')
            opened[name]=opened.get(name,0)+1
        elif event.startswith(('socket.','subprocess.')) or event in \
             ('os.system','os.fork','os.posix_spawn','os.exec'):
            raise ValueError('no external execution or network')
    class Writer:
        def __init__(self):
            self.total=len(raw);self.rows=[]
        def write(self,name,obj,terminal=False):
            data=(json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
            need('/' not in name and len(data)<=2<<20 and
                 self.total+len(data)<=CAP-(0 if terminal else RESERVE),'bounded output including lock')
            self.total+=len(data)
            with (out/name).open('xb') as f:
                f.write(data);f.flush();os.fsync(f.fileno())
            self.rows.append(dict(name=name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
    writer=Writer();sys.addaudithook(hook)
    writer.write('START.json',dict(event=EVENT,protocol_sha256=expected,sources=protocol['sources'],
        python=sys.version,CPU_affinity=sorted(os.sched_getaffinity(0))))
    try:
        ar=Arithmetic(max_operations=2000000,cpu_seconds=10,wall_seconds=17)
        result=qualify(ar,envelopes)
        # A non-dyadic point mass deliberately has distinct Q128 endpoint cutoffs.
        try:
            common_threshold([[dict(payoff='-1/3',mass='1')]],['nondyadic_point'])
        except ValueError as error:
            need('eta unresolved' in str(error),'specific unresolved cutoff rejection')
        else:
            raise ValueError('unresolved common cutoff accepted')
        result.update(event=EVENT,unresolved_eta_rejected=True,
            CPU_before_result=time.process_time(),wall_before_result=time.monotonic()-wall,
            max_RSS_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        writer.write('RESULT.json',result,True)
        writer.write('OPEN_ACCOUNTING.json',opened.copy(),True)
        writer.write('OUTPUT_MANIFEST.json',writer.rows.copy(),True)
    except BaseException as error:
        frames=[];trace=error.__traceback__
        while trace is not None and len(frames)<64:
            frames.append(dict(file=trace.tb_frame.f_code.co_filename,
                               line=trace.tb_lineno,function=trace.tb_frame.f_code.co_name))
            trace=trace.tb_next
        writer.write('STOPPED.json',dict(complete=False,error_type=type(error).__name__,
            error=str(error)[:2000],frames=frames,CPU=time.process_time(),
            wall=time.monotonic()-wall),True)
        raise
    need(time.process_time()<12 and time.monotonic()-wall<20,'terminal event budget')
    print(json.dumps(dict(event=EVENT,complete=True,CPU_after_fsync=time.process_time(),
        wall_after_fsync=time.monotonic()-wall,output_bytes_including_lock=writer.total)),flush=True)
    signal.alarm(0)


if __name__=='__main__':
    if len(sys.argv)!=2:
        raise SystemExit('one frozen protocol SHA required')
    main(sys.argv[1])
