"""Exact original ray owner lifecycle functions; metadata review binds their AST."""
import os,signal,time

def need(ok,message):
    if not ok: raise ValueError(message)

def observe(proc):
    need(proc.returncode is None,"Retain unreaped leader until final group signal")
    value=os.waitid(os.P_PID,proc.pid,os.WEXITED|os.WNOWAIT|os.WNOHANG)
    need(value is None or value.si_pid==proc.pid,"Owned leader observation")
    return value
def exited(value):
    return value is not None and value.si_code in (os.CLD_EXITED,os.CLD_KILLED,os.CLD_DUMPED)
def cleanup_owned(proc,hard_deadline,terminal):
    need(not terminal["cleanup_attempted"],"One cleanup transaction only")
    terminal["cleanup_attempted"]=True
    blocked=signal.pthread_sigmask(signal.SIG_BLOCK,{signal.SIGTERM})
    problems=[]
    try:
        info=observe(proc)
        if not exited(info):
            terminal["term_group_attempts"]+=1
            try:os.killpg(proc.pid,signal.SIGTERM);terminal["term_group_delivered"]+=1
            except OSError as exc:
                if not isinstance(exc,ProcessLookupError) or not exited(observe(proc)):
                    problems.append("TERM group: "+repr(exc))
            grace=min(time.monotonic()+.75,hard_deadline-1.0)
            while not exited(info) and time.monotonic()<grace:
                time.sleep(min(.005,max(.001,grace-time.monotonic())))
                info=observe(proc)
        # This is the only final group signal. The original leader is still owned.
        info=observe(proc)
        terminal["final_kill_group_attempts"]+=1
        try:os.killpg(proc.pid,signal.SIGKILL);terminal["final_kill_group_delivered"]+=1
        except OSError as exc:
            if not isinstance(exc,ProcessLookupError) or not exited(info):
                problems.append("Final group kill: "+repr(exc))
        # Numeric group permission is consumed. Direct child cleanup may now reap.
        terminal["direct_kill_requests"]+=1
        try:proc.kill()
        except ProcessLookupError:pass
        left=hard_deadline-time.monotonic()
        need(left>0,"Hard cleanup deadline before wait")
        terminal["returncode"]=proc.wait(timeout=min(.5,left))
        terminal["child_reaped"]=True
        terminal["process_return_observations"]+=1
        terminal["cleanup_problems"]=problems
        terminal["cleanup_confirmed"]=not problems
        need(not problems,"Owned cleanup reported an error")
    finally:signal.pthread_sigmask(signal.SIG_SETMASK,blocked)
