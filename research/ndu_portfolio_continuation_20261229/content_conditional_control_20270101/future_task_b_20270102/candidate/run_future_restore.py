"""Fresh-process active restore and closed-outbox authentication; no future inputs."""
import argparse
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from future_run_common import (Effects, add_paths, identity, imported_closure, impose,
    numerical_environment, read, require, resources, snapshot, write)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--freeze-sha256', required=True)
    p.add_argument('--stage-result', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    args = p.parse_args()
    output, stage_path = args.output.resolve(), args.stage_result.resolve(strict=True)
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    impose(180)
    began, deadline = time.perf_counter(), time.monotonic()+900
    signal.signal(signal.SIGALRM, lambda signum, frame: (_ for _ in ()).throw(
        TimeoutError('fixed separate cold readback deadline')))
    signal.alarm(900)
    result = dict(schema='hepta.future-collection-cold-authentication.v1', passed=False,
        source_generation=args.freeze_sha256, neural_calls=0, raw_returns=0,
        future_values_read=False, process_id=os.getpid(), entries=[], automatic_retry=False,
        configured_cpu_seconds=180, configured_wall_seconds=900)
    before, bank, pool, meter = None, None, None, None
    effects = Effects(output)
    try:
        before = snapshot(HERE, args.freeze_sha256)
        write(output/'SOURCE_INPUT_BEFORE.json', before)
        result['resources_before'] = resources()
        raw_stage = read(stage_path)
        stage = json.loads(raw_stage)
        require(stage['schema'] == 'hepta.future-owner-collection-stage.v1' and stage['passed'] is True
            and stage['complete'] is True and stage['source_generation'] == args.freeze_sha256
            and stage['process_id'] != os.getpid(), 'completed original stage in a distinct process')
        require(stage['phase'] in ('qualification', 'train_remainder'), 'declared actual stage')
        result['qualification_result'] = identity(raw_stage)
        sys.addaudithook(effects.audit)
        torch, environment = numerical_environment(HERE)
        repo = add_paths(HERE)
        from shared_capture_conditional_data_v1.policy_inputs import PolicyInputs
        from shared_capture_conditional_data_v1.capture_registry import ModelPool
        from video_forward_owner_v1.forward_meter import ForwardMeter
        from future_outbox_readback import authenticate_one
        from future_resume_control import resume_control
        from run_future_collect import PAST_MANIFEST, OLD_PREPARATION, MODEL
        bank = PolicyInputs(HERE/'inputs/policy', PAST_MANIFEST, OLD_PREPARATION)
        rng = torch.get_rng_state().clone()
        load_started = time.perf_counter()
        pool = ModelPool(repo, bank)
        result['model_load_seconds'] = time.perf_counter()-load_started
        require(pool.generation == MODEL, 'same original family in a fresh process')
        meter = ForwardMeter(pool.models)
        if stage['phase'] == 'qualification':
            control = resume_control(pool, bank, stage_path.parent/'COLD_CONTROL',
                output/'RESUMED_CONTROL', args.freeze_sha256, deadline)
            result['cold_control'] = dict(passed=control['passed'],
                receipt=identity(read(output/'RESUMED_CONTROL/RESULT.json')),
                additional_owner_operations=12, neural_calls=0, raw_returns=0)
        for index, row in enumerate(stage['completed']):
            require(time.monotonic() < deadline, 'remaining readback deadline')
            directory = stage_path.parent/row['directory']
            require(directory.parent == stage_path.parent and directory.is_dir(), 'original contained trajectory')
            receipt = authenticate_one(directory, row['capture_result'], args.freeze_sha256)
            name = str(index).zfill(2)+'-OWNER_OUTBOX.json'
            result['entries'].append(dict(directory=row['directory'], request_id=row['request_id'],
                plan=row['plan'], receipt_file=name, receipt=write(output/name, receipt)))
        require(len(result['entries']) == len(stage['completed']) and not bank.read_log and
            all(r['neural_calls'] == 0 for r in meter.rows.values()) and
            torch.equal(rng, torch.get_rng_state()) and effects.forbidden_attempts == 0,
            'all authentic outboxes with zero new model/root/raw calls')
        pool.verify_unchanged()
        require(read(stage_path) == raw_stage, 'original stage seal unchanged')
        result.update(passed=True, complete=True, imported_closure=imported_closure(HERE, before),
            actual_meter=meter.rows, stage=stage['phase'], checkpoint_loads=2)
    except BaseException as error:
        result.update(passed=False, complete=False, error_type=type(error).__name__,
            error=str(error), traceback=traceback.format_exc(limit=12), failed_partial_work_unknown=True)
    finally:
        signal.alarm(0)
        if meter is not None:
            meter.close()
        try:
            if before is not None:
                after = snapshot(HERE, args.freeze_sha256)
                require(after == before, 'source and prepared input unchanged')
                write(output/'SOURCE_INPUT_AFTER.json', after)
            result['resources_after'] = resources()
        except BaseException as error:
            result.update(passed=False, complete=False, final_verification_error=repr(error))
        cpu = resource.getrusage(resource.RUSAGE_SELF)
        result.update(elapsed_seconds=time.perf_counter()-began,
            process_cpu_seconds=cpu.ru_utime+cpu.ru_stime, forbidden_effect_attempts=effects.forbidden_attempts)
        write(output/'RESULT.json', result)
    print(json.dumps({k:result.get(k) for k in ('passed', 'stage', 'error_type', 'error', 'elapsed_seconds')}))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
