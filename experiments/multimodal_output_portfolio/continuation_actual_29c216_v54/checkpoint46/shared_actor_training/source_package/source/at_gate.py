"""Run only the byte-exact independent original gate, once per supplied witness."""
import os,subprocess,sys,time
from pathlib import Path
import at_contract as C
import at_io as IO
from wa_io import need,pin,parse,raw_json,read,sync

def run_gate(store,rel,input_path,evidence_root,check):
    gate=C.PARENT/'gate/VERIFY_ACTOR_INTERVALS.py'
    source=read(gate,64<<10,check);need(pin(source)['sha256']==C.GATE_SHA,'Original mathematical gate bytes')
    raw=read(input_path,32<<20,check);input_pin=pin(raw)
    parent=store.directory(rel);out=parent/'output'
    store.reserve_external(3,3*C.GATE_FILE_CAP)
    paths=[parent/'stdout.original.bin',parent/'stderr.original.bin'];fds=[];proc=None
    command=[sys.executable,'-I','-B','-u',str(gate),'--input',str(input_path),
             '--evidence-root',str(evidence_root),'--output',str(out)]
    store.obj(rel+'/REQUEST.json',{'args':command,'source':pin(source),'input':input_pin,
        'timeout_seconds':C.GATE_TIMEOUT,'max_output_files':3,'max_output_bytes':3*C.GATE_FILE_CAP,
        'replay_or_retry':False})
    start=time.monotonic();failure=None;code=None
    try:
        for p in paths:fds.append(os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600))
        proc=subprocess.Popen(command,cwd=parent,stdin=subprocess.DEVNULL,stdout=fds[0],stderr=fds[1],
            close_fds=True,start_new_session=True,env={'PATH':'/usr/bin:/bin','PYTHONHASHSEED':'0'})
        IO.ACTIVE=proc
        while proc.poll() is None:
            check();need(time.monotonic()-start<C.GATE_TIMEOUT,'Original gate child absolute timeout')
            time.sleep(.025)
        code=proc.returncode
    except BaseException as exc:failure=repr(exc)
    finally:
        IO.kill_owned()
        if proc is not None:
            try:code=proc.wait(timeout=3)
            except BaseException as exc:failure=(failure or '')+'; child close '+repr(exc)
        if proc is None or proc.poll() is not None:IO.ACTIVE=None
        for fd in fds:
            try:os.fsync(fd)
            finally:os.close(fd)
        sync(parent)
    streams={}
    for p in paths:
        if p.exists():
            body=store.collect_external(p.relative_to(store.root).as_posix(),C.GATE_FILE_CAP);streams[p.name]=pin(body)
    candidates=[p for p in (out/'RESULT.json',out/'FAILED_PREFIX.json') if p.exists()]
    parsed=None;result_pin=None
    if len(candidates)==1:
        p=candidates[0];body=store.collect_external(p.relative_to(store.root).as_posix(),C.GATE_FILE_CAP)
        parsed=parse(body,allow_float=True);result_pin=pin(body)
    output_names=[]
    if out.exists():
        need(out.resolve(strict=True)==out and out.is_dir(),'Exact gate output directory')
        output_names=sorted(p.name for p in out.iterdir())
        need(output_names in (['RESULT.json'],['FAILED_PREFIX.json']),
             'No undeclared child output or hidden partial file admitted')
    need(pin(read(gate,64<<10,check))==pin(source) and pin(read(input_path,32<<20,check))==input_pin,
         'Exact original gate and witness remained unchanged')
    record={'schema':C.PROFILE+'.gate-process','command':command,'source':pin(source),'input':input_pin,
        'exit_code':code,'error':failure,'elapsed_seconds':time.monotonic()-start,'streams':streams,
        'result':result_pin,'passed':code==0 and failure is None and parsed is not None
            and set(streams)=={'stdout.original.bin','stderr.original.bin'} and IO.ACTIVE is None
            and output_names==['RESULT.json']
            and len(candidates)==1 and candidates[0].name=='RESULT.json',
        'new_model_native_codec_DS_calls':0,'isqrt_calls':0,'automatic_retry':False}
    store.obj(rel+'/PROCESS.json',record)
    need(record['passed'] and parsed['schema']=='ndu.shared-actor.saved-interval-gate.result.v1'
         and parsed['status']=='CONDITIONAL_ARITHMETIC_RELATIONS_PASSED'
         and parsed['input']==input_pin and parsed['source_manifest_sha256']==C.DS_MF,
         'Fresh complete independent arithmetic gate success, otherwise no policy update')
    return parsed,record
