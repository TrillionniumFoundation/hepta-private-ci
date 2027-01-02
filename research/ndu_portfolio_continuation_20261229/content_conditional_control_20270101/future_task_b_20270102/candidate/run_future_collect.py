"""One frozen real-owner collection stage; terminal future data is never opened."""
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

MODEL = '9ca5f25ae07903ac56b2abc21ddf5379cad21f6619de69f9aaf86a6b8279d12e'
PAST_MANIFEST = '6b8d30c02d3b8ad80f307cb9ca59364d4b2a7903cf06f3dead9a08120eee0a5c'
OLD_PREPARATION = '248ef289ae44395f31eb1bc013a990169437b67501fc3d6d164bc37d113edc1d'
PLANS = ('learned_learned_video4', 'persistence_persistence_video4')


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--freeze-sha256', required=True)
    p.add_argument('--phase', choices=('qualification', 'train_remainder'), required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--prior-qualification')
    p.add_argument('--prior-cold-restore')
    args = p.parse_args()
    output = args.output.resolve()
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    seconds = 180 if args.phase == 'qualification' else 540
    wall_seconds = 900 if args.phase == 'qualification' else 3600
    impose(seconds)
    deadline = time.monotonic()+wall_seconds
    began = time.perf_counter()
    signal.signal(signal.SIGALRM, lambda signum, frame: (_ for _ in ()).throw(
        TimeoutError('fixed active Task B collection deadline')))
    signal.alarm(wall_seconds)
    report = dict(schema='hepta.future-owner-collection-stage.v1', phase=args.phase,
        source_generation=args.freeze_sha256, passed=False, complete=False, completed=[],
        model_training_updates=0, native_calls=0, future_values_read=False,
        optimality_claim=False, automatic_retry=False, process_id=os.getpid(),
        configured_cpu_seconds=seconds, configured_wall_seconds=wall_seconds)
    effects, before, bank, pool, live = Effects(output), None, None, None, dict(stage='source')
    try:
        before = snapshot(HERE, args.freeze_sha256)
        write(output/'SOURCE_INPUT_BEFORE.json', before)
        report['resources_before'] = resources()
        context = json.loads(read(HERE/'inputs/CONTEXT.json'))
        require(context['schema'] == 'hepta.future-training-past-context.v1' and
            context['validated_captures'] == context['last_frame_digest_calls'] == 21 and
            context['future_bytes_read'] == 0 and context['same_source_before_after'] is True,
            'exact previously completed past context preparation')
        records = context['records']
        require(len(records) == 21, 'all fixed original train captures')
        if args.phase == 'qualification':
            require(args.prior_qualification is None and args.prior_cold_restore is None,
                    'first unique collection stage')
            selected = records[:1]
        else:
            require(args.prior_qualification and args.prior_cold_restore, 'both actual qualification gates')
            prior = json.loads(read(Path(args.prior_qualification)))
            cold = json.loads(read(Path(args.prior_cold_restore)))
            require(prior['passed'] is True and prior['complete'] is True and
                prior['phase'] == 'qualification' and prior['source_generation'] == args.freeze_sha256 and
                len(prior['completed']) == 2 and prior['failure_control']['passed'] is True and
                cold['passed'] is True and cold['source_generation'] == args.freeze_sha256 and
                cold['qualification_result'] == identity(read(Path(args.prior_qualification))) and
                cold['neural_calls'] == 0 and cold['raw_returns'] == 0,
                'same frozen successful pair, charged failure, and separate cold process')
            report['prior_qualification'] = identity(read(Path(args.prior_qualification)))
            report['prior_cold_restore'] = identity(read(Path(args.prior_cold_restore)))
            selected = records[1:]
        sys.addaudithook(effects.audit)
        live['stage'] = 'environment_import'
        torch, environment = numerical_environment(HERE)
        report['environment_binding'] = identity(read(HERE/'inputs/ENVIRONMENT_BINDING.json'))
        repo = add_paths(HERE)
        from shared_capture_conditional_data_v1.policy_inputs import PolicyInputs
        from shared_capture_conditional_data_v1.capture_registry import ModelPool
        from shared_future_portfolio_v1.future_collect_one import collect_one
        from shared_future_portfolio_v1.future_catalog import AXES
        from future_collection_failure_control import failure_control
        from future_cold_control import prepare_control
        live['stage'] = 'load_original_models'
        bank = PolicyInputs(HERE/'inputs/policy', PAST_MANIFEST, OLD_PREPARATION)
        rng = torch.get_rng_state().clone()
        load_started = time.perf_counter()
        pool = ModelPool(repo, bank)
        report['model_load_seconds'] = time.perf_counter()-load_started
        require(pool.generation == MODEL, 'unchanged original two-decoder family')
        for index, row in enumerate(records):
            request = bank.request(row['request_id'])
            require(request['split'] == 'train' and request['capture_index'] == index and
                request['past_sha256'] == row['past_sha256'] and request['capture_id'] == row['capture_id']
                and row['observed_frame'] == 3, 'context bound to exact original ordered train request')
        for row in selected:
            for plan in PLANS:
                require(time.monotonic() < deadline, 'remaining collection wall budget')
                name = row['capture_id']+'--'+plan
                live = dict(stage='collect', completed=len(report['completed']))
                result = collect_one(pool, bank, row['request_id'], output/name, deadline,
                    args.freeze_sha256, row['last_frame_tensor_digest'], plan, live)
                report['completed'].append(dict(directory=name, request_id=row['request_id'],
                    plan=plan, capture_result=identity(read(output/name/'CAPTURE_RESULT.json')),
                    physical=result['physical'], logical_output_bytes=result['logical_output_bytes'],
                    owner_operations=result['owner_operations'], output=result['output'], trace=result['trace']))
                write(output/('PROGRESS_'+str(len(report['completed'])).zfill(2)+'.json'),
                    dict(completed=list(report['completed'])))
        if args.phase == 'qualification':
            live['stage'] = 'paid_bad_raw_control'
            control = failure_control(pool, bank, records[0], output/'BAD_RAW_CONTROL',
                                      deadline, args.freeze_sha256)
            report['failure_control'] = dict(passed=control['passed'],
                result=identity(read(output/'BAD_RAW_CONTROL/RESULT.json')),
                owner_operations=control['owner_operations'], neural_calls=0,
                synthetic_fault_is_not_a_training_atom=True)
            live['stage'] = 'active_cold_checkpoint_control'
            checkpoint = prepare_control(pool, bank, records[0], output/'COLD_CONTROL',
                                         deadline, args.freeze_sha256)
            report['cold_control'] = dict(passed=checkpoint['passed'],
                checkpoint=identity(read(output/'COLD_CONTROL/CHECKPOINT.json')),
                owner_checkpoint=checkpoint['owner_checkpoint'], owner_operations=8,
                logical_output_bytes=15424, neural_calls=0, training_atom=False)
        n = len(selected)
        totals = {axis:sum(r['physical'][axis] for r in report['completed']) for axis in AXES[:3]}
        require(len(report['completed']) == 2*n and totals == dict(
            dense_macs=2506240*n, neural_calls=10*n, events=476*n) and
            sum(r['logical_output_bytes'] for r in report['completed']) == 2*52288*n and
            sum(r['owner_operations'] for r in report['completed']) == 44*n,
            'independent complete collection totals')
        pool.verify_unchanged()
        require(torch.equal(rng, torch.get_rng_state()), 'original global RNG unchanged')
        require(effects.forbidden_attempts == 0, 'no future, process, or network access attempted')
        report.update(passed=True, complete=True, physical=totals, full_pairs=n,
            logical_output_bytes=2*52288*n, training_row_owner_operations=44*n,
            model_family_generation=pool.generation, parameter_digests=pool.parameter_digests(),
            checkpoint_loads=2, no_backprop_or_model_training=True,
            imported_frozen_closure=imported_closure(HERE, before))
        report['all_stage_owner_operations'] = 44*n+(13 if args.phase == 'qualification' else 0)
        report['control_logical_output_bytes'] = 15424 if args.phase == 'qualification' else 0
    except BaseException as error:
        report.update(passed=False, complete=False, stage=live.get('stage'),
            error_type=type(error).__name__, error=str(error)[:1024],
            traceback=traceback.format_exc(limit=12), failed_partial_work_unknown=True)
    finally:
        signal.alarm(0)
        try:
            if before is not None:
                after = snapshot(HERE, args.freeze_sha256)
                require(after == before, 'all source and prepared inputs unchanged')
                write(output/'SOURCE_INPUT_AFTER.json', after)
                report['source_and_inputs_unchanged'] = True
            if bank is not None:
                report['actual_past_read_log'] = bank.read_log
                report['actual_feature_verifications'] = bank.feature_verifications
                report['feature_verification_seconds'] = bank.feature_verification_seconds
            report['resources_after'] = resources()
        except BaseException as error:
            report.update(passed=False, complete=False, final_verification_error=repr(error))
        cpu = resource.getrusage(resource.RUSAGE_SELF)
        report.update(elapsed_seconds=time.perf_counter()-began,
            process_cpu_seconds=cpu.ru_utime+cpu.ru_stime, maximum_rss_kib=cpu.ru_maxrss,
            forbidden_effect_attempts=effects.forbidden_attempts)
        write(output/'RESULT.json', report)
    print(json.dumps({k:report.get(k) for k in ('passed', 'phase', 'full_pairs', 'physical', 'stage',
                                             'error_type', 'error', 'elapsed_seconds')}))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
