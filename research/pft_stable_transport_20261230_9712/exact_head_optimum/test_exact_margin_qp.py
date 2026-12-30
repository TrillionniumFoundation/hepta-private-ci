"""Independent finite KKT enumeration and exact negative controls."""
from fractions import Fraction
import hashlib
import itertools
import json
from pathlib import Path
import time

from exact_margin_qp import matvec, positive_definite, solve_exact, solve_margin_dual, verify_kkt
F = Fraction


def enumerate_kkt(g, c):
    n = len(c)
    valid = []
    for mask in itertools.product((False, True), repeat=n):
        support = [i for i, present in enumerate(mask) if present]
        z = solve_exact([[g[i][j] for j in support] for i in support], [c[i] for i in support])
        alpha = [F(0)]*n
        for i, value in zip(support, z):
            alpha[i] = value
        if verify_kkt(g, c, alpha)['passed']:
            valid.append(alpha)
    return valid


def main():
    started = time.perf_counter()
    checks = {}
    cases = [
        ([[2, 1], [1, 2]], [1, 0], [F(1, 2), F(0)]),
        ([[1, 2], [2, 5]], [1, 3], [F(0), F(3, 5)]),
        ([[2, -1], [-1, 2]], [1, 1], [F(1), F(1)]),
        ([[1, 0], [0, 1]], [-1, 0], [F(0), F(0)]),
        ([[2, 1], [1, 2]], [2, 1], [F(1), F(0)]),
    ]
    records = []
    for k, (g, c, expected) in enumerate(cases):
        result = solve_margin_dual(g, c)
        checks[f'closed_form_{k}'] = result['status'] == 'exact_optimum' and result['alpha'] == expected
        checks[f'closed_form_kkt_{k}'] = result['kkt']['passed']
        records.append({'case': k, 'solves': result['working_set_solves'],
                        'outer_steps': len(result['history']),
                        'removal_count': sum(len(v['indices']) for h in result['history'] for v in h['removals'])})
    checks['negative_component_removed_at_exact_boundary'] = records[1]['removal_count'] > 0
    for seed in range(7):
        n = 4
        b = [[F(((i+2)*(j+3)+seed*(i-j+1)) % 9-4, i+j+1)
              for j in range(n)] for i in range(n)]
        g = [[sum((b[k][i]*b[k][j] for k in range(n)), F(0))+int(i == j)
              for j in range(n)] for i in range(n)]
        c = [F(((i+1)*(seed+2)) % 7-3, i+1) for i in range(n)]
        result = solve_margin_dual(g, c)
        alternatives = enumerate_kkt(g, c)
        checks[f'exhaustive_support_{seed}'] = bool(alternatives) and all(v == result['alpha'] for v in alternatives)
        checks[f'exact_primal_dual_{seed}'] = result['kkt']['passed']
    g, c = [[F(1), F(2)], [F(2), F(5)]], [F(1), F(3)]
    base = solve_margin_dual(g, c)
    scale = F(3)
    rescaled = solve_margin_dual([[scale**2*v for v in row] for row in g], [scale*v for v in c])
    checks['constraint_unit_scaling'] = rescaled['alpha'] == [v/scale for v in base['alpha']]
    checks['physical_energy_unit_invariance'] = rescaled['kkt']['primal'] == base['kkt']['primal']
    perm = [1, 0]
    permuted = solve_margin_dual([[g[i][j] for j in perm] for i in perm], [c[i] for i in perm])
    checks['constraint_order_invariance'] = permuted['alpha'] == [base['alpha'][i] for i in perm]
    limited = solve_margin_dual(g, c, max_solves=0)
    checks['solve_cap_retains_incomplete_status'] = limited['status'] == 'working_set_limit' and not limited['kkt']['passed']
    timed = solve_margin_dual(g, c, time_budget=0)
    checks['time_cap_retains_incomplete_status'] = timed['status'] == 'time_limit' and not timed['kkt']['passed']
    for name, bad in [('singular', [[1, 1], [1, 1]]), ('indefinite', [[1, 2], [2, 1]]),
                      ('nonsymmetric', [[1, 2], [0, 1]])]:
        try:
            positive_definite(bad)
        except ValueError:
            checks[name+'_rejected'] = True
        else:
            checks[name+'_rejected'] = False
    try:
        solve_margin_dual([[1.0]], [1])
    except TypeError:
        checks['unlabelled_float_input_rejected'] = True
    else:
        checks['unlabelled_float_input_rejected'] = False
    invalid = verify_kkt([[F(1)]], [F(-1)], [F(-1)])
    checks['equality_without_dual_sign_is_not_accepted'] = not invalid['passed'] and invalid['checks']['exact_primal_dual_equality']
    invalid = verify_kkt([[F(1)]], [F(1)], [F(0)])
    checks['dual_feasibility_without_primal_feasibility_is_not_accepted'] = not invalid['passed']
    a = [[F(7, 3), F(2, 5)], [F(2, 5), F(11, 7)]]
    b = [F(13, 17), F(-5, 19)]
    checks['different_denominator_bareiss_residual'] = matvec(a, solve_exact(a, b)) == b
    if not all(checks.values()):
        raise AssertionError({k: v for k, v in checks.items() if not v})
    root = Path(__file__).resolve().parent
    result = {'schema': 'hepta.exact_margin.synthetic.v1', 'checks': checks,
              'passed': sum(checks.values()), 'total': len(checks), 'cases': records,
              'exhaustive_supports_examined': 7*16,
              'source_sha256': hashlib.sha256((root/'exact_margin_qp.py').read_bytes()).hexdigest(),
              'test_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'private_inputs_read': 0, 'new_model_weights': 0, 'model_forwards': 0,
              'wall_seconds': time.perf_counter()-started}
    out = root/'EXACT_MARGIN_SYNTHETIC_RESULTS.json'
    out.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({'passed': result['passed'], 'total': result['total'],
                      'result_sha256': hashlib.sha256(out.read_bytes()).hexdigest(),
                      'wall_seconds': result['wall_seconds']}))


if __name__ == '__main__':
    main()
