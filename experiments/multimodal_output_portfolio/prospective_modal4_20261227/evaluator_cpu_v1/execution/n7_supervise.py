"""Unchanged bounded supervisor function from the frozen B2 executor."""
import os
import selectors
import signal
import subprocess
import time
from actor72_io import save,error_row,write_all


def run_child(command, cwd, control, *, wait_seconds, stream_cap):
    environment = {**os.environ, 'PYTHONDONTWRITEBYTECODE':'1', 'PYTHONHASHSEED':'0',
        'OPENBLAS_NUM_THREADS':'1', 'OMP_NUM_THREADS':'1', 'MKL_NUM_THREADS':'1',
        'NUMEXPR_NUM_THREADS':'1', 'VECLIB_MAXIMUM_THREADS':'1'}
    request={'argv':command,'cwd':str(cwd),'wait_seconds':wait_seconds,'stream_bytes_each':stream_cap,
        'environment_overrides':{k:environment[k] for k in ('PYTHONDONTWRITEBYTECODE','PYTHONHASHSEED',
            'OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS')}}
    save(control/'CHILD_REQUEST.original.json',request)
    handles={name:os.open(control/(name+'.original'),os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
             for name in ('stdout','stderr')}
    child=None;selector=selectors.DefaultSelector();started=time.monotonic()
    seen={'stdout':0,'stderr':0};stored=dict(seen);timed=False;overflow=False;errors=[];code=None
    try:
        child=subprocess.Popen(command,cwd=cwd,env=environment,stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
        save(control/'CHILD_START.original.json',{'pid':child.pid,'argv':command,'cwd':str(cwd),
            'start_monotonic':started,'automatic_retry':False})
        for name,stream in (('stdout',child.stdout),('stderr',child.stderr)):
            os.set_blocking(stream.fileno(),False);selector.register(stream,selectors.EVENT_READ,name)
        killed=False
        while selector.get_map() or child.poll() is None:
            if not killed and time.monotonic()-started>=wait_seconds:
                timed=True;os.killpg(child.pid,signal.SIGKILL);killed=True
            for key,_ in selector.select(.1):
                chunk=os.read(key.fileobj.fileno(),65536);name=key.data
                if not chunk:
                    selector.unregister(key.fileobj);key.fileobj.close();continue
                seen[name]+=len(chunk);keep=max(0,stream_cap-stored[name]);part=chunk[:keep]
                if part:write_all(handles[name],part);stored[name]+=len(part)
                if len(part)!=len(chunk):
                    overflow=True
                    if not killed:os.killpg(child.pid,signal.SIGKILL);killed=True
        code=child.wait()
    except BaseException as e:
        error_row(errors,'child_supervision',e)
        if child is not None and child.poll() is None:
            try:os.killpg(child.pid,signal.SIGKILL)
            except BaseException as kill:error_row(errors,'child_kill',kill)
            try:code=child.wait(timeout=10)
            except BaseException as wait:error_row(errors,'child_wait',wait)
        raise
    finally:
        selector.close()
        for fd in handles.values():
            try:os.fsync(fd)
            finally:os.close(fd)
        result={'exit_code':code,'timed_out':timed,'stream_limit_exceeded':overflow,
            'seen':seen,'stored':stored,'supervision_errors':errors,'wall_seconds':time.monotonic()-started,
            'automatic_retry':False,'full_streams':seen==stored and not overflow}
        save(control/'CHILD_PROCESS.original.json',result)
    return result
