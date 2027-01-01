"""Bounded original-own-law risk action analysis; never a weight/Actor execution."""
from pathlib import Path
import gzip
import hashlib
import json
import os
import resource
import signal
import sys
import time

ROOT=Path(__file__).resolve().parent
EVENT='wsp0b80-development177-common-eta-risk-action-gate-once-v1'
CAP=64<<20
RESERVE=1<<20


def main(expected):
    wall=time.monotonic();os.umask(0o077);sys.set_int_max_str_digits(20000)
    resource.setrlimit(resource.RLIMIT_CPU,(180,181))
    resource.setrlimit(resource.RLIMIT_AS,(768<<20,768<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20))
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    if os.getpriority(os.PRIO_PROCESS,0)<15:
        raise ValueError('nice15 required')
    signal.alarm(220)
    raw=(ROOT/'ACTUAL_PROTOCOL_FROZEN.json').read_bytes()
    if len(raw)>128<<10 or hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError('frozen protocol SHA')
    protocol=json.loads(raw)
    if protocol['event']!=EVENT or protocol['status']!='FROZEN_REVIEWED_ONCE' or \
       protocol['remote_root']!=str(ROOT):
        raise ValueError('fixed reviewed once-only event root')
    for name,pin in protocol['sources'].items():
        path=ROOT/name
        if path.is_symlink() or path.stat().st_size!=pin['bytes'] or \
           hashlib.sha256(path.read_bytes()).hexdigest()!=pin['sha256']:
            raise ValueError('pinned source '+name)
    sys.path.insert(0,str(ROOT))
    from exact_math import Arithmetic,need
    from saved_inputs import read,unique,pin
    from gate_pipeline import run
    with (ROOT/'ACTUAL_ONCE.lock').open('xb') as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    out=ROOT/'actual_once';out.mkdir(mode=0o700,exist_ok=False)
    allowed={r['path'] for r in protocol['metadata_inputs'].values()}
    allowed.add(protocol['synthetic_result']['path'])
    opens={};read_log=[]
    def hook(event,args):
        if event=='open':
            path,mode,flags=args
            need(isinstance(path,(str,bytes,os.PathLike)),'no arbitrary descriptor open')
            name=os.path.abspath(os.fsdecode(path))
            writing=bool(flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND))
            need(name.startswith(str(out)+os.sep) if writing else name in allowed,
                 'closed own-law risk-gate read/write domain: '+name)
            need(name in opens or len(opens)<2048,'bounded open accounting')
            row=opens.setdefault(name,dict(reads=0,writes=0));row['writes' if writing else 'reads']+=1
        elif event.startswith(('socket.','subprocess.')) or event in \
             ('os.system','os.fork','os.posix_spawn','os.exec'):
            raise ValueError('no child or network execution')
    class Writer:
        def __init__(self):
            self.total=len(raw);self.rows=[]
        def json(self,name,value,terminal=False,compressed=False):
            body=(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
            need(len(body)<=64<<20,'per-case expanded result bound')
            data=gzip.compress(body,mtime=0) if compressed else body
            need('/' not in name and name not in ('','.','..') and len(data)<=4<<20 and
                 self.total+len(data)<=CAP-(0 if terminal else RESERVE),'precharged bounded output')
            self.total+=len(data)
            with (out/name).open('xb') as f:
                f.write(data);f.flush();os.fsync(f.fileno())
            row=dict(name=name,**pin(data));self.rows.append(row);return row
    writer=Writer();sys.addaudithook(hook)
    writer.json('START.json',dict(event=EVENT,protocol_sha256=expected,sources=protocol['sources'],
        metadata_inputs=protocol['metadata_inputs'],synthetic_result=protocol['synthetic_result'],
        python=sys.version,CPU_affinity=sorted(os.sched_getaffinity(0))))
    try:
        qualification=unique(read(protocol['synthetic_result'],allowed,read_log))
        need(qualification['complete'] is True and qualification['breakpoint_cases']==540 and
             qualification['policy_cases']==480 and qualification['exact_performance_identities']==960 and
             qualification['global_utility_lower_bound_checks']==1920 and
             qualification['expected_rejections']==qualification['actual_rejections']==8 and
             qualification['unresolved_eta_rejected'] is True,'complete fixed independent qualification')
        ar=Arithmetic(max_operations=60000000,cpu_seconds=170,wall_seconds=195)
        result=run(protocol,allowed,read_log,writer,ar)
        ar.budget()
        result.update(event=EVENT,CPU_before_result=time.process_time(),
            wall_before_result=time.monotonic()-wall,
            max_RSS_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            synthetic_result=protocol['synthetic_result'],metadata_inputs=protocol['metadata_inputs'])
        writer.json('RESULT.json',result,True)
        writer.json('FIXED_FILE_READ_LOG.json',read_log,True)
        writer.json('OPEN_ACCOUNTING.json',opens.copy(),True)
        writer.json('OUTPUT_MANIFEST.json',writer.rows.copy(),True)
    except BaseException as error:
        frames=[];trace=error.__traceback__
        while trace is not None and len(frames)<64:
            frames.append(dict(file=trace.tb_frame.f_code.co_filename,
                               line=trace.tb_lineno,function=trace.tb_frame.f_code.co_name))
            trace=trace.tb_next
        failure=dict(complete=False,error_type=type(error).__name__,error=str(error)[:2000],
            frames=frames,CPU=time.process_time(),wall=time.monotonic()-wall)
        try:
            writer.json('STOPPED.json',failure,True)
        except BaseException:
            pass
        print(json.dumps(failure,sort_keys=True),file=sys.stderr,flush=True)
        return 1
    need(time.process_time()<180 and time.monotonic()-wall<220,'terminal complete event budget')
    print(json.dumps(dict(event=EVENT,complete=True,CPU_after_fsync=time.process_time(),
        wall_after_fsync=time.monotonic()-wall,output_bytes_including_lock=writer.total)),flush=True)
    signal.alarm(0)
    return 0


if __name__=='__main__':
    if len(sys.argv)!=2:
        raise SystemExit('one frozen protocol SHA required')
    sys.exit(main(sys.argv[1]))
