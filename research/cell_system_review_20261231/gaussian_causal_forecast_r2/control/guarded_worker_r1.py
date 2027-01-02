"""Whole source/runtime guards around one driver, plus independent death/time limits."""
import argparse
import os
from pathlib import Path
import resource
import sys
import time
import traceback

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from frozen_io_r1 import need,read,write_json
from runtime_guard_r1 import Guard,isolate

START=time.monotonic()


def wall():
    need(time.monotonic()-START<180,'whole guarded worker wall')


def main(args):
    isolate(args.parent_pid,180)
    guard=Guard(args.root,args.binding_sha256)
    root=guard.root
    need(os.getcwd()==str(root),'owned worker cwd')
    error=after_error=None
    executions=0
    try:
        write_json(root/'custody'/'INPUT_ENVIRONMENT_BEFORE.private.json',guard.full(wall,False))
        driver=guard.inputs/'control'/'qualify_once_r1.py'
        source=read(driver)
        code=compile(source,str(driver),'exec',dont_inherit=True)
        sys.argv=[str(driver),'--root',str(root),'--binding-sha256',args.binding_sha256]
        namespace={'__name__':'__main__','__file__':str(driver),'__package__':None,'__cached__':None,'__spec__':None}
        executions=1
        exec(code,namespace,namespace)
    except BaseException as exc:
        error={'type':type(exc).__name__,'error':str(exc),'traceback':traceback.format_exc()}
        traceback.print_exc()
    try:
        artifact=(root/'evidence'/'BUILD_RECEIPT.private.json').exists()
        write_json(root/'custody'/'INPUT_ENVIRONMENT_AFTER.private.json',guard.full(wall,artifact))
    except BaseException as exc:
        after_error={'type':type(exc).__name__,'error':str(exc),'traceback':traceback.format_exc()}
        traceback.print_exc()
    report={'schema':'forecast.guarded-worker-result.r1','driver_executions':executions,
        'driver_error':error,'after_guard_error':after_error,
        'success_pending_outer':executions==1 and error is None and after_error is None,
        'wall_before_result_seconds':time.monotonic()-START,'CPU_self_seconds':time.process_time(),
        'CPU_children_seconds':resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime
            +resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime,
        'per_process_limits_not_aggregate_descendant_isolation':True}
    write_json(root/'custody'/'GUARDED_WORKER_RESULT.json',report)
    wall()
    guard.inputs_guard()
    need(report['success_pending_outer'],'guarded worker failed')
    # SIGALRM remains armed until process exit; the original parent remains bound.


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',required=True)
    parser.add_argument('--binding-sha256',required=True)
    parser.add_argument('--parent-pid',type=int,required=True)
    args=parser.parse_args()
    try:
        main(args)
    except BaseException as exc:
        traceback.print_exc()
        try:
            write_json(Path(args.root)/'custody'/'FAILURE.worker.json',{
                'type':type(exc).__name__,'error':str(exc),'traceback':traceback.format_exc()})
        except BaseException:
            pass
        raise SystemExit(1)
