"""Finite sparse-versus-original-dense encoding qualification; no solver."""
from fractions import Fraction as F
import lp_core as core
from reference_dual import dual_upper


def run():
    nodes = [
        {'tick': 0, 'fee': F(), 'positive': F(3, 5), 'legal': (0, 1, 4, 5),
         'edges': {1: ((F(1, 3), 1), (F(2, 3), 2), (F(), 1))}},
        {'tick': 1, 'fee': F(1, 50), 'positive': F(4, 5), 'legal': (0, 4, 5), 'edges': {}},
        {'tick': 1, 'fee': F(1, 50), 'positive': F(2, 5), 'legal': (0, 4, 5), 'edges': {}}]
    graph = core.construct(nodes, deadline=1)
    assert len(graph['variables']) == 10 and graph['occupancy_mass_bound'] == 2
    dense = [[F() for _ in graph['variables']] for _ in nodes]
    for j, col in enumerate(graph['columns']):
        for i, value in col:
            dense[i][j] = value
    budgets = {'mean': F(), 'risk': F(1), 'calls': F(2)}
    records = []
    for eta in (F(-1), F(), F(1)):
        problem = core.at_eta(graph, eta, budgets);problem['D'] = dense
        for variant in range(4):
            y = tuple(F((i + 1) * variant - 2, 7) for i in range(3))
            z = (F(variant, 16), F(3 - variant, 19), F(variant + 1, 23))
            reference = dual_upper(problem, y, z, eta)
            actual = core.dual_upper_sparse(problem, y, z)
            assert all(actual[k] == reference[k] for k in ('upper', 'uncorrected', 'max_positive_residual'))
            assert actual['constraint_residuals_checked'] == 10
            records.append({'eta': str(eta), 'variant': variant, 'exact_upper': str(actual['upper'])})
    refused = []
    problem = core.at_eta(graph, F(), budgets)
    cases = [('negative_u', (F(),) * 3, (F(-1), F(), F())),
             ('float_y', (0.0, F(), F()), (F(),) * 3),
             ('wrong_y_shape', (F(),), (F(),) * 3),
             ('wrong_u_shape', (F(),) * 3, (F(),))]
    for name, y, z in cases:
        try:
            core.dual_upper_sparse(problem, y, z)
        except ValueError:
            refused.append(name)
        else:
            raise AssertionError('expected refusal: ' + name)
    return {'passed': True, 'exact_dense_sparse_comparisons': records,
            'negative_input_refusals': refused, 'synthetic_graphs': 1,
            'new_solver_calls': 0, 'new_Hepta_DP_or_worlds_or_models': 0,
            'old_69450_system_qualification_reexecuted': False}
