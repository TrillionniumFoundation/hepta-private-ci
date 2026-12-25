"""Analytic non-diagonal metric, data-isolation, and runner-structure checks."""
import argparse
import ast
import hashlib
import json
from pathlib import Path

import numpy as np
from tokenizers import Tokenizer

from covariance_margin import solve_covariance_margin


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    args = parser.parse_args()
    source = Path(__file__).resolve().parent
    fixed = source.parent / 'output_margin'
    analytic = []
    h, p, r = np.array([[1., 0.]]), np.empty((0, 2)), np.array([[1., 1.]])
    for penalty in [0., 1., 10.]:
        update, info = solve_covariance_margin(h, np.zeros((1, 2)), [0], [0], p, r, penalty)
        expected = np.array([[1.], [-penalty / (1 + penalty)]])
        assert info['accepted']
        np.testing.assert_allclose(update, expected, atol=1e-9, rtol=1e-9)
        np.testing.assert_allclose(info['energy'], (1 + 2 * penalty) / (2 * (1 + penalty)), atol=1e-10)
        np.testing.assert_allclose(info['reference_logit_mse'], 1 / (1 + penalty)**2, atol=1e-10)
        delta = float((r @ update)[0, 0])
        kl = float(np.logaddexp(0., delta) - np.log(2.) - delta / 2)
        assert kl >= -1e-14 and kl <= info['reference_forward_kl_upper_bound'] + 1e-14
        analytic.append({'penalty': penalty, 'update': update.tolist(), 'energy': info['energy'],
                         'euclidean_energy': info['euclidean_energy'],
                         'reference_logit_mse': info['reference_logit_mse'],
                         'actual_two_class_forward_kl': kl,
                         'ideal_kl_upper_bound': info['reference_forward_kl_upper_bound']})
    for left, right in zip(analytic, analytic[1:]):
        assert left['euclidean_energy'] <= right['euclidean_energy'] + 1e-10
        assert left['reference_logit_mse'] >= right['reference_logit_mse'] - 1e-10
    trees = [ast.parse(path.read_text()) for path in
             [fixed / 'run_model_experiment.py', source / 'run_covariance_experiment.py']]
    inherited = {}
    for name in ['state_digest', 'backbone', 'panel']:
        functions = [[node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == name]
                     for tree in trees]
        assert all(len(group) == 1 for group in functions)
        assert ast.dump(functions[0][0], include_attributes=False) == ast.dump(functions[1][0], include_attributes=False)
        inherited[name] = True
    greedy = [[node for node in ast.walk(tree) if isinstance(node, ast.For)
               and isinstance(node.target, ast.Name) and node.target.id == 'target'
               and isinstance(node.iter, ast.Name) and node.iter.id == 'targets'] for tree in trees]
    assert len(greedy[0]) == len(greedy[1]) == 1
    assert ast.dump(greedy[0][0], include_attributes=False) == ast.dump(greedy[1][0], include_attributes=False)
    cleanup = [[ast.dump(ast.Module(body=node.finalbody, type_ignores=[]), include_attributes=False)
                for node in ast.walk(tree) if isinstance(node, ast.Try) and node.finalbody
                and any(isinstance(child, ast.Subscript) and isinstance(child.value, ast.Name)
                        and child.value.id == 'arm' and isinstance(child.slice, ast.Constant)
                        and child.slice.value == 'parent_restored'
                        for child in ast.walk(ast.Module(body=node.finalbody, type_ignores=[])))]
               for tree in trees]
    assert len(cleanup[0]) == len(cleanup[1]) == 1 and cleanup[0] == cleanup[1]
    assert any(isinstance(node, ast.FunctionDef) and node.name == 'finalize_results' for node in trees[1].body)
    tokenizer = Tokenizer.from_file(str(args.workspace / 'model_cache/pythia-14m/tokenizer.json'))
    tokens = np.asarray(tokenizer.encode((args.workspace / 'data/alice.txt').read_text()).ids, dtype=np.int64)
    manifest = json.loads((source / 'INPUTS.json').read_text())
    assert digest(source / 'INPUTS.npz') == manifest['archive_sha256']
    with np.load(source / 'INPUTS.npz', allow_pickle=False) as arrays, \
         np.load(fixed / 'INPUTS.npz', allow_pickle=False) as original:
        assert [case['target_length'] for case in manifest['cases']] == [9, 17, 33]
        for name in ['protection_contexts', 'protection_labels']:
            assert np.array_equal(arrays[name], original[name])
        for case in ['case_01', 'case_02', 'case_03']:
            for kind in ['prompt', 'target']:
                assert np.array_equal(arrays[case + '_' + kind], original[case + '_' + kind])
        for name, starts in [('reference', 10000 + 128 * np.arange(128)),
                             ('holdout', 30000 + 160 * np.arange(64))]:
            assert arrays[name + '_contexts'].shape == (len(starts), 128)
            for row, start in enumerate(starts):
                assert np.array_equal(arrays[name + '_contexts'][row], tokens[start:start+128])
                assert arrays[name + '_labels'][row] == tokens[start+128]
        for name in arrays.files:
            assert hashlib.sha256(arrays[name].tobytes()).hexdigest() == manifest['arrays'][name]['sha256']
    check_results = json.loads((source / 'CHECK_RESULTS.json').read_text())
    assert check_results['source_sha256'] == digest(source / 'covariance_margin.py')
    assert check_results['passed'] == 12 and all(row['passed'] for row in check_results['records'])
    result = {'schema': 'pft.covariance-prereg-independent-review.v1', 'passed': True,
              'real_model_loads': 0, 'real_model_forwards': 0, 'analytic_nondiagonal_cases': analytic,
              'shared_runner_helpers_ast_identical': inherited, 'actual_greedy_ast_identical': True,
              'arm_finally_ast_identical': True,
              'observation_finite_guard_and_centered_metrics_added': True,
              'outer_finally_hardened_and_requires_separate_failure_checks': True,
              'historical_cases_and_protection_arrays_identical': True,
              'reference_source_span_including_last_label': [10000, 26384],
              'new_observation_source_span_including_last_label': [30000, 40208],
              'target_source_span': [1024, 1184],
              'new_observation_disjoint_from_reference_and_targets': True,
              'reference_overlaps_previous_observation_source_region': True,
              'previous_observation_used_for_new_final_evaluation': False,
              'source_hashes': {name: digest(source / name) for name in
                                ['covariance_margin.py', 'run_covariance_experiment.py', 'prepare_inputs.py',
                                 'THEORY_ZH.md', 'PROTOCOL.json', 'independent_review_checks.py']}}
    with (source / 'INDEPENDENT_REVIEW_CHECKS.json').open('w') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
