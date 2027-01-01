"""Qualified v2 stage-management functions, copied without semantic changes."""
import math
import os
import signal
import subprocess
import sys
import time
from shared5 import durable_json

STOP_SIGNALS = {signal.SIGTERM, signal.SIGINT, signal.SIGALRM}
STOP_REQUESTED = False

def stop(signum, frame):
    global STOP_REQUESTED
    if STOP_REQUESTED:
        return
    STOP_REQUESTED = True
    signal.setitimer(signal.ITIMER_REAL, 0)
    if signum == signal.SIGALRM:
        raise TimeoutError('Absolute owner phase deadline reached')
    raise InterruptedError('Owner payload group cancelled: '+str(signum))

def terminate_leaf(process):
    if process.poll() is not None:
        return
    try:
        process.terminate()
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=1)
    except subprocess.TimeoutExpired:
        try:
            process.kill()
        except ProcessLookupError:
            pass
        process.wait(timeout=1)

def run_stage(name, arguments, output, cwd, deadline, environment_values, receipt):
    entry = time.monotonic()
    stage = dict(name=name,entry_monotonic=entry,absolute_deadline_monotonic=deadline,
        status='intent',same_payload_group_required=True,executable=sys.executable,
        arguments=arguments,owner_pgid=os.getpgrp())
    process = None
    receipt['stages'][name] = stage
    durable_json(output/(name.upper()+'_INTENT.json'),stage,exclusive=True)
    after_intent = time.monotonic()
    stage['after_intent_fsync_monotonic'] = after_intent
    remaining = deadline-after_intent
    stage['remaining_after_intent_fsync_seconds'] = remaining
    if not math.isfinite(remaining) or remaining<=0:
        raise TimeoutError('No remaining absolute budget after intent fsync')
    child_env = os.environ.copy(); child_env.update(environment_values)
    child_env['HCSN_OUTER_DEADLINE_MONOTONIC'] = str(deadline)
    signal.setitimer(signal.ITIMER_REAL,max(.001,deadline-time.monotonic()))
    try:
        with (output/(name+'.stdout')).open('xb') as stdout,(output/(name+'.stderr')).open('xb') as stderr:
            previous = signal.pthread_sigmask(signal.SIG_BLOCK,STOP_SIGNALS)
            try:
                try:
                    process=subprocess.Popen([sys.executable,'-B']+arguments,cwd=cwd,stdout=stdout,stderr=stderr,
                        env=child_env,start_new_session=False,
                        preexec_fn=lambda:signal.pthread_sigmask(signal.SIG_SETMASK,previous))
                    stage.update(pid=process.pid,pgid=os.getpgid(process.pid),spawn_return_monotonic=time.monotonic())
                    if stage['pgid']!=os.getpgrp():
                        raise RuntimeError('Leaf escaped the owned payload process group')
                finally:
                    signal.pthread_sigmask(signal.SIG_SETMASK,previous)
                wait_remaining=deadline-time.monotonic()
                if wait_remaining<=0:
                    raise TimeoutError('Deadline exhausted during spawn')
                stage['remaining_after_spawn_seconds']=wait_remaining
                stage['returncode']=process.wait(timeout=wait_remaining)
                stage['status']='completed' if stage['returncode']==0 else 'failed'
            finally:
                if process is not None:
                    blocked=signal.pthread_sigmask(signal.SIG_BLOCK,STOP_SIGNALS)
                    try:
                        terminate_leaf(process)
                    finally:
                        signal.pthread_sigmask(signal.SIG_SETMASK,blocked)
    except BaseException as error:
        stage.update(status='failed',error=type(error).__name__+': '+str(error))
        if process is not None: stage['returncode']=process.poll()
        raise
    finally:
        stage['exit_monotonic']=time.monotonic()
        stage['elapsed_seconds']=stage['exit_monotonic']-entry
        stage['deadline_pass']=stage['exit_monotonic']<=deadline
        stage['leaf_reaped']=process is None or process.poll() is not None
        durable_json(output/(name.upper()+'_STAGE_RESULT.json'),stage)
    if stage['returncode']!=0 or not stage['deadline_pass']:
        raise RuntimeError(name+' failed or exceeded its original absolute budget')
    return stage
