"""One bounded, publicly sourced aggregate audit; no model or raw prediction execution."""
from pathlib import Path
import hashlib,json,os,resource,signal,sys,time

ROOT = Path(__file__).resolve().parent
EVENT = 'wsp0b80-grpo-fcs-public-aggregate-once-v1'


def main(expected):
    wall=time.monotonic()
    os.umask(0o077);sys.set_int_max_str_digits(20000)
    resource.setrlimit(resource.RLIMIT_CPU,(12,13))
    resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(2*1024**2,)*2)
    resource.setrlimit(resource.RLIMIT_NOFILE,(128,128))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    if os.getpriority(os.PRIO_PROCESS,0)<15:
        raise ValueError('nice15 required')
    signal.alarm(20)
    raw=(ROOT/'PROTOCOL_FROZEN.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError('frozen protocol identity')
    protocol=json.loads(raw)
    if protocol['event']!=EVENT or protocol['status']!='FROZEN_REVIEWED_ONCE':
        raise ValueError('frozen once event')
    for name,pin in protocol['sources'].items():
        path=ROOT/name
        if path.is_symlink() or not path.is_file() or path.stat().st_size!=pin['bytes']:
            raise ValueError('regular exact source '+name)
        if hashlib.sha256(path.read_bytes()).hexdigest()!=pin['sha256']:
            raise ValueError('source digest '+name)
    with (ROOT/'ONCE.lock').open('xb') as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    out=ROOT/'audit_once';out.mkdir(mode=0o700,exist_ok=False)
    sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'vendor'))
    from audit_core import parse_public_data,reconstruct,multiplicity
    from qualifications import run
    from analysis.fcs import split
    records=[];total=0;opens={}
    allowed={os.path.abspath(str(ROOT/name)) for name in protocol['sources']}
    root=os.path.abspath(str(out))
    def audit(event,args):
        if event=='open':
            path,mode,flags=args
            if not isinstance(path,(str,bytes,os.PathLike)):
                raise ValueError('no arbitrary descriptor input')
            name=os.path.abspath(os.fsdecode(path))
            writing=bool(flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND))
            if not (name.startswith(root+os.sep) if writing else name in allowed):
                raise ValueError('closed scientific scope '+name)
            if name not in opens and len(opens)>=64:
                raise ValueError('bounded open accounting')
            row=opens.setdefault(name,{'reads':0,'writes':0})
            row['writes' if writing else 'reads']+=1
        elif event.startswith(('socket.','subprocess.')) or event in ('os.system','os.fork','os.posix_spawn','os.exec'):
            raise ValueError('no network/child execution')
    def save(name,value,terminal=False):
        nonlocal total
        data=(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n').encode()
        cap=4*1024**2-(0 if terminal else 256*1024)
        if '/' in name or len(data)>2*1024**2 or total+len(data)>cap:
            raise ValueError('bounded reserved output')
        total+=len(data)
        with (out/name).open('xb') as f:
            f.write(data);f.flush();os.fsync(f.fileno())
        records.append(dict(name=name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
    sys.addaudithook(audit)
    save('START.json',dict(event=EVENT,protocol_sha256=expected,pid=os.getpid(),sources=protocol['sources']))
    try:
        qualification=run(split)
        save('SYNTHETIC_QUALIFICATION.json',qualification)
        data=parse_public_data((ROOT/'vendor/docs/static/js/data.js').read_bytes())
        result=reconstruct(data)
        result['multiple_comparison_sensitivity']=multiplicity(data,result)
        result.update(complete=True,event=EVENT,model_forwards=0,BP_steps=0,
            raw_paired_predictions_available=False,CPU_before_result=time.process_time(),
            wall_before_result=time.monotonic()-wall,max_RSS_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        save('RESULT.json',result,terminal=True)
        save('OPEN_ACCOUNTING.json',opens.copy(),terminal=True)
        save('OUTPUT_MANIFEST.json',records.copy(),terminal=True)
    except BaseException as error:
        frames=[];trace=error.__traceback__
        while trace is not None and len(frames)<64:
            frames.append(dict(file=trace.tb_frame.f_code.co_filename,line=trace.tb_lineno,function=trace.tb_frame.f_code.co_name));trace=trace.tb_next
        save('STOPPED.json',dict(complete=False,error_type=type(error).__name__,error=str(error)[:2000],
            frames=frames,CPU=time.process_time(),wall=time.monotonic()-wall),terminal=True)
        raise
    print(json.dumps(dict(event=EVENT,CPU_after_fsync=time.process_time(),wall_after_fsync=time.monotonic()-wall,
        output_bytes=total)),flush=True)
    if time.process_time()>=12 or time.monotonic()-wall>=20:
        raise ValueError('postflush resource acceptance')
    signal.alarm(0)


if __name__=='__main__':
    if len(sys.argv)!=2:
        raise SystemExit('one frozen protocol SHA required')
    main(sys.argv[1])
