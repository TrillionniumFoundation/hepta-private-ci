"""Separate-budget saved-data audit using the unchanged qualified v2 owner primitive."""
import argparse
from datetime import datetime,timezone
import math
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback
import zipfile
from shared4 import *
import owner as qualified_owner
from prepare4 import resource_admission


def launch(freeze,freeze_sha,review,review_sha):
    f=check_freeze4(freeze,freeze_sha);check_review4(review,review_sha,freeze_sha)
    output=Path(f['output_root'])
    if output.exists() or Path(f['artifact_path']).exists():raise FileExistsError('Existing numeric identity; no replay')
    output.mkdir(exist_ok=False)
    start=time.monotonic();deadline=start+180
    command=['/usr/bin/timeout','--signal=TERM','--kill-after=2s','COMPUTE_AFTER_FSYNC',sys.executable,'-B',
        str(Path(__file__).resolve()),'--own','--freeze',str(freeze),'--freeze-sha256',freeze_sha,'--review',str(review),'--review-sha256',review_sha]
    durable_json(output/'OUTER_INTENT.json',dict(schema='hepta.saved-audit-outer-intent.v4',execution_id=EXECUTION_ID,
        utc=datetime.now(timezone.utc).isoformat(),freeze_sha256=freeze_sha,review_sha256=review_sha,
        outer_deadline_monotonic=deadline,command_template=command),exclusive=True)
    remaining=deadline-time.monotonic()
    if remaining<=0:raise TimeoutError('Outer deadline before exec')
    command[3]=format(remaining,'.9f')+'s'
    os.environ['SAVED_AUDIT_V4_OUTER_DEADLINE']=str(deadline)
    os.environ['SAVED_AUDIT_V4_ACTUAL_COMMAND']=json.dumps(command)
    os.environ['PYTHONDONTWRITEBYTECODE']='1'
    os.execv('/usr/bin/timeout',command)


