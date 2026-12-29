"""One owned process group; bounded cleanup and actual EOF are mandatory."""
import os,resource,selectors,signal,subprocess,time
from pathlib import Path
import h2_io as io

DRAIN_SECONDS=5.0
JOIN_SECONDS=5.0

def run(argv,*,cwd,output,label,wall,cpu,address_space,log_cap,env,after_spawn=None):
    output=Path(output);io.directory(output)
    request={'argv':argv,'cwd':str(cwd),'wall_limit':wall,'cpu_soft_hard':cpu,
        'address_space':address_space,'stdout_stderr_cap_each':log_cap,
        'thread_environment':{k:env[k] for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS')},
        'automatic_retry':False,'new_session':True,
        'post_stop_pipe_drain_seconds':DRAIN_SECONDS,
        'post_stop_leader_join_seconds':JOIN_SECONDS,
        'cleanup_within_existing_outer_wall':True}
    io.write_file(output/(label+'.REQUEST.json'),io.json_bytes(request),1024**2)
    def limits():
        resource.setrlimit(resource.RLIMIT_CPU,cpu);resource.setrlimit(resource.RLIMIT_AS,(address_space,address_space))
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    started=time.monotonic();proc=None;pgid=None;reason=None;streams={}
    selector=selectors.DefaultSelector();error=None;secondary=[];group_events=[]
    drain_deadline=None;join_deadline=None;stop_requested=False;exit_code=None
    def stop_group(trigger):
        nonlocal reason,drain_deadline,join_deadline,stop_requested
        reason=reason or trigger
        if drain_deadline is None:
            now=time.monotonic();drain_deadline=now+DRAIN_SECONDS;join_deadline=now+JOIN_SECONDS
        if proc is None or stop_requested:return
        stop_requested=True
        event={'trigger':trigger,'owned_pgid':pgid,
            'observed_leader_returncode':proc.returncode,'seconds':time.monotonic()-started}
        # start_new_session gives this invocation its own group.  Do not poll
        # or reap its leader while pipes are open: an exited leader can still
        # have descendants holding those pipes and its PID must stay reserved.
        try:
            os.killpg(pgid,signal.SIGKILL);event['result']='SIGKILL_sent_to_original_owned_group'
        except ProcessLookupError as exc:
            event['result']='original_owned_group_absent';event['error']=repr(exc)
        except BaseException as exc:
            event['result']='group_stop_failed';event['error']=repr(exc)
            secondary.append({'phase':'owned_group_stop','error':repr(exc)})
        group_events.append(event)
    def receive(wait):
        for key,_ in selector.select(wait):
            try:block=os.read(key.fd,65536)
            except BlockingIOError:continue
            row=streams[key.data]
            if not block:
                row['eof']=True;selector.unregister(key.fileobj);key.fileobj.close();continue
            row['seen']+=len(block);available=max(0,log_cap-row['stored']);kept=block[:available]
            done=row['file'].write(kept)
            if done!=len(kept):raise OSError('Short retained stream write')
            row['stored']+=len(kept)
            if len(kept)!=len(block):row['truncated']=True;stop_group('log_cap')
    def drain():
        while selector.get_map():
            remaining=drain_deadline-time.monotonic()
            if remaining<=0:
                secondary.append({'phase':'pipe_drain_deadline',
                    'non_eof_streams':sorted(key.data for key in selector.get_map().values())})
                return
            receive(min(.1,remaining))
    def join():
        remaining=JOIN_SECONDS if join_deadline is None else max(0.0,join_deadline-time.monotonic())
        return proc.wait(timeout=remaining)
    try:
        for name in ('stdout','stderr'):
            f=(output/(label+'.'+name+'.original')).open('xb')
            streams[name]={'file':f,'seen':0,'stored':0,'truncated':False,'eof':False,'durable':False}
            f.flush();os.fsync(f.fileno());io.sync_directory(output)
        proc=subprocess.Popen(argv,cwd=str(cwd),stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
            env=env,close_fds=True,start_new_session=True,preexec_fn=limits)
        pgid=proc.pid
        for name in ('stdout','stderr'):
            fd=getattr(proc,name);os.set_blocking(fd.fileno(),False);selector.register(fd,selectors.EVENT_READ,name)
        io.write_file(output/(label+'.START.json'),io.json_bytes({'pid':proc.pid,'owned_pgid':pgid,'request':request}),1024**2)
        if after_spawn is not None:after_spawn()
        while selector.get_map():
            if time.monotonic()-started>wall and reason is None:stop_group('wall_limit')
            if drain_deadline is not None:drain();break
            receive(.1)
        try:exit_code=join()
        except subprocess.TimeoutExpired:
            stop_group('leader_wait_timeout');exit_code=join()
        if exit_code!=0:reason=reason or 'nonzero_exit'
    except BaseException as exc:
        error={'type':type(exc).__name__,'message':str(exc)}
        stop_group('supervisor_error')
        try:
            if selector.get_map():drain()
        except BaseException as exc:secondary.append({'phase':'cleanup_drain','error':repr(exc)})
        if proc is not None:
            try:exit_code=join()
            except BaseException as exc:secondary.append({'phase':'cleanup_leader_join','error':repr(exc)})
        exit_code=None if proc is None else proc.returncode
    finally:
        # Closing a descriptor after the deadline is not evidence of EOF.
        for key in list(selector.get_map().values()):
            try:selector.unregister(key.fileobj);key.fileobj.close()
            except BaseException as exc:secondary.append({'phase':'close_pipe','error':repr(exc)})
        try:selector.close()
        except BaseException as exc:secondary.append({'phase':'close_selector','error':repr(exc)})
        if proc is not None:
            for name in ('stdout','stderr'):
                fd=getattr(proc,name)
                if fd is not None and not fd.closed:
                    try:fd.close()
                    except BaseException as exc:secondary.append({'phase':'close_unregistered_pipe','error':repr(exc)})
        for name,row in streams.items():
            try:row['file'].flush();os.fsync(row['file'].fileno());row['durable']=True
            except BaseException as exc:secondary.append({'phase':'stream_fsync','stream':name,'error':repr(exc)})
            try:row['file'].close()
            except BaseException as exc:
                row['durable']=False;secondary.append({'phase':'stream_close','stream':name,'error':repr(exc)})
        try:io.sync_directory(output)
        except BaseException as exc:
            for row in streams.values():row['durable']=False
            secondary.append({'phase':'stream_directory_fsync','error':repr(exc)})
    records={}
    for name,row in streams.items():
        item={'seen':row['seen'],'stored':row['stored'],'truncated':row['truncated'],
            'eof':row['eof'],'incomplete':not row['eof'],'durable':row['durable'],'complete':False}
        try:
            data=io.read_file(output/(label+'.'+name+'.original'),log_cap);item.update(io.pin(data))
            item['complete']=(row['eof'] and row['durable'] and not row['truncated'] and
                row['seen']==row['stored']==len(data))
        except BaseException as exc:
            item['readback_error']=repr(exc);secondary.append({'phase':'stream_readback','stream':name,'error':repr(exc)})
        records[name]=item
    result={'label':label,'request':request,'pid':None if proc is None else proc.pid,'owned_pgid':pgid,
        'exit_code':exit_code,'wall_seconds':time.monotonic()-started,'termination_reason':reason,
        'error':error,'preservation_errors':secondary,'group_cleanup_events':group_events,'streams':records,
        'passed':(exit_code==0 and reason is None and error is None and not secondary and
            set(records)=={'stdout','stderr'} and all(x['complete'] for x in records.values())),
        'automatic_retry':False,'non_eof_cannot_pass':True}
    io.write_file(output/(label+'.PROCESS.json'),io.json_bytes(result),1024**2)
    return result
