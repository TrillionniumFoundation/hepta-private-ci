"""One fixed train-only qualification; no optimizer or training update is run."""
import datetime
import json
import time
import traceback
import torch
from estimators import sample_pair, streams
from experiment_io import (PLAN, SEEDS, dump, manifest, model_class, new_output, options,
                           read_training, runtime, state_identity, verify)
from path_math import Work, require
from qualification_baselines import baseline_checks
from qualification_gradients import check_gradients, finite_differences
from qualification_paths import Checks, compare_path, prepare_seed, replay_sampler
from selected_paths import draft, rollout
from training_state import failure_evidence, parameter_evidence, rng_states, snapshot


def one_seed(args, data, seed, cls, checks, record):
    bundle, generators, greedy_generator = None, (), None
    try:
        bundle = prepare_seed(args, data, seed, cls, checks)
        snapshot(args.output, f'forced_{seed}', dict(path=bundle['path'], forced=bundle['forced'],
            metadata=bundle['metadata'], scored=bundle['scored'], work_calls=bundle['work'].calls,
            work_attempts=bundle['work'].attempts, selected_before=bundle['before'],
            independent_reference_before=bundle['reference_before']))
        record['forced_paths'] += len(bundle['path']['token'])
        leaves = compare_path(bundle, bundle['path'], bundle['metadata']['input_row'], checks, f'{seed}/forced')
        checks.numeric(f'{seed}/forced_leaf_order', leaves, bundle['metadata']['leaf'])
        checks.numeric(f'{seed}/forced_route_order', bundle['path']['route'], bundle['metadata']['route'])
        gradients = check_gradients(args, bundle, checks)
        differences = finite_differences(bundle, gradients['reference_gradients'], checks)
        record['finite_difference_comparisons'] += differences['comparisons']
        generators = streams(seed)
        initial_rng = rng_states(generators)
        with torch.no_grad():
            pair = sample_pair(bundle['model'], bundle['x'], generators)
        snapshot(args.output, f'sampled_pi_{seed}', dict(paths=pair['paths'], initial_rng=initial_rng,
            final_rng=rng_states(generators), work_calls=pair['work'].calls, work_attempts=pair['work'].attempts,
            actual_training_forward_macs=pair['actual_training_forward_macs'],
            logical_inference_macs=pair['logical_inference_macs']))
        record['sampled_pi_paths'] += sum(len(path['token']) for path in pair['paths'])
        replays, rows = [], torch.arange(len(bundle['x']), dtype=torch.int64)
        for i, path in enumerate(pair['paths']):
            compare_path(bundle, path, rows, checks, f'{seed}/sample{i}')
            replays.append(replay_sampler(path, checks, f'{seed}/sample{i}'))
        greedy_generator = torch.Generator(device='cpu').manual_seed(seed+PLAN['greedy_seed_offset'])
        work = Work(bundle['model'])
        with torch.no_grad():
            shared = draft(bundle['model'], bundle['x'], work)
            greedy = rollout(bundle['model'], shared, work, generator=greedy_generator, mode='greedy')
        snapshot(args.output, f'greedy_{seed}', dict(path=greedy, work_calls=work.calls, work_attempts=work.attempts))
        record['greedy_paths'] += len(greedy['token'])
        compare_path(bundle, greedy, rows, checks, f'{seed}/greedy')
        checks.condition(f'{seed}/actual_greedy_support', greedy['agrees_with_greedy'].all())
        replays.append(replay_sampler(greedy, checks, f'{seed}/greedy'))
        checks.condition(f'{seed}/all_model_states_unchanged', state_identity(bundle['model']) == bundle['before']
                         and state_identity(bundle['reference']) == bundle['reference_before'])
        return dict(seed=seed, forced_paths=len(bundle['path']['token']), finite_differences=differences,
            replays=replays, forced_forward_macs=bundle['work'].macs,
            sampled_pi_forward_macs=pair['work'].macs, greedy_forward_macs=work.macs,
            canonical_diagnostic_forward_macs=gradients['diagnostic_forward_macs'],
            canonical_work_calls=gradients['canonical_work_calls'],
            component_unused=gradients['component_unused'], optimizer_updates=0)
    except BaseException as error:
        evidence = dict(seed=seed, failure=failure_evidence(error), current_rng=rng_states(generators),
                        greedy_rng=None if greedy_generator is None else greedy_generator.get_state())
        if bundle is not None:
            evidence.update(selected=parameter_evidence(bundle['model']),
                            reference=parameter_evidence(bundle['reference']))
        snapshot(args.output, f'FAILED_SEED_{seed}', evidence)
        raise


def main():
    args = options(__doc__).parse_args()
    new_output(args)
    started, code = time.monotonic(), 1
    record = dict(schema='hepta.selected-trajectory-training.qualification.v1', plan=PLAN,
        publication=args.publication, completed_seeds=[], attempted_seeds=[], forced_paths=0,
        sampled_pi_paths=0, greedy_paths=0, finite_difference_comparisons=0, optimizer_updates=0,
        count_scope='completed and recorded operations; first partial failure remains in evidence',
        evaluation_inputs_read=False, evaluation_targets_read=False, automatic_retry=False,
        started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), seeds={})
    checks = None
    try:
        record['identity_before'] = verify(args)
        record['runtime'] = runtime(args.runtime_prefix)
        data, cls = read_training(args.inputs), model_class(args.reference_model)
        dump(args.output/'START.json', record)
        with (args.output/'checks.jsonl').open('x', encoding='utf-8') as journal:
            checks = Checks(journal, args.output)
            record['baseline_checks'] = baseline_checks(checks)
            for seed in SEEDS:
                require(time.monotonic()-started < PLAN['qualification_wait_seconds'], 'Qualification wait budget reached')
                record['attempted_seeds'].append(seed)
                record['seeds'][str(seed)] = one_seed(args, data, seed, cls, checks, record)
                record['completed_seeds'].append(seed)
                print(json.dumps(dict(seed=seed, qualification_completed=True, comparisons=checks.count)), flush=True)
            checks.condition('all_declared_work_completed', record['forced_paths'] == PLAN['forced_qualification_paths']
                and record['sampled_pi_paths'] == PLAN['sampled_pi_qualification_paths']
                and record['greedy_paths'] == PLAN['greedy_qualification_paths']
                and record['finite_difference_comparisons'] == 216)
        code = 0
    except BaseException as error:
        record['failure'] = traceback.format_exc()
        print(record['failure'], flush=True)
        try:
            snapshot(args.output, 'FAILED_QUALIFICATION', failure_evidence(error))
        except BaseException:
            record['failure_evidence_error'] = traceback.format_exc()
    try:
        record['identity_after'] = verify(args)
        require(record['identity_after'] == record['identity_before'], 'Source or input changed during qualification')
    except BaseException:
        code = 1
        record['identity_failure'] = traceback.format_exc()
    record.update(passed=code == 0, exit_code=code, checks=0 if checks is None else checks.count,
        elapsed_seconds=time.monotonic()-started, ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        actual_os_exit_must_be_recorded_by_external_waiter=True,
        parameter_restore_asserted_for_completed_seeds=list(record['completed_seeds']))
    dump(args.output/'RESULT.json', record)
    manifest(args.output)
    print(json.dumps(dict(passed=code == 0, exit_code=code, completed_seeds=record['completed_seeds'],
                         optimizer_updates=0, checks=record['checks'])), flush=True)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
