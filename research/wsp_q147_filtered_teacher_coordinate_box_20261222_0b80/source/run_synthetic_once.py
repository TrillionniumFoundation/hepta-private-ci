"""A separately authorized fixed synthetic qualification, never real teacher data."""
from pathlib import Path
import os
import resource
import sys
import time

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from bounded_io import need,unique,ClosedScope,Writer
from event_common import (load_contract,numerical_environment,preload_standard,
    loaded_python_paths,raw_file,alarm_after,elapsed_budget,finalize)


def main():
    cpu0,wall0=time.process_time(),time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU,(15,16))
    resource.setrlimit(resource.RLIMIT_AS,(832<<20,832<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(8<<20,8<<20))
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    numerical_environment();alarm_after(20)
    need(len(sys.argv)==2,'one synthetic protocol SHA')
    digest=sys.argv[1]
    protocol,source_reads=load_contract(ROOT,'SYNTHETIC_PROTOCOL_FROZEN.json',digest,'FROZEN_REVIEWED_ONCE')
    output=ROOT/'synthetic_once';output.mkdir(mode=0o700)
    fd=os.open(output/'ONCE.lock',os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:os.fsync(fd)
    finally:os.close(fd)
    preload_standard()
    import numpy as np
    import numpy.linalg
    import scipy.optimize
    import scipy.sparse
    import scipy.optimize._highspy._core
    import scipy.optimize._highspy._highs_options
    import cached_program
    import solver_profile
    import qualification
    mandatory=unique(raw_file(ROOT/'SCIPY_STATIC_SOURCE_PINS.json',cap=1<<20,
        expected=protocol['static_solver_source_pins']))['files']
    source=raw_file(ROOT/'joint_deploy.original.py',cap=1<<20,
        expected=protocol['source_files']['joint_deploy.original.py'])
    need(type(source) is bytes,'original CachedProgram consumes the pinned source bytes')
    reads=loaded_python_paths()|{str(ROOT/name) for name in protocol['source_files']}|{'/proc/self/maps'}
    scope=ClosedScope(reads);sys.addaudithook(scope.audit)
    budget=elapsed_budget(cpu0,wall0,13,18)
    writer=Writer(output,scope,budget,total_cap=8<<20,reserve=1<<20)
    ledger=dict(phase='synthetic_only_before_qualification',real_payload_paths_admitted=0)
    result=None
    try:
        writer.json('START.json',dict(event=protocol['event'],protocol_sha256=digest,
            fixed_synthetic_only=True,original_worlds=0,original_payload_reads=0))
        writer.sync_directory()
        profile_cpu=time.process_time();profile_wall=time.monotonic()
        before=solver_profile.capture(scope,budget,mandatory)
        profile_cost=dict(CPU=time.process_time()-profile_cpu,wall=time.monotonic()-profile_wall)
        writer.json('SOLVER_PROFILE_BEFORE.json',before)
        result=qualification.run(source,ledger);ledger['phase']='synthetic_qualification_returned'
        profile_cpu=time.process_time();profile_wall=time.monotonic()
        after=solver_profile.capture(scope,budget,mandatory,before)
        profile_cost['CPU']+=time.process_time()-profile_cpu
        profile_cost['wall']+=time.monotonic()-profile_wall
        profile_cost['bytes']=before['read_bytes']+after['read_bytes'];profile_cost['captures']=2
        profile_ref=writer.json('QUALIFIED_SOLVER_PROFILE.json',after)
        result['qualified_solver_profile']=profile_ref
        result['real_payload_paths_admitted']=0
        result['numerical_profile_cost_in_same_stage_budget']=profile_cost
        budget()
    except Exception as exc:
        result=dict(complete=False,error_type=type(exc).__name__,error=str(exc)[:4096],
            original_worlds=0,original_payload_reads=0,automatic_retry=False)
    writer.budget=elapsed_budget(cpu0,wall0,15,20)
    finalize(writer,scope,ledger,result,event=protocol['event'],phase='synthetic',
        protocol_sha256=digest,cpu0=cpu0,wall0=wall0,source_reads=source_reads)
    return 0 if result['complete'] else 1


if __name__=='__main__':raise SystemExit(main())
