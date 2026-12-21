"""One six-fit paired full-tree study; never run before final freeze/authorization."""
import datetime
import json
import os
from pathlib import Path
import sys
import time
import traceback
from paired_contract import HERE, PLAN, bind, identity, load_runtime, options, require, require_origins


def resource_metadata():
    # Bounded host metadata, never process enumeration or control of other tasks.
    memory = {}
    for line in Path('/proc/meminfo').read_text().splitlines():
        key, _, value = line.partition(':')
        if key in ('MemTotal', 'MemAvailable', 'SwapTotal', 'SwapFree'):
            memory[key] = value.strip()
    return dict(memory=memory, load_average=list(os.getloadavg()),
        own_affinity=sorted(os.sched_getaffinity(0)), own_nice=os.getpriority(os.PRIO_PROCESS, 0),
        shared_host_not_claimed_isolated=True)


def main():
    args = options(); begin = time.monotonic(), time.process_time(); code = 1
    record = dict(schema='hepta.factorized-paired-training.result.v1', publication=args.publication,
        source_freeze_sha256=args.freeze_sha256, plan=PLAN, attempted=[], completed=[], runs={},
        no_validation_or_test_opened=True, categorical_draws=0, automatic_retry=False,
        checkpoint_selection='fixed update 600 for every implementation and seed',
        started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    dump = None
    try:
        record['identity_before'] = bind(args)
        io, cls, record['runtime'] = load_runtime(args)
        import numpy as np
        from paired_fit import fit
        from paired_state import dump, npz, row
        from compare_saved import compare
        for name in ('paired_fit', 'paired_state', 'compare_saved'):
            require(Path(sys.modules[name].__file__).resolve() == HERE/(name+'.py'), 'Unexpected own import: '+name)
        record['import_origins'] = require_origins(args)
        record['resources_before'] = resource_metadata()
        record['resource_overlap_note'] = 'Root must coordinate other task-owned CPU science before launch; metadata does not prove isolation.'
        data = io.read_training(args.inputs)
        deadline = begin[0]+PLAN['science_wait_seconds']
        batches = {}
        for seed in PLAN['seeds']:
            batches[seed] = np.random.default_rng(seed+PLAN['batch_seed_offset']).integers(1078, size=(600, 64))
            npz(args.output/f'{seed}_batches.npz', dict(indices=batches[seed], train_ids=data['id']))
        dump(args.output/'START.json', record)
        with (args.output/'events.jsonl').open('x') as events:
            for seed, implementation in PLAN['sequence']:
                require(time.monotonic() < deadline, 'Deadline before next fixed fit')
                key = f'{seed}_{implementation}'
                record['attempted'].append([seed, implementation])
                row(events, dict(event='fit_started', seed=seed, implementation=implementation))
                start = time.monotonic(), time.process_time()
                result = fit(args, seed, implementation, data, batches[seed], io, cls, deadline)
                result['actual_call_timing_including_fit_seal'] = dict(
                    wall_seconds=time.monotonic()-start[0], cpu_seconds=time.process_time()-start[1])
                require(result['info']['completed_updates'] == result['info']['optimizer_calls_returned'] == 600,
                        'Returned incomplete fit')
                record['runs'][key] = result
                record['completed'].append([seed, implementation])
                row(events, dict(event='fit_closed', seed=seed, implementation=implementation,
                    manifest=result['manifest'], actual_call_timing=result['actual_call_timing_including_fit_seal']))
                print(json.dumps(dict(seed=seed, implementation=implementation, updates=600,
                    final_training=result['info']['final_training'], timing=result['actual_call_timing_including_fit_seal'])), flush=True)
        require(record['completed'] == PLAN['sequence'], 'Incomplete six-fit execution')
        totals = {key: sum(x['info'][key] for x in record['runs'].values()) for key in
            ('completed_updates', 'optimizer_calls_returned', 'diagnostic_passes', 'diagnostic_batches',
             'training_forward_macs', 'diagnostic_forward_macs')}
        require(totals['completed_updates'] == totals['optimizer_calls_returned'] == PLAN['updates']
            and totals['diagnostic_passes'] == PLAN['diagnostic_passes']
            and totals['diagnostic_batches'] == PLAN['diagnostic_batches']
            and totals['training_forward_macs'] == PLAN['training_forward_macs']
            and totals['diagnostic_forward_macs'] == PLAN['diagnostic_forward_macs'], 'Actual scientific work budget differs')
        record['totals'] = totals
        start = time.monotonic(), time.process_time()
        record['paired_comparison'] = compare(args.output, record['runs'])
        record['posthoc_comparison_timing'] = dict(wall_seconds=time.monotonic()-start[0], cpu_seconds=time.process_time()-start[1])
        record['resources_after'] = resource_metadata()
        code = 0
    except BaseException:
        record['failure'] = traceback.format_exc()
        print(record['failure'], file=sys.stderr, flush=True)
    try:
        record['identity_after'] = bind(args)
        require(record['identity_before'] == record['identity_after'], 'Source/input/prior qualification changed')
        record['final_import_origins'] = require_origins(args)
        require(record['final_import_origins'] == record['import_origins'], 'Changed loaded helper origin')
    except BaseException:
        code = 1; record['identity_failure'] = traceback.format_exc()
    if dump is None:
        # Identity may fail before importing NumPy/Torch or any scientific helper.
        def dump(path, value):
            with path.open('x') as stream:
                json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
                stream.write('\n'); stream.flush(); os.fsync(stream.fileno())
    record.update(passed=code == 0, exit_code=code,
        completed_optimizer_updates=sum(x['info']['completed_updates'] for x in record['runs'].values()),
        partial_update_count_scope='closed fits only; first failing fit retains attempts, trajectories and FIRST_FAILURE',
        not_started=[x for x in PLAN['sequence'] if x not in record['attempted']],
        scientific_wall_before_final_seal=time.monotonic()-begin[0],
        scientific_cpu_before_final_seal=time.process_time()-begin[1],
        backward_macs=None, equivalence_and_timing_are_separate_from_execution_success=True,
        actual_os_exit_requires_external_wait=True,
        ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    start = time.monotonic(), time.process_time()
    files = {p.relative_to(args.output).as_posix(): identity(p) for p in sorted(args.output.rglob('*')) if p.is_file()}
    record['final_payload_hash_timing'] = dict(wall_seconds=time.monotonic()-start[0], cpu_seconds=time.process_time()-start[1])
    dump(args.output/'RESULT.json', record); files['RESULT.json'] = identity(args.output/'RESULT.json')
    dump(args.output/'MANIFEST.json', files)
    print(json.dumps(dict(passed=code == 0, exit_code=code, completed_fits=len(record['completed']),
                         updates=record['completed_optimizer_updates'])), flush=True)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
