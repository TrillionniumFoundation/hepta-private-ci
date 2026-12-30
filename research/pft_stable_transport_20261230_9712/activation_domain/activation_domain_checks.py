"""Fixed synthetic activation-domain checks; no model files or optimization.

Exact assertions use Fraction, closed-form KKT, and rational enclosures.
Binary64 inverse-GELU and softmax outputs are diagnostics only.
"""
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import time

from rational_gelu_intervals import (
    _exp_negative_bounds, gelu_bounds, normal_cdf_bounds,
    normal_constant_bounds, sqrt_bounds,
)

F = Fraction
ROOT = Path(__file__).resolve().parent
HELPER_SHA = '68b6d5e3aabb6a446dfbd5adad132055331586df2c176f4e53cde4563f6a7dd6'
E = F(1, 1024)
TAU = F(6)
L = F(113, 100)
H = [[F(1), E, F(1), F(0)], [F(1), E, F(-1), F(0)],
     [F(1), -E, F(0), F(1)], [F(1), -E, F(0), F(-1)]]
K = [[F(1, 4)]*4, [1/(4*E), 1/(4*E), -1/(4*E), -1/(4*E)],
     [F(1, 2), F(-1, 2), F(0), F(0)],
     [F(0), F(0), F(1, 2), F(-1, 2)]]


def transpose(a):
    return [list(row) for row in zip(*a)]


def mm(a, b):
    bt = transpose(b)
    return [[sum((x*y for x, y in zip(row, col)), F(0)) for col in bt] for row in a]


def dot(a, b):
    return sum((x*y for x, y in zip(a, b)), F(0))


def norm2(a):
    return sum((x*x for row in a for x in row), F(0))


def log_bounds(x, bits=180):
    x = F(x)
    if x <= 0:
        raise ValueError('positive logarithm input required')
    if x < 1:
        a, b = log_bounds(1/x, bits)
        return -b, -a
    z = (x-1)/(x+1)
    power = z
    total = F(0)
    n = 0
    while True:
        total += 2*power/(2*n+1)
        power *= z*z
        n += 1
        tail = 2*power/((2*n+1)*(1-z*z))
        if tail <= F(1, 1 << bits):
            return total, total+tail
        if n > 2048:
            raise ArithmeticError('logarithm term cap')


