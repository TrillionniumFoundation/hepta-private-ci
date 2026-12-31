"""Single dispatch, shared-group leaf stages, absolute budgets, and physical receipts."""
import argparse
from datetime import datetime, timezone
import math
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import traceback
import zipfile
from common import *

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


def execute(freeze_path,freeze_sha,review_path,review_sha):
    entered=time.monotonic()
    f=check_freeze(freeze_path,freeze_sha)
    check_review(review_path,review_sha,freeze_sha)
    root,output,artifact=Path(f['original_root']),Path(f['output_root']),Path(f['artifact_path'])
    if artifact.exists(): raise FileExistsError('Artifact already exists; no replay')
    outer=read_json(output/'OUTER_INTENT.json')
    if outer['execution_id']!=EXECUTION_ID or outer['freeze_sha256']!=freeze_sha or outer['review_sha256']!=review_sha:
        raise ValueError('Outer unique intent changed')
    outer_deadline=float(os.environ['HCSN_CONTINUATION_OUTER_DEADLINE_MONOTONIC'])
    receipt=dict(schema='hepta.fresh-continuation-physical-execution.bd7197.v2',execution_id=EXECUTION_ID,
        utc=datetime.now(timezone.utc).isoformat(),status='preparing',adapter_freeze_sha256=freeze_sha,
        independent_review_sha256=review_sha,original_source_freeze_sha256=ORIGINAL_FREEZE,
        original_failed_artifact_sha256=digest(root/'original_failed/FRESH_POSITIVE_VALIDATION_V1.zip'),
        original_failed_execution_sha256=digest(root/'inputs/FROZEN_EXECUTION_IDENTITY.json'),
        original_failed_result_sha256=digest(root/'inputs/FROZEN_RESULTS.json'),
        prefix_sha256=digest(root/'inputs/PREFIX_1472.jsonl'),prefix_review_sha256=digest(root/'inputs/PREFIX_ADMISSION.json'),
        original_owner_status='failed',original_wrapper_exit_code_historical_summary=1,
        original_outer_receipt_original_bytes_restored=False,original_main_exit_code_recorded=False,
        original_scientific_seconds=240.11971519999497,budgets=f['budgets'],environment=environment(),
        worker_process_group_policy='INHERIT_OWNER_PAYLOAD_GROUP_LEAF_V1',payload_pgid=os.getpgrp(),
        outer_deadline_monotonic=outer_deadline,owner_entry_monotonic=entered,
        actual_outer_command=json.loads(os.environ['HCSN_CONTINUATION_ACTUAL_OUTER_COMMAND']),stages={},
        unique_continuation_dispatch=True,original_failed_run_restarted=False,continuation_retries=0,
        scientific_stage_attempted=False,counts_finalized=False,field_selection=False,
        new_candidate_materializations=0,optimizer_calls=0,production_writes=0)
    durable_json(output/'RUN_INTENT.json',receipt,exclusive=True)
    receipt['run_intent_sha256']=digest(output/'RUN_INTENT.json')
    code=1; pipeline_start=None
    try:
        env=dict(PYTHONPATH=f['source_root'],PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',
            OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',HCSN_EXECUTION_PROVIDER='LOCAL_OFFLINE_CPU_CONTINUATION_V2')
        pipeline_start=time.monotonic()
        first_deadline=min(pipeline_start+60,outer_deadline-10)
        receipt.update(status='running',scientific_stage_attempted=True,pipeline_start_monotonic=pipeline_start,
            main_and_cold_deadline_monotonic=first_deadline)
        run_stage('main',[str(Path(f['adapter_root'])/'continuation.py'),'--freeze',str(freeze_path),
            '--freeze-sha256',freeze_sha,'--output',str(output)],output,f['source_root'],first_deadline,env,receipt)
        panel=output/'unique_panel'
        run_stage('cold',['-m',MODULE+'.run','--cold-inputs',str(panel/'COLD_INPUTS.npy'),
            '--fields',str(panel/'inputs/ADMISSION.json'),'--source-freeze-sha256',ORIGINAL_FREEZE,
            '--cold-output',str(panel/'COLD_RESULT.json')],output,f['source_root'],first_deadline,env,receipt)
        receipt['main_and_cold_seconds']=time.monotonic()-pipeline_start
        if receipt['main_and_cold_seconds']>60: raise TimeoutError('Separate main+cold 60-second budget exceeded')
        checker_start=time.monotonic()
        checker_deadline=min(checker_start+59,pipeline_start+119,outer_deadline-10)
        receipt['checker_start_monotonic']=checker_start
        receipt['checker_deadline_monotonic']=checker_deadline
        run_stage('checker',['-m',MODULE+'.verify','--directory',str(panel),
            '--output-file',str(output/'INDEPENDENT_CHECK.json')],output,f['source_root'],checker_deadline,env,receipt)
        end=time.monotonic()
        receipt.update(checker_seconds=end-checker_start,new_scientific_seconds=end-pipeline_start,pipeline_end_monotonic=end)
        if receipt['checker_seconds']>59 or receipt['new_scientific_seconds']>119:
            raise TimeoutError('Separate checker or combined new scientific budget exceeded')
        receipt['total_old_and_new_scientific_seconds']=receipt['original_scientific_seconds']+receipt['new_scientific_seconds']
        if receipt['total_old_and_new_scientific_seconds']>360: raise TimeoutError('Original 360-second scientific budget exceeded')
        signal.setitimer(signal.ITIMER_REAL,max(.001,outer_deadline-time.monotonic()))
        main=read_json(output/'MAIN_ACTUAL.json'); cold=read_json(panel/'COLD_RESULT.json'); check=read_json(output/'INDEPENDENT_CHECK.json')
        if main['status']!='completed' or main['completed_histories']!=64 or main['ledger']['core_calls_completed']!=12544:
            raise ValueError('Actual main count mismatch')
        if cold['ledger']['core_calls_completed']!=130 or check['status']!='completed' or not check['mechanical_checks_pass']:
            raise ValueError('Original cold/checker completion mismatch')
        new_core=main['ledger']['core_calls_completed']+cold['ledger']['core_calls_completed']
        new_float=main['ledger']['bayes_updates_completed']+cold['ledger']['bayes_updates_completed']
        new_hyp=main['ledger']['hypothesis_updates_completed']+cold['ledger']['hypothesis_updates_completed']
        assert (new_core,new_float,new_hyp)==(12674,6208,74496)
        old_prefix=read_json(root/'inputs/PREFIX_ADMISSION.json')
        counters=dict(schema='hepta.fresh-continuation-cumulative-accounting.bd7197.v2',execution_id=EXECUTION_ID,
            actual_additional=dict(core_calls=new_core,float_bank_updates=new_float,float_hypothesis_updates=new_hyp,
                main_input_generation_attempts=main['input_generation_attempts'],main_histories=64,cold_histories=1,
                checker_deterministic_generator_replays=check['reference_counters']['deterministic_generator_replays'],
                checker_integer_reference_updates=check['reference_counters']['reference_event_updates'],
                checker_integer_reference_hypothesis_updates=check['reference_counters']['reference_hypothesis_updates'],
                checker_bootstrap_invocations=6,main_summary_bootstrap_invocations=1),
            original_actual_core_bounds=old_prefix['actual_core_bound'],
            cumulative_actual_core_bounds=dict(lower=239556+new_core,upper=239752+new_core),
            cumulative_actual_float_bank_bounds=dict(lower=116832+new_float,upper=116928+new_float),
            cumulative_actual_float_hypothesis_bounds=dict(lower=1401984+new_hyp,upper=1403136+new_hyp),
            logical_unique_panel=f['expected_unique_panel'],logical_unique_panel_is_not_actual_cumulative_receipt=True,
            original_counts_finalized=False,original_failed_run_restarted=False,original_failure_preserved=True,
            timing=dict(original_scientific_seconds=receipt['original_scientific_seconds'],
                new_main_and_cold_seconds=receipt['main_and_cold_seconds'],new_checker_seconds=receipt['checker_seconds'],
                new_scientific_seconds=receipt['new_scientific_seconds'],total_seconds=receipt['total_old_and_new_scientific_seconds']))
        durable_json(output/'CUMULATIVE_COUNTERS.json',counters,exclusive=True)
        check_freeze(freeze_path,freeze_sha)
        receipt.update(status='completed',counts_finalized=True,actual_additional_core_calls=new_core,
            cumulative_actual_core_bounds=counters['cumulative_actual_core_bounds'],
            logical_unique_panel_core_calls=252034,logical_unique_panel_is_not_physical_receipt=True,
            cumulative_counters_sha256=digest(output/'CUMULATIVE_COUNTERS.json'),
            unique_panel_result_sha256=digest(panel/'RESULTS.json'),independent_check_sha256=digest(output/'INDEPENDENT_CHECK.json'),
            main_actual_sha256=digest(output/'MAIN_ACTUAL.json'),cold_result_sha256=digest(panel/'COLD_RESULT.json'),
            numerical_qualification=dict(mechanical_checks_pass=check['mechanical_checks_pass'],
                q_reference_tolerance_pass=check['q_reference_tolerance_pass'],ideal_q_decision_ambiguous=check['ideal_q_decision_ambiguous']),
            field_qualification=check['field_qualification'])
        code=0
    except BaseException as error:
        receipt.update(status='failed',error=type(error).__name__+': '+str(error))
        (output/'OWNER_EXCEPTION.log').write_text(traceback.format_exc())
        if pipeline_start is not None and 'new_scientific_seconds' not in receipt:
            receipt['new_scientific_seconds_to_failure_including_cleanup']=time.monotonic()-pipeline_start
    finally:
        signal.setitimer(signal.ITIMER_REAL,max(.001,outer_deadline-time.monotonic()))
        receipt['owner_seconds']=time.monotonic()-entered
        receipt['maximum_owner_rss_bytes']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
        receipt['maximum_child_rss_bytes']=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss*1024
        durable_json(output/'ACTUAL_EXECUTION.json',receipt)
        manifest=[]
        for path in sorted(output.rglob('*')):
            if path.is_file(): manifest.append(dict(path=str(path.relative_to(output)),bytes=path.stat().st_size,sha256=digest(path)))
        durable_json(output/'ARTIFACT_MANIFEST.json',dict(schema='hepta.continuation-artifact-manifest.v2',files=manifest),exclusive=True)
        with zipfile.ZipFile(artifact,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for path in sorted(output.rglob('*')):
                if path.is_file(): z.write(path,'actual/'+str(path.relative_to(output)))
            for item in f['bound_files']:
                path=Path(item['path'])
                if path.is_relative_to(root): z.write(path,'original_inputs/'+str(path.relative_to(root)))
                elif path.is_relative_to(Path(f['adapter_root'])): z.write(path,'adapter_sources/'+str(path.relative_to(Path(f['adapter_root']))))
            z.write(freeze_path,'metadata/CONTINUATION_FREEZE.json')
            z.write(review_path,'metadata/INDEPENDENT_SOURCE_REVIEW.json')
        if artifact.stat().st_size>33554432: code=1
        outer_pass=time.monotonic()<outer_deadline
        if not outer_pass:code=1
        terminal=dict(schema='hepta.continuation-owner-terminal.v2',execution_id=EXECUTION_ID,returncode=code,
            status=receipt['status'],actual_execution_sha256=digest(output/'ACTUAL_EXECUTION.json'),
            artifact_path=str(artifact),artifact_bytes=artifact.stat().st_size,artifact_sha256=digest(artifact),
            original_failed_run_status='failed',production_writes=0,absolute_outer_deadline_pass=outer_pass)
        durable_json(output/'OWNER_TERMINAL.json',terminal,exclusive=True)
        if time.monotonic()>=outer_deadline:raise TimeoutError('Outer deadline reached during terminal fsync')
        print(json.dumps(terminal,separators=(',',':')),flush=True)
        signal.setitimer(signal.ITIMER_REAL,0)
    return code


if __name__=='__main__':
    if sys.flags.optimize: raise RuntimeError('Assertions must remain enabled')
    for sig in STOP_SIGNALS: signal.signal(sig,stop)
    outer_limit=float(os.environ['HCSN_CONTINUATION_OUTER_DEADLINE_MONOTONIC'])
    if not math.isfinite(outer_limit) or outer_limit<=time.monotonic():
        raise TimeoutError('Absolute outer deadline exhausted at owner entry')
    signal.setitimer(signal.ITIMER_REAL,max(.001,outer_limit-time.monotonic()))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS,(67108864,1006632960))
    ap=argparse.ArgumentParser()
    for name in ('freeze','freeze-sha256','review','review-sha256'): ap.add_argument('--'+name,required=True)
    a=ap.parse_args();raise SystemExit(execute(a.freeze,a.freeze_sha256,a.review,a.review_sha256))
