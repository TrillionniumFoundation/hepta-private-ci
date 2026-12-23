"""One fixed local compatibility qualification; source closure precedes Torch imports."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback

PLAN = dict(pairs=18, forced_pairs=16, saved_pairs=2, tensors_per_pair=22,
            gradient_comparisons=396, selected_paths_both_variants=768,
            profile='midpoint_q_integrand', risk_aversion=5, draws=4,
            forced_indices=[357, 8], forced_states=['initial_8207', 'final_8207'],
            saved_replays=[[7103, 1, 'initial_7103'], [8207, 421, 'matched_8207']],
            atol=2e-9, rtol=2e-7, optimizer_updates=0, complete_tree_calls=0,
            maximum_forward_macs_including_critic=12595200, backward_macs=None)
SOURCE_NAMES = ('model.py', 'path_math.py', 'selected_paths.py', 'coupled_uniforms.py',
                'conditional_credit.py', 'proposal_masses.py', 'selected_risk.py', 'selected_state.py',
                'torch_objective.py', 'conditional_credit_shared.py', 'shared_fixtures.py',
                'shared_comparison.py', 'run_shared_qualification.py', 'DESIGN_AND_QUALIFICATION_ZH.md',
                'SHARED_COUNTERFACTUAL_ZH.md', 'QUALIFICATION_PROTOCOL_ZH.md')
INPUT_NAMES = ('data.npz', 'generator.npz', 'actor.npz', 'initial_8207.npz', 'initial_7103.npz',
               'step600_8207.npz', 'step600_8207_global_rng.npz', 'matched_8207.npz',
               'matched_8207_global_rng.npz', 'draws_7103.jsonl.gz', 'draws_8207.jsonl.gz')


def identity(path):
    if not path.is_file() or path.is_symlink():
        raise ValueError('Expected ordinary file: '+str(path))
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            digest.update(block)
    return dict(bytes=path.stat().st_size, sha256=digest.hexdigest())


def write(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write('\n')


def verify(root):
    if (not sys.flags.isolated or not sys.dont_write_bytecode or sys.flags.optimize
            or Path(__file__).resolve() != root/'run_shared_qualification.py'):
        raise ValueError('Required isolated -B nonoptimized exact entry')
    frozen = json.loads((root/'SOURCE_FREEZE.json').read_bytes())
    if (frozen['schema'] != 'hepta.ndu.image-shared.freeze.v1' or frozen['plan'] != PLAN
            or set(frozen['sources']) != set(SOURCE_NAMES) or set(frozen['inputs']) != set(INPUT_NAMES)):
        raise ValueError('Frozen scope differs')
    expected = {**frozen['sources'], **frozen['inputs']}
    if set(p.name for p in root.iterdir()) != set(expected)|{'SOURCE_FREEZE.json'}:
        raise ValueError('Nonclosed source/input directory')
    actual = {name: identity(root/name) for name in expected}
    if actual != expected:
        raise ValueError('Frozen bytes differ')
    return dict(files=actual, freeze=identity(root/'SOURCE_FREEZE.json'))


def run(root, output):
    import numpy as np
    import torch
    from shared_comparison import Evidence, compare_pair, reference, candidate, variant
    from shared_fixtures import LAYOUTS, SAVED_CASES, assets, saved_record
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    data, generator, actor = assets(root)
    cases = [dict(name=state+'__'+layout, state=state, layout=layout, indices=PLAN['forced_indices'])
             for state in PLAN['forced_states'] for layout in LAYOUTS]
    for state, seed, step in SAVED_CASES:
        record = saved_record(root, seed, step)
        cases.append(dict(name=str(seed)+'__step'+str(step), state=state, seed=seed, step=step,
                          indices=record['indices'], record=record))
    if len(cases) != PLAN['pairs']:
        raise AssertionError('Case inventory differs')
    (output/'cases').mkdir()
    summaries, gradient_count, paths, total_macs, checks = [], 0, 0, 0, 0
    for index, case in enumerate(cases):
        evidence, traces, results, record, completed = Evidence(), {}, {}, {}, False
        started, cpu = time.perf_counter_ns(), time.process_time_ns()
        try:
            for name, implementation in (('reference', reference), ('shared', candidate)):
                traces[name] = {}
                results[name] = variant(root, case, data, generator, actor, implementation, evidence, traces[name])
                record[name] = evidence.capture(name, results[name])
            costs = compare_pair(results['reference'], results['shared'], evidence)
            gradient_rows = [r for r in evidence.comparisons if r['kind'] == 'gradient']
            evidence.check(len(gradient_rows) == 22, 'Complete parameter comparison inventory')
            gradient_count += len(gradient_rows)
            paths += len(case['indices'])*4*2
            actual_cost = sum(sum(x['costs'][k] for k in ('selected_macs', 'cf_macs', 'critic_macs')) for x in results.values())
            total_macs += actual_cost
            summaries.append(dict(name=case['name'], costs=costs, actual_forward_macs_both_variants=actual_cost,
                                  gradients=gradient_rows, bit_differences=evidence.bit_differences))
            completed = True
        except BaseException as error:
            record['failure'] = dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc())
            for name, trace in traces.items():
                kept = {k: v for k, v in trace.items() if k not in ('work', 'sampling_live')}
                if 'work' in trace:
                    kept['work'] = dict(calls=trace['work'].calls, attempts=trace['work'].attempts)
                if 'sampling_live' in trace:
                    kept['sampling_at_failure'] = trace['sampling_live'].get_state()
                record[name+'_partial'] = evidence.capture(name+'_partial', kept)
            raise
        finally:
            record.update(case={k: v for k, v in case.items() if k != 'record'}, passed=completed,
                          checks=evidence.checks, comparisons=evidence.comparisons,
                          bit_differences=evidence.bit_differences, wall_ns=time.perf_counter_ns()-started,
                          cpu_ns=time.process_time_ns()-cpu)
            stem = output/'cases'/(str(index).zfill(2)+'_'+case['name'])
            with stem.with_suffix('.npz').open('xb') as stream:
                np.savez_compressed(stream, **evidence.arrays)
            write(stem.with_suffix('.json'), record)
            checks += evidence.checks
    if gradient_count != 396 or paths != 768 or total_macs > PLAN['maximum_forward_macs_including_critic']:
        raise AssertionError('Final bounded inventory differs')
    return dict(pairs=len(summaries), gradient_comparisons=gradient_count, selected_paths=paths, checks=checks,
                actual_forward_macs_including_critic=total_macs, backward_macs=None, optimizer_updates=0,
                full_tree_calls=0, cases=summaries, versions=dict(python=sys.version, torch=torch.__version__,
                                                               numpy=np.__version__), threads=torch.get_num_threads())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    root, output = Path(__file__).resolve().parent, args.output.resolve()
    if root == output or root in output.parents:
        raise ValueError('Output must be independent of frozen inputs')
    output.mkdir(parents=True, exist_ok=False)
    result, before = dict(passed=False, plan=PLAN), None
    started = time.perf_counter_ns()
    try:
        before = verify(root)
        write(output/'IDENTITY_BEFORE.json', before)
        result.update(run(root, output), passed=True)
    except BaseException:
        result['failure'] = traceback.format_exc()
        write(output/'FAILED.json', dict(traceback=result['failure']))
    try:
        after = verify(root)
        write(output/'IDENTITY_AFTER.json', after)
        if before != after:
            raise AssertionError('Source/input bytes changed')
    except BaseException:
        result.update(passed=False, identity_failure=traceback.format_exc())
    result['elapsed_ns'] = time.perf_counter_ns()-started
    write(output/'RESULT.json', result)
    write(output/'MANIFEST.json', {str(p.relative_to(output)): identity(p) for p in sorted(output.rglob('*')) if p.is_file()})
    print(json.dumps(dict(passed=result['passed'], pairs=result.get('pairs'), gradients=result.get('gradient_comparisons'))))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
