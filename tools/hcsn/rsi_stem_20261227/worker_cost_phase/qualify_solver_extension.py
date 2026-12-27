"""Synthetic numerical and failure-isolation qualification; no research labels."""
import argparse
import ast
import json
from pathlib import Path
import sys

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', required=True)
    p.add_argument('--output', required=True)
    args = p.parse_args()
    source = Path(args.source)
    sys.path.insert(0, str(source))
    import numpy as np
    import fit
    import solver_candidates as sc
    from fit_solver_admissible import complete_scores
    from common import sha_file, write_json
    x = np.array([-2., -1., 1., 2.])
    count = np.full(4, 10.)
    positive = np.array([2., 3., 7., 8.])
    weight, bias, receipt = fit.irls(x[:, None], count, positive, .5)
    direct = 0.
    for _ in range(80):
        probability = 1 / (1 + np.exp(-x * direct))
        gradient = np.dot(x, count * probability - positive) / count.sum() + .5 * direct
        hessian = np.dot(x * x, count * probability * (1 - probability)) / count.sum() + .5
        direct -= gradient / hessian
        if abs(gradient) < 1e-14:
            break
    assert abs(float(weight[0]) - direct) < 1e-7 and abs(float(bias)) < 1e-12
    assert receipt['converged'] and receipt['gradient_max_abs'] < 1e-7
    hidden = np.array([[-1., -1.], [-1., 1.], [1., -1.], [1., 1.]], np.float32)
    data = dict(feature_index=np.repeat(np.arange(4), 10),
        log_duration=np.repeat(np.array([.2, .4, .8, 1.]), 10),
        exit_nonzero=np.concatenate([np.r_[np.ones(k), np.zeros(10-k)] for k in (2, 3, 7, 8)]))
    old_cost, old_failure, old_stats, _, _ = fit.candidate_heads(data, hidden)
    cost, failure, stats, _, _ = sc.candidate_heads_solver_safe(data, hidden, fold_name='fixture', phase='synthetic')
    assert not stats['solver_failures']
    assert {k: v for k, v in stats.items() if k != 'solver_failures'} == old_stats
    for old, new in ((old_cost, cost), (old_failure, failure)):
        assert old.keys() == new.keys()
        for key in old:
            for a, b in zip(old[key], new[key]):
                assert np.array_equal(np.asarray(a), np.asarray(b))
    original = sc.irls
    attempts, failures = [], []
    key = 'ridge:1e-06'
    def injected(features, counts, positives, alpha, max_steps=80):
        attempts.append((current_fold, alpha))
        if alpha == 1e-6:
            raise ValueError(sc.PCG_FAILURE)
        return original(features, counts, positives, alpha, max_steps)
    sc.irls = injected
    try:
        for current_fold in ('fixture1', 'fixture2', 'fixture3'):
            cost, failure, stats, _, _ = sc.candidate_heads_solver_safe(data, hidden, fold_name=current_fold, phase='synthetic')
            failures.append(stats['solver_failures'][key])
    finally:
        sc.irls = original
    assert attempts == [(fold, alpha) for fold in ('fixture1', 'fixture2', 'fixture3') for alpha in fit.ALPHAS]
    assert {row['fold'] for row in failures} == {'fixture1', 'fixture2', 'fixture3'}
    assert key in cost and key not in failure and key in stats['solver_failures']
    scores = {'cost': {key: {'sum': .1, 'groups': 10}},
        'failure': {key: {'sum': .001, 'groups': 10}, 'constant': {'sum': .2, 'groups': 10}}}
    excluded = {'cost': {}, 'failure': {key: failures}}
    ranked = complete_scores(scores, excluded, 10)
    assert key in ranked['cost'] and key not in ranked['failure']
    for error in (ValueError('nonpositive IRLS curvature'), ValueError('IRLS failed explicit convergence gate'), RuntimeError('unrelated')):
        def unexpected(*unused):
            raise error
        sc.irls = unexpected
        try:
            sc.candidate_heads_solver_safe(data, hidden, fold_name='fixture', phase='synthetic')
        except Exception as caught:
            assert caught is error
        else:
            raise AssertionError('unrelated exception was swallowed')
        finally:
            sc.irls = original
    try:
        sc.require_selected_heads({'cost': key, 'failure': key}, cost, failure)
    except ValueError as error:
        assert 'no fallback or reselection' in str(error)
    else:
        raise AssertionError('selected full-training failure was accepted')
    old_tree = ast.parse((source / 'fit_admissible.py').read_text())
    new_tree = ast.parse((source / 'fit_solver_admissible.py').read_text())
    for name in ('admissible_infer', 'complete_scores'):
        old = next(n for n in old_tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
        new = next(n for n in new_tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
        assert ast.dump(old) == ast.dump(new)
    result = dict(schema='hepta.hcsn.worker-cost-solver-extension-synthetic-qualification.v1', passed=True,
        source_hashes={name: sha_file(source / name) for name in ('solver_candidates.py', 'fit_solver_admissible.py', 'qualify_solver_extension.py')},
        checks=dict(known_spd_original_irls_converges=True, direct_scalar_newton_matches=True,
            all_valid_candidate_parameters_bitwise_match_original=True, all_valid_statistics_exact=True,
            all_alphas_attempted_in_all_three_synthetic_folds=True, all_failed_fold_receipts_retained=True,
            failed_classifier_cost_is_retained=True,
            nonconverged_candidate_cannot_rank_even_with_full_counts=True, unrelated_errors_propagate=True,
            selected_full_training_failure_is_fatal=True, old_decoder_and_pooling_ast_exact=True),
        original_irls_gradient_max_abs=receipt['gradient_max_abs'], direct_reference_weight_error=abs(float(weight[0])-direct),
        actual_research_labels_read=False, gpu_used=False, synthetic_only=True)
    write_json(Path(args.output), result)
    print(json.dumps(result))

if __name__ == '__main__':
    main()