def outward(bounds, digits=18):
    lo, hi = bounds
    if lo > hi:
        raise ValueError('reversed interval')
    scale = 10**digits
    low = lo.numerator*scale//lo.denominator
    high = -((-hi.numerator*scale)//hi.denominator)
    def decimal(x):
        s = str(abs(x)).rjust(digits+1, '0')
        return ('-' if x < 0 else '')+s[:-digits]+'.'+s[-digits:]
    low_s, high_s = decimal(low), decimal(high)
    low_f, high_f = float(lo), float(hi)
    if F.from_float(low_f) > lo:
        low_f = math.nextafter(low_f, -math.inf)
    if F.from_float(high_f) < hi:
        high_f = math.nextafter(high_f, math.inf)
    if not (F(low_s) <= lo <= hi <= F(high_s)
            and F.from_float(low_f) <= lo and hi <= F.from_float(high_f)):
        raise ArithmeticError('outward conversion failed')
    return {'lower_decimal': low_s, 'upper_decimal': high_s,
            'lower_binary64': low_f, 'upper_binary64': high_f,
            'outward_verified': True}


def rational_record(x):
    return {'numerator': str(x.numerator), 'denominator': str(x.denominator)}


def surrogate_sq(q1, q2, rows):
    if rows == 2:
        m1 = TAU+q1/4
        return 2*(m1*m1/(1+E*E)+(q1*q1+q2*q2)/16)
    if rows == 1:
        m1 = TAU+q1/2
        return m1*m1/(1+E*E)+(q1*q1+q2*q2)/4
    raise ValueError('one or two selected rows only')


def norm_interval(q1, q2, rows):
    lower = sqrt_bounds(surrogate_sq(q1[0], q2[0], rows))[0]
    upper = sqrt_bounds(surrogate_sq(q1[1], q2[1], rows))[1]
    return lower, upper


def check_branch(q1, q2, rows):
    div = 4 if rows == 2 else 2
    smallest_m2 = (TAU+q1[0]/div)*(1-E*E)/(1+E*E)
    largest_floor = TAU+q2[1]/div
    if smallest_m2 <= largest_floor:
        raise ArithmeticError('claimed active set not justified')
    return smallest_m2-largest_floor


def exact_two_row_kkt(q1, q2):
    a1, a2 = q1/4, q2/4
    m1 = TAU+a1
    m2 = m1*(1-E*E)/(1+E*E)
    y = [[m1+a1, m1-a1], [m1-a1, m1+a1],
         [m2+a2, m2-a2], [m2-a2, m2+a2]]
    target = [q1/2, -q1/2, q2/2, -q2/2]
    b1 = (m1+m2)/4
    nu = [-b1-a1/2, b1+a1/2, -a2/2, a2/2]
    lam = [[F(0), 2*b1], [2*b1, F(0)], [F(0), F(0)], [F(0), F(0)]]
    grad = mm(mm(transpose(K), K), y)
    a = [[nu[i]-lam[i][0], -nu[i]-lam[i][1]] for i in range(4)]
    primal = norm2(mm(K, y))/2
    dual = -dot(nu, target)+TAU*sum((v for row in lam for v in row), F(0))
    dual -= norm2(mm(transpose(H), a))/2
    checks = {
        'group_target_equalities': all(y[i][0]-y[i][1] == target[i] for i in range(4)),
        'activation_floor': all(v >= TAU for row in y for v in row),
        'group_zero_equality_multipliers': nu[0]+nu[1] == nu[2]+nu[3] == 0,
        'nonnegative_inequality_multipliers': all(v >= 0 for row in lam for v in row),
        'stationarity': all(grad[i][j]+a[i][j] == 0 for i in range(4) for j in range(2)),
        'complementarity': all(lam[i][j]*(y[i][j]-TAU) == 0 for i in range(4) for j in range(2)),
        'zero_exact_primal_dual_gap': primal == dual,
        'matches_reduced_closed_form': 2*primal == surrogate_sq(q1, q2, 2),
    }
    if not all(checks.values()):
        raise AssertionError(checks)
    return {'checks': checks, 'primal': rational_record(primal),
            'dual': rational_record(dual), 'ordinary_optimizer_used': False}


def gelu_float(z):
    return z*0.5*math.erfc(-z/math.sqrt(2.0))


def inverse_gelu_float(y):
    if not math.isfinite(y) or y < 0:
        raise ValueError('finite nonnegative activation required')
    if y == 0:
        return 0.0
    lo, hi = y, 2*y
    for _ in range(100):
        mid = (lo+hi)/2
        if mid == lo or mid == hi:
            break
        if gelu_float(mid) < y:
            lo = mid
        else:
            hi = mid
    return (lo+hi)/2


def float_replay(y, w, q1, q2):
    z = [[inverse_gelu_float(v) for v in row] for row in y]
    delta_t = [[math.fsum(float(K[i][k])*z[k][j] for k in range(4))
                for j in range(len(w))] for i in range(4)]
    z_replayed = [[math.fsum(float(H[i][k])*delta_t[k][j] for k in range(4))
                   for j in range(len(w))] for i in range(4)]
    logits = [math.fsum(w[j]*gelu_float(z_replayed[i][j]) for j in range(len(w))) for i in range(4)]
    contrasts = [logits[0]-logits[1], logits[2]-logits[3]]
    target_probs = [1/(1+math.exp(-q1)), 1/(1+math.exp(-q2))]
    actual_probs = [1/(1+math.exp(-v)) for v in contrasts]
    return {'physical_norm_diagnostic': math.sqrt(math.fsum(v*v for row in delta_t for v in row)),
            'max_contrast_residual_diagnostic': max(abs(a-b) for a, b in zip(contrasts, [q1, q2])),
            'max_target_probability_residual_diagnostic': max(abs(a-b) for a, b in zip(actual_probs, target_probs)),
            'max_inverse_residual_diagnostic': max(abs(gelu_float(z[i][j])-y[i][j]) for i in range(4) for j in range(len(w))),
            'real_graph_exactness_proved_by_this_float_replay': False,
            'native_storage_qualified': False}


def numerical_case(q1, q2):
    e, tau = float(E), float(TAU)
    m1 = tau+q1/4
    m2 = m1*(1-e*e)/(1+e*e)
    y = [[m1+q1/4, m1-q1/4], [m1-q1/4, m1+q1/4],
         [m2+q2/4, m2-q2/4], [m2-q2/4, m2+q2/4]]
    s1 = tau+q1/2
    s2 = s1*(1-e*e)/(1+e*e)
    single = [[s1+q1/2], [s1-q1/2], [s2+q2/2], [s2-q2/2]]
    legacy_positive = [[1+q1], [1.0], [1+q2], [1.0]]
    legacy_negative = [[1.0], [1+q1], [1.0], [1+q2]]
    result = {
        'two_row_gauge_optimized': float_replay(y, [1.0, -1.0], q1, q2),
        'positive_single_gauge_optimized': float_replay(single, [1.0], q1, q2),
        'positive_single_fixed_max_gauge': float_replay(legacy_positive, [1.0], q1, q2),
        'negative_single_fixed_min_gauge': float_replay(legacy_negative, [-1.0], q1, q2),
    }
    if max(v['max_contrast_residual_diagnostic'] for v in result.values()) > 1e-10:
        raise AssertionError('synthetic numerical replay residual exceeded declared diagnostic tolerance')
    return result


def main():
    started = time.perf_counter()
    helper = ROOT/'rational_gelu_intervals.py'
    if hashlib.sha256(helper.read_bytes()).hexdigest() != HELPER_SHA:
        raise ValueError('frozen interval helper mismatch')
    source_sha = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    checks = {}
    identity = [[F(int(i == j)) for j in range(4)] for i in range(4)]
    checks['exact_right_and_left_inverse'] = mm(H, K) == mm(K, H) == identity
    checks['orthogonal_columns'] = mm(transpose(H), H) == [
        [F(4), F(0), F(0), F(0)], [F(0), 4*E*E, F(0), F(0)],
        [F(0), F(0), F(2), F(0)], [F(0), F(0), F(0), F(2)]]
    sqrt2_upper = sqrt_bounds(F(2))[1]
    constant = normal_constant_bounds()
    slope_upper = normal_cdf_bounds(sqrt2_upper)[1]+sqrt2_upper*constant[1]*_exp_negative_bounds(F(1))[1]
    checks['rigorous_global_gelu_slope_below_1_13'] = slope_upper < L
    density = (constant[0]*_exp_negative_bounds(TAU*TAU/2)[0],
               constant[1]*_exp_negative_bounds(TAU*TAU/2)[1])
    eps_two = F(512)*sqrt_bounds(F(8))[1]*density[1]
    eps_one = F(512)*F(2)*density[1]
    q1, q2 = log_bounds(F(4)), log_bounds(F(3, 2))
    case_results = {}
    for name, qs in [('moderate_probabilities', (q1, q2)),
                     ('rational_contrasts', ((F(32), F(32)), (F(8), F(8))))]:
        a, b = qs
        for rows in (1, 2):
            checks[name+'_active_set_'+str(rows)] = check_branch(a, b, rows) > 0
        n1, n2 = norm_interval(a, b, 1), norm_interval(a, b, 2)
        true1 = (max(F(0), n1[0]-eps_one), n1[1]+eps_one)
        true2 = (max(F(0), n2[0]-eps_two), n2[1]+eps_two)
        old_lower = (a[0]-b[1])/(4*E*L)
        case_results[name] = {
            'logit_contrast_intervals': [outward(a), outward(b)],
            'single_surrogate_optimum_norm': outward(n1),
            'two_row_surrogate_optimum_norm': outward(n2),
            'single_true_constructed_norm_enclosure': outward(true1),
            'two_row_true_constructed_norm_enclosure': outward(true2),
            'single_domain_true_infimum_lower': outward((true1[0], true1[0])),
            'two_row_domain_true_infimum_lower': outward((true2[0], true2[0])),
            'legacy_fixed_gauge_norm_lower': outward((old_lower, old_lower)),
            'single_true_upper_below_two_true_lower': true1[1] < true2[0],
            'two_true_upper_below_single_true_lower': true2[1] < true1[0],
            'numeric_diagnostics': numerical_case(float(sum(a)/2), float(sum(b)/2)),
        }
        if name == 'moderate_probabilities':
            checks['moderate_old_fixed_gauge_strictly_above_222'] = old_lower > 222
            checks['moderate_new_two_row_strictly_below_9'] = true2[1] < 9
            checks['negative_control_single_gauge_beats_two_rows_here'] = true1[1] < true2[0]
            case_results[name]['legacy_over_new_norm_ratio_lower'] = outward((old_lower/true2[1], old_lower/true2[1]))
        else:
            checks['large_contrast_multirow_beats_optimized_single'] = true2[1] < true1[0]
    kkt = exact_two_row_kkt(F(32), F(8))
    checks.update({'rational_kkt_'+k:v for k,v in kkt['checks'].items()})
    checks['negative_dual_multiplier_invalid_lower_bound'] = F(-1)*(F(1)-F(2))-F(1, 2) > 0
    checks['rank_deficient_right_inverse_fails'] = mm([[F(1)], [F(1)]], [[F(1, 2), F(1, 2)]]) != [[F(1), F(0)], [F(0), F(1)]]
    checks['activation_is_not_preactivation'] = gelu_bounds(F(2))[0]-gelu_bounds(F(1))[1] > 1
    checks['zero_selected_head_cannot_change_group_contrast'] = dot([F(0)], [F(7)])-dot([F(0)], [F(6)]) != 1
    checks['zero_activation_inverse_boundary'] = inverse_gelu_float(0.0) == 0.0
    try:
        inverse_gelu_float(-1.0)
    except ValueError:
        checks['negative_activation_rejected_by_positive_branch'] = True
    else:
        checks['negative_activation_rejected_by_positive_branch'] = False
    if not all(checks.values()):
        raise AssertionError({k:v for k,v in checks.items() if not v})
    result = {
        'schema': 'hepta.activation_domain_transport.synthetic.v1',
        'source_sha256': source_sha, 'interval_helper_sha256': HELPER_SHA,
        'scope': 'Known full-row-rank synthetic H, fixed selected rows/head, positive GELU branch and fixed floor. No real model inputs or candidates.',
        'fixed_constants': {'N': 4, 'd': 4, 'groups': [2, 2], 'e': '1/1024',
                            'floor': 6, 'mixed_head': [1, -1], 'inverse_operator_norm': 512},
        'checks': checks, 'checks_passed': sum(checks.values()), 'checks_total': len(checks),
        'rigorous_slope_upper': outward((slope_upper, slope_upper)),
        'density_at_floor_interval': outward(density),
        'two_row_uniform_inverse_error_upper': outward((eps_two, eps_two)),
        'single_row_uniform_inverse_error_upper': outward((eps_one, eps_one)),
        'two_epsilon_additive_scope': 'Same selected rows, same floor, same fixed head/H/Z0/c, same group targets, free gauges. Not across row-count domains.',
        'cases': case_results, 'exact_rational_kkt': kkt,
        'numerical_optimizer_invocations': 0, 'real_model_files_read': 0,
        'real_model_or_native_forwards': 0, 'real_candidates_created': 0,
        'synthetic_graph_replays': 8,
        'matrix_size_of_largest_dense_operator': [4, 4],
        'wall_seconds': time.perf_counter()-started,
    }
    output = ROOT/'activation_domain_results.json'
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False)+'\n')
    print(json.dumps({'output': str(output), 'sha256': hashlib.sha256(output.read_bytes()).hexdigest(),
                      'checks_passed': result['checks_passed'], 'checks_total': result['checks_total'],
                      'wall_seconds': result['wall_seconds']}))


if __name__ == '__main__':
    main()
