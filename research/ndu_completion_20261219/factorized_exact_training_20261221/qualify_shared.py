"""One fixed shared-law qualification; scientific imports follow the byte gate."""
import datetime
import json
from pathlib import Path
import sys
import time
import traceback
from shared_identity import HERE, PLAN, capture, dump, identity, import_origins, options, require


def main():
    args = options()
    started, code, checks, snapshot = time.monotonic(), 1, None, None
    record = dict(schema='hepta.factorized-exact-training.qualification.v1', plan=PLAN,
        publication=args.publication, attempted_seeds=[], completed_seeds=[], seeds={},
        gradient_tensor_comparisons=0, difference_comparisons=0, perturbed_forwards=0,
        anchor_forwards=0, actual_forward_macs=0, optimizer_updates=0, categorical_draws=0,
        validation_or_test_arrays_opened=False, automatic_retry=False,
        counts_scope='completed recorded seed blocks; first partial block retained in failure evidence',
        started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    bundle = None
    try:
        record['identity_before'] = capture(args)
        require(Path(__file__).resolve() == HERE/'qualify_shared.py', 'Wrong actual qualification driver')
        record['driver_identity'] = identity(Path(__file__).resolve())
        require(record['driver_identity'] == record['identity_before']['sources']['qualify_shared.py'],
                'Launched qualification driver differs from the frozen source')
        sys.path.insert(0, str(args.helpers.resolve()))
        import experiment_io as io
        import shared_qualification as qualification
        import shared_gradients as derivatives
        from complete_diagnostics import complete
        from shared_objective import shared_complete
        from qualification_paths import Checks
        from training_state import parameter_evidence, snapshot
        record['import_origins'] = import_origins(args)
        require(record['identity_before'] == capture(args), 'Identity changed during imports')
        record['runtime'] = io.runtime(args.runtime_prefix)
        cls, data = io.model_class(args.reference_model), io.read_training(args.inputs)
        dump(args.output/'START.json', record)
        with (args.output/'checks.jsonl').open('x', encoding='utf-8') as journal:
            checks = Checks(journal, args.output)
            for seed in PLAN['seeds']:
                require(time.monotonic()-started < PLAN['qualification_wait_seconds'], 'Qualification wait reached')
                record['attempted_seeds'].append(seed)
                bundle = qualification.prepare(args, data, seed, cls, checks, complete, shared_complete)
                snapshot(args.output, f'anchor_{seed}', dict(before=bundle['before'], values=bundle['values']))
                gradient = derivatives.gradient_comparisons(bundle, checks, args.output)
                # No retained graph is differentiated after the following copy_ operations.
                differences = derivatives.finite_differences(bundle, gradient['candidate_gradients'],
                                                              checks, args.output, shared_complete)
                after = {name: io.state_identity(model) for name, model in bundle['models'].items()}
                checks.condition(f'{seed}/all_states_unchanged', after == bundle['before'])
                anchor_work = {name: sum(row['macs'] for row in value['work_calls'])
                               for name, value in bundle['values'].items()}
                result = dict(seed=seed, states_before=bundle['before'], states_after=after,
                    gradient_tensor_comparisons=gradient['comparisons'], gradient_seconds=gradient['seconds'],
                    differences=differences, anchor_forward_macs=anchor_work, optimizer_updates=0,
                    categorical_draws=0, three_independent_graphs=True)
                dump(args.output/f'seed_{seed}.json', result)
                record['seeds'][str(seed)] = dict(artifact=identity(args.output/f'seed_{seed}.json'),
                    gradient_tensor_comparisons=gradient['comparisons'],
                    difference_comparisons=differences['comparisons'], perturbed_forwards=differences['forwards'],
                    forward_macs=sum(anchor_work.values())+differences['forward_macs'])
                record['gradient_tensor_comparisons'] += gradient['comparisons']
                record['difference_comparisons'] += differences['comparisons']
                record['perturbed_forwards'] += differences['forwards']
                record['anchor_forwards'] += 3
                record['actual_forward_macs'] += sum(anchor_work.values())+differences['forward_macs']
                record['completed_seeds'].append(seed)
                print(json.dumps(dict(seed=seed, completed=True, checks=checks.count)), flush=True)
                bundle = None
            checks.condition('declared_work_completed', all(record[k] == PLAN[k] for k in
                ('gradient_tensor_comparisons', 'difference_comparisons', 'perturbed_forwards', 'anchor_forwards'))
                and record['actual_forward_macs'] == PLAN['forward_macs'])
        code = 0
    except BaseException as error:
        record['failure'] = traceback.format_exc()
        print(record['failure'], flush=True)
        if snapshot is not None:
            try:
                evidence = {key: getattr(error, key) for key in
                    ('evidence', 'complete_diagnostic_evidence', 'shared_complete_evidence', 'shared_dense_work',
                     'shared_prepare_evidence', 'shared_gradient_evidence', 'shared_difference_evidence')
                    if hasattr(error, key)}
                if bundle is not None:
                    evidence['models'] = {name: parameter_evidence(model) for name, model in bundle['models'].items()}
                snapshot(args.output, 'FAILED_QUALIFICATION', evidence)
            except BaseException:
                record['failure_evidence_error'] = traceback.format_exc()
    try:
        record['identity_after'] = capture(args)
        require(record['identity_before'] == record['identity_after'], 'Source or input identity changed')
        record['final_import_origins'] = import_origins(args)
        require(record['final_import_origins'] == record['import_origins'], 'Imported module origin changed')
    except BaseException:
        code = 1
        record['identity_failure'] = traceback.format_exc()
    record.update(passed=code == 0, exit_code=code, checks=0 if checks is None else checks.count,
        elapsed_seconds=time.monotonic()-started, ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        actual_os_exit_must_be_recorded_by_external_waiter=True,
        backward_macs=None, parameter_restoration_checked_for=list(record['completed_seeds']))
    dump(args.output/'RESULT.json', record)
    files = {p.relative_to(args.output).as_posix(): identity(p) for p in sorted(args.output.rglob('*')) if p.is_file()}
    dump(args.output/'MANIFEST.json', files)
    print(json.dumps(dict(passed=code == 0, exit_code=code, completed_seeds=record['completed_seeds'],
                          optimizer_updates=0, checks=record['checks'])), flush=True)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
