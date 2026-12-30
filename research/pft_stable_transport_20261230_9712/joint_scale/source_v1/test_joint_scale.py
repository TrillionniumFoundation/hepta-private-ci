"""Exact controls for scalar choice and a two-point affine-activation family."""
from fractions import Fraction as F
import hashlib
import json
from math import isqrt
from pathlib import Path
import sys
from joint_scale import minimize_envelope, objective, quartic


def norm_upper(rows):
    value = sum((F(x)**2 for row in rows for x in row), F(0))
    scale = 1 << 100
    low = isqrt(value.numerator*scale*scale//value.denominator)
    high = low if F(low, scale)**2 == value else low+1
    result = F(high, scale)
    if result*result < value:
        raise ArithmeticError('norm upper enclosure failed')
    return result


def main():
    tests = []
    def add(name, passed):
        tests.append({'name': name, 'passed': bool(passed)})
    for i, (a, b, c) in enumerate([(0, 1, 1), (3, 7, 5),
                                  (F(1, 100), 50, F(1, 10000)), (1000, F(1, 100), 3)]):
        r = minimize_envelope(a, b, c)
        lo, hi = r['u_lower'], r['u_upper']
        add('quartic_root_bracket_'+str(i), 0 < lo <= hi <= 1 and quartic(lo, a, b, c) <= 0 <= quartic(hi, a, b, c))
        add('envelope_no_worse_than_scale_one_'+str(i), r['upper_objective'] <= objective(1, a, b, c))
        add('outward_optimizer_gap_'+str(i), 0 <= r['optimum_gap_upper'] < F(1, 10**40))
    zero = minimize_envelope(2, 0, 3)
    add('constant_body_bound_selects_no_head_change', zero['head_scale'] == 1 and zero['upper_objective'] == 4 and zero['steps'] == 0)
    exact = minimize_envelope(0, 2, F(1, 2))
    add('exact_midpoint_reports_actual_work', exact['chosen_u'] == F(1, 2) and exact['steps'] == 1)
    try:
        minimize_envelope(100, 100, F(1, 10000), steps=1)
        rejected = False
    except ArithmeticError:
        rejected = True
    add('unisolated_positive_root_is_failure', rejected)
    loose = minimize_envelope(0, 10, 1)
    add('upper_bound_minimum_is_not_actual_energy_minimum', loose['chosen_u'] < 1 and (1/loose['chosen_u']-1)**2 > 0)
    z = [[F(-2), F(1)], [F(1), F(-1)]]
    w, target, fixed = [F(1), F(-2)], [F(2), F(-1)], [F(1, 3), F(-1, 4)]
    def q(values):
        mean = sum(values)/2
        return [v-mean for v in values]
    zw = [sum(x*y for x, y in zip(row, w)) for row in z]
    qz, qt = q(zw), q([t-c for t, c in zip(target, fixed)])
    cmat = [[z[i][j]-qz[i]*w[j]/5 for j in range(2)] for i in range(2)]
    dmat = [[qt[i]*w[j]/5 for j in range(2)] for i in range(2)]
    k0 = [max(F(0), *(6-cmat[i][j] for i in range(2))) for j in range(2)]
    k1 = [max(F(0), *(-dmat[i][j] for i in range(2))) for j in range(2)]
    rmat = [[cmat[i][j]-z[i][j] for j in range(2)] for i in range(2)]
    a = norm_upper(rmat)+norm_upper([[1, 1]])*norm_upper([k0])
    b = norm_upper(dmat)+norm_upper([[1, 1]])*norm_upper([k1])
    chosen = minimize_envelope(a, b, 5)['chosen_u']
    feasible, bounded, floor_ok = True, True, True
    for u in [F(1), F(1, 2), F(1, 8), chosen]:
        y0 = [[cmat[i][j]+u*dmat[i][j] for j in range(2)] for i in range(2)]
        kappa = [max(F(0), *(6-y0[i][j] for i in range(2))) for j in range(2)]
        y = [[y0[i][j]+kappa[j] for j in range(2)] for i in range(2)]
        score = [sum(y[i][j]*w[j]/u for j in range(2))+fixed[i] for i in range(2)]
        feasible &= score[0]-target[0] == score[1]-target[1]
        floor_ok &= min(v for row in y for v in row) >= 6
        energy = sum((y[i][j]-z[i][j])**2 for i in range(2) for j in range(2))+5*(1/u-1)**2
        bounded &= energy <= objective(u, a, b, 5) and all(kappa[j] <= k0[j]+u*k1[j] for j in range(2))
    add('whole_scale_family_preserves_target_score_differences', feasible)
    add('whole_scale_family_keeps_exact_floor', floor_ok)
    add('triangle_envelope_bounds_actual_joint_energy', bounded)
    root = Path(__file__).parent
    result = {'schema': 'hepta.joint_scale.synthetic.v1', 'checks': tests,
              'passed': sum(t['passed'] for t in tests), 'total': len(tests),
              'source_sha256': {n: hashlib.sha256((root/n).read_bytes()).hexdigest()
                                for n in ['joint_scale.py', 'test_joint_scale.py', 'JOINT_SCALE_THEORY_ZH.md']},
              'arithmetic': 'Exact Fraction and outward integer-square-root norms',
              'network_control_activation': 'identity; GELU inverse bound reused from separately proved existing theorem',
              'real_input_reads': 0, 'model_forwards': 0, 'candidate_models': 0}
    with Path(sys.argv[1]).open('x') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
    print(json.dumps(result))
    return 0 if result['passed'] == result['total'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