def execute(freeze,freeze_sha,review,review_sha):
    entered=time.monotonic();f=check_freeze4(freeze,freeze_sha);check_review4(review,review_sha,freeze_sha)
    old,v2,checkpoint=verify_prior_boundary4()
    output=Path(f['output_root']);artifact=Path(f['artifact_path']);outer=float(os.environ['SAVED_AUDIT_V4_OUTER_DEADLINE'])
    intent=read_json(output/'OUTER_INTENT.json')
    if intent['execution_id']!=EXECUTION_ID or intent['freeze_sha256']!=freeze_sha or intent['review_sha256']!=review_sha:raise ValueError('Outer identity changed')
    receipt=dict(schema='hepta.saved-audit-physical-execution.v4',execution_id=EXECUTION_ID,status='preparing',
        utc=datetime.now(timezone.utc).isoformat(),freeze_sha256=freeze_sha,review_sha256=review_sha,
        environment=environment(),resource_admission=resource_admission(),prior_scientific_seconds=PRIOR_SECONDS,budget=f['budget'],stages={},
        payload_pgid=os.getpgrp(),outer_deadline_monotonic=outer,actual_outer_command=json.loads(os.environ['SAVED_AUDIT_V4_ACTUAL_COMMAND']),
        original_three_failed_executions_preserved=True,original_360_second_contract_status="CLOSED_FAILED",main_replays=0,cold_replays=0,core_calls=0,
        original_partial_checker_sha256=digest(V2/'actual_once/INDEPENDENT_CHECK.json'),
        original_partial_checker_actual_bounds=f['old_killed_checker_actual_bounds'],
        v3_killed_checker_actual_bounds=f['v3_killed_checker_actual_bounds'],
        v3_actual_execution_sha256=digest(V3/'actual_once/ACTUAL_EXECUTION.json'),
        v3_external_terminal_sha256=digest(V3/'EXTERNAL_TERMINAL_OBSERVATION.json'),
        v2_actual_execution_sha256=digest(V2/'actual_once/ACTUAL_EXECUTION.json'),
        v2_external_terminal_sha256=digest(V2/'EXTERNAL_TERMINAL_OBSERVATION.json'),
        counts_finalized=False,scientific_dispatches=1,scientific_retries=0,production_writes=0)
    durable_json(output/'RUN_INTENT.json',receipt,exclusive=True)
    receipt['run_intent_sha256']=digest(output/'RUN_INTENT.json')
    started=None;code=1
    try:
        env=dict(PYTHONPATH=f['source_root'],PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',
            MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
        started=time.monotonic();deadline=min(started+LEAF_SECONDS,outer-10)
        receipt.update(status='running',science_start_monotonic=started,leaf_deadline_monotonic=deadline)
        qualified_owner.run_stage('numeric',[str(Path(f['adapter_root'])/'audit_worker.py'),'--freeze',str(freeze),
            '--freeze-sha256',freeze_sha,'--output',str(output)],output,f['source_root'],deadline,env,receipt)
        ended=time.monotonic();elapsed=ended-started
        receipt.update(science_end_monotonic=ended,new_scientific_seconds=elapsed,total_scientific_seconds=PRIOR_SECONDS+elapsed)
        if elapsed>LEAF_SECONDS or elapsed>MAX_NEW_SECONDS:raise TimeoutError('Aggregate scientific budget exceeded')
        signal.setitimer(signal.ITIMER_REAL,max(.001,outer-time.monotonic()))
        n=read_json(output/'NUMERIC_COMPLETION.json')
        if n['status']!='completed' or not n['mechanical_checks_pass']:raise ValueError('Composite mechanical checks incomplete')
        c=n['reference_counters']
        assert n['actual_dyadic_readout_calls']==4096 and n['pair_checkpoints_completed']==128
        assert (c['reference_histories_completed'],c['reference_event_updates'],c['reference_hypothesis_updates'],c['deterministic_generator_replays'])==(384,32768,393216,256)
        counts=dict(schema='hepta.saved-audit-cumulative-counts.v4',execution_id=EXECUTION_ID,
            actual_new=f['expected_new_actual'],old_killed_checker_actual_bounds=f['old_killed_checker_actual_bounds'],
            v3_killed_checker_actual_bounds=f['v3_killed_checker_actual_bounds'],
            original_360_second_contract_status='CLOSED_FAILED',new_audit_separate_budget_seconds=120.,
            cumulative_actual_readout_enclosures=[24576,32768],
            cumulative_actual_integer_reference_histories=[2176,2688],cumulative_actual_integer_reference_events=[172032,212992],
            cumulative_actual_integer_reference_hypotheses=[2064384,2555904],cumulative_actual_generator_replays=[1536,2048],
            cumulative_actual_checker_bootstraps=[6,8],logical_unique_reference_histories=1536,
            derived_exact_mirror_references_new=128,derived_exact_mirror_references_cumulative=640,actual_new_core_calls=0,cumulative_actual_core_bounds=[252230,252426],
            logical_unique_panel_core_calls=252034,unique_counts_are_not_actual_cumulative_counts=True,
            prior_scientific_seconds=PRIOR_SECONDS,new_scientific_seconds=elapsed,total_scientific_seconds=PRIOR_SECONDS+elapsed)
        durable_json(output/'CUMULATIVE_COUNTS.json',counts,exclusive=True)
        check_freeze4(freeze,freeze_sha)
        receipt.update(status='completed',counts_finalized=True,numeric_result_sha256=digest(output/'NUMERIC_COMPLETION.json'),
            cumulative_counts_sha256=digest(output/'CUMULATIVE_COUNTS.json'),g4_q_gap_certificate_sha256=digest(output/'G4_Q_CERTIFICATE.json'),
            composite_numeric_qualification_pass=n['composite_numeric_qualification_pass'],field_qualification=n['field_qualification'])
        code=0
    except BaseException as error:
        receipt.update(status='failed',error=type(error).__name__+': '+str(error))
        if started is not None:receipt['new_scientific_seconds_to_failure_including_cleanup']=time.monotonic()-started
        (output/'OWNER_EXCEPTION.log').write_text(traceback.format_exc())
    finally:
        signal.setitimer(signal.ITIMER_REAL,max(.001,outer-time.monotonic()))
        receipt['owner_seconds']=time.monotonic()-entered
        receipt['maximum_owner_rss_bytes']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
        receipt['maximum_leaf_rss_bytes']=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss*1024
        durable_json(output/'ACTUAL_EXECUTION.json',receipt)
        manifest=[dict(path=str(p.relative_to(output)),bytes=p.stat().st_size,sha256=digest(p)) for p in sorted(output.rglob('*')) if p.is_file()]
        durable_json(output/'ARTIFACT_MANIFEST.json',dict(schema='hepta.saved-audit-artifact-manifest.v4',files=manifest),exclusive=True)
        with zipfile.ZipFile(artifact,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for p in sorted(output.rglob('*')):
                if p.is_file():z.write(p,'actual/'+str(p.relative_to(output)))
            for item in f['bound_files']:
                p=Path(item['path'])
                if p.is_relative_to(ROOT):z.write(p,'bound_inputs/'+str(p.relative_to(ROOT)))
            z.write(freeze,'metadata/AUDIT_FREEZE.json');z.write(review,'metadata/INDEPENDENT_SOURCE_REVIEW.json')
        outer_pass=time.monotonic()<outer
        if artifact.stat().st_size>33554432 or not outer_pass:code=1
        terminal=dict(schema='hepta.saved-audit-owner-terminal.v4',execution_id=EXECUTION_ID,returncode=code,status=receipt['status'],
            actual_execution_sha256=digest(output/'ACTUAL_EXECUTION.json'),artifact_path=str(artifact),artifact_bytes=artifact.stat().st_size,
            artifact_sha256=digest(artifact),absolute_outer_deadline_pass=outer_pass,production_writes=0)
        durable_json(output/'OWNER_TERMINAL.json',terminal,exclusive=True)
        if time.monotonic()>=outer:raise TimeoutError('Outer budget during terminal fsync')
        print(json.dumps(terminal,separators=(',',':')),flush=True)
        signal.setitimer(signal.ITIMER_REAL,0)
    return code


if __name__=='__main__':
    if sys.flags.optimize:raise RuntimeError('Assertions required')
    p=argparse.ArgumentParser();p.add_argument('--own',action='store_true')
    for n in ('freeze','freeze-sha256','review','review-sha256'):p.add_argument('--'+n,required=True)
    a=p.parse_args()
    if not a.own:launch(a.freeze,a.freeze_sha256,a.review,a.review_sha256)
    else:
        for sig in qualified_owner.STOP_SIGNALS:signal.signal(sig,qualified_owner.stop)
        deadline=float(os.environ['SAVED_AUDIT_V4_OUTER_DEADLINE'])
        if not math.isfinite(deadline) or deadline<=time.monotonic():raise TimeoutError('Outer deadline at entry')
        signal.setitimer(signal.ITIMER_REAL,max(.001,deadline-time.monotonic()))
        os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});resource.setrlimit(resource.RLIMIT_AS,(67108864,1006632960))
        raise SystemExit(execute(a.freeze,a.freeze_sha256,a.review,a.review_sha256))
