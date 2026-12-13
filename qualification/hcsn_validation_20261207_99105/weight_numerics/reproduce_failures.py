"""Record the two observed old-code failures and corrected reference outcomes."""
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import sys

import numpy as np

from stable_updates import EditRefused, SquareRootRidge, strict_edit


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    here = Path(__file__).resolve().parent
    original_path = here.parents[1]/'hcsn_rollover_audit_20261206/weight_edit/analytic_weight_edit.py'
    spec = importlib.util.spec_from_file_location('original_weight_reference', original_path)
    old = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = old
    spec.loader.exec_module(old)
    keys = np.ones((3, 1))
    original_edit = old.strict_preservation_edit(np.zeros((1, 3)), keys, [[1e-12]], keys)
    corrected_edit = strict_edit(np.zeros((1, 3)), keys, [[1e-12]], keys)
    old_rls = old.FrozenFeatureRLS.initialize(1, 1, 1., 'fixed')
    new_rls = SquareRootRidge.initialize(1, 1, 1., 'fixed')
    rows = []
    for target in (1., 3.):
        old_rls.update([[1e8]], [[target]], 'fixed')
        new_rls.update([[1e8]], [[target]], 'fixed')
        rows.append({'target': target, 'old_weight': old_rls.weight.tolist(),
                     'old_inverse_gram': old_rls.inverse_gram.tolist(),
                     'new_weight': new_rls.weight.tolist(), 'new_information_factor': new_rls.r.tolist()})
    reference = np.linalg.lstsq([[1.], [1e8], [1e8]], [[0.], [1.], [3.]], rcond=None)[0].T
    rounding_weight = np.array([[2.**53, 0.]])
    rounding_keys, rounding_protected = np.array([[0.], [1.]]), np.ones((2, 1))
    rounding = strict_edit(rounding_weight, rounding_keys, [[-1.]], rounding_protected,
                          preserve_rtol=0., preserve_atol=2.)
    try:
        strict_edit(rounding_weight, rounding_keys, [[-1.]], rounding_protected,
                    preserve_rtol=0., preserve_atol=1e-12)
        rounding_refused = False
    except EditRefused:
        rounding_refused = True
    budget_weight = np.array([[2.**53, -2.**53]])
    budget_keys, budget_protected = np.ones((2, 1)), np.empty((2, 0))
    budget = strict_edit(budget_weight, budget_keys, [[2.1]], budget_protected,
                         target_rtol=0., target_atol=1.)
    try:
        strict_edit(budget_weight, budget_keys, [[2.1]], budget_protected,
                    target_rtol=0., target_atol=1., max_update_norm=1.6)
        budget_refused = False
    except EditRefused:
        budget_refused = True
    result = {
        'scope': 'Observed numerical failures in research references, not a model quality benchmark',
        'python': platform.python_version(), 'numpy': np.__version__,
        'source_sha256': {str(original_path): sha(original_path),
                          'stable_updates.py': sha(here/'stable_updates.py')},
        'projected_roundoff': {'weight': [[0., 0., 0.]], 'protected_and_target_key': keys.tolist(),
            'target': [[1e-12]], 'old_delta': original_edit.delta.tolist(),
            'old_update_norm': float(np.linalg.norm(original_edit.delta)),
            'old_target_residual': original_edit.target_residual,
            'old_protected_residual': original_edit.protected_residual,
            'new_status': corrected_edit.status, 'new_delta': corrected_edit.delta.tolist(),
            'new_available_numerical_rank': corrected_edit.available_numerical_rank},
        'inverse_cancellation': {'sequence': rows, 'augmented_svd_reference': reference.tolist(),
            'old_final_absolute_error': float(np.max(abs(old_rls.weight-reference))),
            'new_final_absolute_error': float(np.max(abs(new_rls.weight-reference)))},
        'rounded_candidate_guard': {
            'weight': rounding_weight.tolist(), 'keys': rounding_keys.tolist(),
            'protected': rounding_protected.tolist(), 'target': [[-1.]],
            'algebraic_delta': rounding.delta.tolist(),
            'stored_delta': (rounding.candidate_weight-rounding_weight).tolist(),
            'algebraic_protected_residual': rounding.algebraic_protected_residual,
            'actual_protected_residual': rounding.protected_residual,
            'refused_at_preserve_atol_1e_12': rounding_refused},
        'rounded_norm_budget': {
            'weight': budget_weight.tolist(), 'keys': budget_keys.tolist(), 'target': [[2.1]],
            'algebraic_delta': budget.delta.tolist(),
            'stored_delta': (budget.candidate_weight-budget_weight).tolist(),
            'algebraic_norm': budget.update_frobenius_norm,
            'stored_norm': budget.stored_update_frobenius_norm,
            'target_residual': budget.target_residual, 'refused_at_norm_budget_1_6': budget_refused},
        'complexity': {'givens_per_row': 'O(d^2 + d m)',
                       'readout_triangular_solve_per_update_call': 'O(d^2 m)',
                       'state_memory': 'O(d^2 + d m)'},
        'old_sealed_source_modified': False,
    }
    (here/'NUMERICS_REPORT.json').write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
