"""One new bounded physical audit; historical executions and outputs stay immutable."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
if next(Path(__file__).resolve().parent.rglob('*.pyc'),None) is not None:
    raise RuntimeError('Unbound task bytecode caches are prohibited')
import argparse
import math
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback
import zipfile
import stage_owner as stage
from shared5 import *

def launch(freeze,freeze_sha,review,review_sha):
    os.umask(0o077)
    start=time.monotonic();deadline=start+OUTER_SECONDS
    f=check_freeze(freeze,freeze_sha);check_review(review,review_sha,freeze_sha)
    output=Path(f['output_root']);artifact=Path(f['artifact_path'])
    if output.exists() or artifact.exists():raise FileExistsError('V5 identity exists; no replay')
    resource_admission()
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    os.nice(15)
    resource.setrlimit(resource.RLIMIT_AS,(67108864,536870912))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    output.mkdir(exist_ok=False);fsync_dir(output.parent)
    command=['/usr/bin/timeout','--signal=TERM','--kill-after=2s','COMPUTE_AFTER_FSYNC',
        sys.executable,'-B',str(Path(__file__).resolve()),'--own',
        '--freeze',str(freeze),'--freeze-sha256',freeze_sha,'--review',str(review),'--review-sha256',review_sha]
    durable_json(output/'OUTER_INTENT.json',dict(schema='hepta.saved-audit-outer-intent.v5',
        execution_id=EXECUTION_ID,utc=utc(),freeze_sha256=freeze_sha,review_sha256=review_sha,
        launcher_entry_monotonic=start,absolute_outer_deadline_monotonic=deadline,
        command_template=command,helper_address_space_soft_bytes=67108864,
        outer_success_budget_seconds=180.,failure_kill_grace_seconds=2.),exclusive=True)
    remaining=deadline-time.monotonic()
    if remaining<=0:raise TimeoutError('Outer deadline before exec')
    command[3]=format(remaining,'.9f')+'s'
    os.environ['SAVED_AUDIT_V5_OUTER_DEADLINE']=str(deadline)
    os.environ['SAVED_AUDIT_V5_ACTUAL_COMMAND']=json.dumps(command)
    os.environ['PYTHONDONTWRITEBYTECODE']='1'
    os.execv('/usr/bin/timeout',command)

def execute(freeze,freeze_sha,review,review_sha):
    entered=time.monotonic()
    f=check_freeze(freeze,freeze_sha);check_review(review,review_sha,freeze_sha)
    output=Path(f['output_root']);artifact=Path(f['artifact_path'])
    outer=float(os.environ['SAVED_AUDIT_V5_OUTER_DEADLINE'])
    read_guard=install_task_input_guard(f,output,metadata_paths=(freeze,review),artifact_path=artifact)
    intent=read_json(output/'OUTER_INTENT.json')
    if (intent['execution_id'],intent['freeze_sha256'],intent['review_sha256'])!=(EXECUTION_ID,freeze_sha,review_sha):
        raise ValueError('Outer identity changed')
    receipt=dict(schema='hepta.saved-audit-physical-execution.v5',execution_id=EXECUTION_ID,
        status='preparing',utc=utc(),freeze_sha256=freeze_sha,review_sha256=review_sha,
        environment=environment(),resource_admission=resource_admission(),budget=f['budget'],stages={},
        payload_pgid=os.getpgrp(),absolute_outer_deadline_monotonic=outer,
        actual_outer_command=json.loads(os.environ['SAVED_AUDIT_V5_ACTUAL_COMMAND']),
        original_360_second_contract_status='CLOSED_FAILED',historical_v4_exit0_observation_retained=True,
        historical_v4_inner_numeric_certificate_bytes_recovered=False,
        prior_observations_sha256=digest(ROOT/'PRIOR_OBSERVATIONS.json'),
        scientific_dispatches=0,scientific_retries=0,counts_finalized=False,
        main_replays=0,cold_replays=0,core_calls=0,model_forwards=0,production_writes=0,
        final_process_outcome_requires='OWNER_TERMINAL.json and external tool exit')
    durable_json(output/'RUN_INTENT.json',receipt,exclusive=True)
    receipt['run_intent_sha256']=digest(output/'RUN_INTENT.json')
    start=None;code=1
    try:
        env=dict(PYTHONPATH=f['original_source_root'],PYTHONDONTWRITEBYTECODE='1',
            OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
        start=time.monotonic();deadline=min(start+LEAF_SECONDS,outer-15)
        receipt.update(status='running',science_start_monotonic=start,scientific_dispatches=1,
            leaf_absolute_deadline_monotonic=deadline)
        stage.run_stage('numeric',[str(Path(f['adapter_root'])/'audit_worker.py'),'--freeze',str(freeze),
            '--freeze-sha256',freeze_sha,'--output',str(output)],output,f['original_source_root'],deadline,env,receipt)
        ended=time.monotonic();elapsed=ended-start
        receipt.update(science_end_monotonic=ended,new_scientific_seconds_including_spawn_import_and_reap=elapsed)
        if elapsed>SCIENCE_SECONDS:raise TimeoutError('New separate 120-second science budget exceeded')
        stage.STOP_REQUESTED=False
        signal.setitimer(signal.ITIMER_REAL,max(.001,outer-time.monotonic()))
        n=read_json(output/'NUMERIC_COMPLETION.json')
        if n['status']!='completed' or not n['counts_finalized'] or not n['full_panel_numeric_qualification_pass']:
            raise ValueError('New full numerical audit incomplete')
        c=n['reference_counters']
        if (c['reference_histories_completed'],c['reference_event_updates'],c['reference_hypothesis_updates'],
            c['deterministic_generator_replays'],n['actual_readout_enclosures_completed'],
            n['completed_pair_checkpoints'],n['completed_family_checkpoints'])!=(1536,122880,1474560,1536,24576,768,6):
            raise ValueError('Exact new-operation accounting mismatch')
        if n['explicit_rng_activity']!=full_panel_explicit_rng_activity():
            raise ValueError('Explicit saved-seed RNG activity accounting mismatch')
        counts=dict(schema='hepta.saved-audit-current-accounting.v5',execution_id=EXECUTION_ID,
            actual_new=dict(integer_reference_histories=1536,integer_reference_events=122880,
                integer_reference_hypothesis_updates=1474560,deterministic_generator_replays=1536,
                deterministic_bootstrap_replays=6,stored_readout_enclosures=24576,
                explicit_rng_activity=n['explicit_rng_activity'],
                core_calls=0,model_forwards=0,cold_replays=0,new_independent_seeds=0,new_sample_generation=0),
            logical_unique_panel=dict(rows=1536,core_calls=252034),
            logical_panel_counts_are_not_actual_new_or_actual_cumulative_counts=True,
            historical_costs_are_retained_in_prior_observations_not_reconstructed_receipts=True,
            original_360_second_contract_status='CLOSED_FAILED',
            new_audit_separate_science_budget_seconds=120.,
            new_scientific_seconds_including_spawn_import_and_reap=elapsed)
        durable_json(output/'CURRENT_ACCOUNTING.json',counts,exclusive=True)
        check_freeze(freeze,freeze_sha)
        check_review(review,review_sha,freeze_sha)
        if read_guard['unbound_task_file_read_attempts'] or read_guard['immutable_task_file_write_attempts']:
            raise ValueError('Owner task input guard recorded a refused I/O attempt')
        receipt.update(status='numerical_phase_completed_pending_outer_terminal',counts_finalized=True,
            numeric_result_sha256=digest(output/'NUMERIC_COMPLETION.json'),
            current_accounting_sha256=digest(output/'CURRENT_ACCOUNTING.json'),
            full_panel_numeric_qualification_pass=n['full_panel_numeric_qualification_pass'],
            original_task_gates=n['original_task_gates'],field_qualification=n['field_qualification'])
        code=0
    except BaseException as error:
        receipt.update(status='failed',error=type(error).__name__+': '+str(error))
        if start is not None:receipt['new_scientific_seconds_to_failure_including_cleanup']=time.monotonic()-start
        (output/'OWNER_EXCEPTION.log').write_text(traceback.format_exc())
    finally:
        stage.STOP_REQUESTED=False
        signal.setitimer(signal.ITIMER_REAL,max(.001,outer-time.monotonic()))
        receipt['owner_seconds_to_receipt']=time.monotonic()-entered
        receipt['runtime_task_input_read_guard']=dict(read_guard)
        receipt['maximum_owner_rss_bytes']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
        receipt['maximum_leaf_rss_bytes']=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss*1024
        durable_json(output/'ACTUAL_EXECUTION.json',receipt)
        manifest=[dict(path=str(p.relative_to(output)),bytes=p.stat().st_size,sha256=digest(p))
            for p in sorted(output.rglob('*')) if p.is_file()]
        durable_json(output/'ARTIFACT_MANIFEST.json',
            dict(schema='hepta.saved-audit-artifact-manifest.v5',files=manifest,
                external_terminal_and_owner_terminal_are_retained_separately=True),exclusive=True)
        with zipfile.ZipFile(artifact,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for p in sorted(output.rglob('*')):
                if p.is_file():z.write(p,'actual/'+str(p.relative_to(output)))
            for i,item in enumerate(f['bound_files']):
                z.write(item['path'],'bound_inputs/'+format(i,'04d')+'/'+Path(item['path']).name)
            z.write(freeze,'metadata/AUDIT_FREEZE.json')
            z.write(review,'metadata/INDEPENDENT_SOURCE_REVIEW.json')
        with artifact.open('rb') as handle:os.fsync(handle.fileno())
        fsync_dir(artifact.parent)
        outer_pass=time.monotonic()<outer
        if artifact.stat().st_size>33554432 or not outer_pass:code=1
        terminal=dict(schema='hepta.saved-audit-owner-terminal.v5',execution_id=EXECUTION_ID,
            returncode=code,status='completed' if code==0 else 'failed',numeric_phase_status=receipt['status'],
            actual_execution_sha256=digest(output/'ACTUAL_EXECUTION.json'),
            artifact_path=str(artifact),artifact_bytes=artifact.stat().st_size,artifact_sha256=digest(artifact),
            absolute_outer_deadline_pass=outer_pass,production_writes=0)
        durable_json(output/'OWNER_TERMINAL.json',terminal,exclusive=True)
        if time.monotonic()>=outer:raise TimeoutError('Outer deadline during terminal fsync')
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
        for sig in stage.STOP_SIGNALS:signal.signal(sig,stage.stop)
        deadline=float(os.environ['SAVED_AUDIT_V5_OUTER_DEADLINE'])
        if not math.isfinite(deadline) or deadline<=time.monotonic():raise TimeoutError('Outer deadline at owner entry')
        signal.setitimer(signal.ITIMER_REAL,max(.001,deadline-time.monotonic()))
        os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
        resource.setrlimit(resource.RLIMIT_AS,(67108864,536870912))
        raise SystemExit(execute(a.freeze,a.freeze_sha256,a.review,a.review_sha256))
