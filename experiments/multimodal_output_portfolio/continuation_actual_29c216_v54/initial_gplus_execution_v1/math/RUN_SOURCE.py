"""Original finite joint-law experiment: exact rationals and outward roots.

This module is concatenated into a new self-contained source. It imports no
historical producer, saved reader, model or native implementation.
"""
from fractions import Fraction as F
from math import isqrt
import gzip
import hashlib
import json
import os
from pathlib import Path
import sys
import time

BITS = 72
WIDTH = F(1, 1 << 48)
FD_TOLERANCE = F(1, 1 << 20)
MAX_SWEEPS = 192
WORK_NS = 240 * 10**9
START_NS = time.monotonic_ns()
COUNTERS = {'value_solves': 0, 'flow_evaluations': 0, 'sweeps': 0,
            'square_root_enclosures': 0, 'linear_solves': 0, 'law_tables': 0,
            'initial_value_aggregations': 0, 'initial_gradient_assemblies': 0}
PARTIAL = {}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def guard():
    if time.monotonic_ns() - START_NS >= WORK_NS:
        raise TimeoutError('240-second initial-Gplus finite joint-law work budget')


def qfloor(value, bits=BITS):
    scale = 1 << bits
    return F((value.numerator * scale) // value.denominator, scale)


def qceil(value, bits=BITS):
    return -qfloor(-value, bits)


def qnearest(value, bits=BITS):
    return qfloor(value + F(1, 2 << bits), bits)


def outward(lo, hi, bits=BITS):
    require(lo <= hi, 'Ordered rational interval')
    return (qfloor(lo, bits), qceil(hi, bits))


def root_interval(value, bits=BITS):
    require(type(value) is F and value >= 0, 'Nonnegative exact radicand')
    COUNTERS['square_root_enclosures'] += 1
    a, b = value.numerator, value.denominator
    na, nb = isqrt(a), isqrt(b)
    if na * na == a and nb * nb == b:
        r = F(na, nb)
        return (r, r)
    scale = 1 << bits
    n = isqrt((a * scale * scale) // b)
    lo, hi = F(n, scale), F(n + 1, scale)
    require(lo * lo <= value <= hi * hi, 'Exact outward square inequality')
    return (lo, hi)


def addi(a, b):
    return (a[0] + b[0], a[1] + b[1])


def negi(a):
    return (-a[1], -a[0])


def subi(a, b):
    return addi(a, negi(b))


def muli(a, b):
    products = [a[i] * b[j] for i in range(2) for j in range(2)]
    return (min(products), max(products))


def scalei(c, a):
    return (c * a[0], c * a[1]) if c >= 0 else (c * a[1], c * a[0])


def divi(a, b):
    require(0 < b[0] <= b[1], 'Strictly positive interval denominator')
    return muli(a, (1 / b[1], 1 / b[0]))


def squarei(a):
    lo = F(0) if a[0] <= 0 <= a[1] else min(a[0] * a[0], a[1] * a[1])
    return (lo, max(a[0] * a[0], a[1] * a[1]))


def sum_intervals(items):
    result = (F(0), F(0))
    for item in items:
        result = addi(result, item)
    return result


def midpoint(pair):
    return (pair[0] + pair[1]) / 2


def radius_from(pair, point):
    return max(abs(pair[0] - point), abs(pair[1] - point))


def magnitude(pair):
    return max(abs(pair[0]), abs(pair[1]))


def same_probability(p):
    require(len(p) == 4 and all(type(x) is F and x > 0 for x in p)
            and sum(p, F(0)) == 1, 'Complete normalized four-state positive law')


def full_value(p, values, h, beta):
    """G+ value interval where the complete-support condition is proved."""
    COUNTERS['flow_evaluations'] += 1
    if COUNTERS['flow_evaluations'] % 64 == 0:
        guard()
    same_probability(p)
    require(len(values) == 4 and beta >= 0 and h > 0
            and beta * (max(values) - min(values)) < 1,
            'Proved complete support, not an unverified numerical support mask')
    mean = sum((p[i] * values[i] for i in range(4)), F(0))
    variance = sum((p[i] * (values[i] - mean) ** 2 for i in range(4)), F(0))
    sl, su = root_interval(1 + variance / h)
    return outward(mean + h * beta * (1 - su), mean + h * beta * (1 - sl))


def local_intervals(p, boxes, h, beta):
    """q and law-gradient intervals over the complete value box."""
    same_probability(p)
    mean = sum_intervals(scalei(p[i], boxes[i]) for i in range(4))
    variance = sum_intervals(scalei(p[i] * p[j], squarei(subi(boxes[i], boxes[j])))
                             for i in range(4) for j in range(i + 1, 4))
    require(variance[0] >= 0, 'Pairwise variance enclosure is nonnegative')
    sigma2 = addi((F(1), F(1)), scalei(1 / h, variance))
    sigma = (root_interval(sigma2[0])[0], root_interval(sigma2[1])[1])
    q, g = [], []
    for box, mass in zip(boxes, p):
        delta = subi(box, mean)
        q.append(scalei(mass, subi((F(1), F(1)), scalei(beta, divi(delta, sigma)))))
        g.append(subi(box, scalei(beta / 2, divi(squarei(delta), sigma))))
    require(all(x[0] > 0 for x in q), 'Saved value boxes certify complete support locally')
    return {'p': p, 'boxes': boxes, 'mean': mean, 'variance': variance,
            'sigma_squared': sigma2, 'sigma': sigma, 'q': q, 'law_g': g}


def solve_linear(matrix, right):
    """Exact Fraction elimination of one supplied finite matrix, no tolerances."""
    COUNTERS['linear_solves'] += 1
    n = len(matrix)
    require(n == 4 and len(right) == n and all(len(row) == n for row in matrix), 'Four-state linear system')
    columns = len(right[0])
    require(1 <= columns <= 3 and all(len(row) == columns for row in right), 'One or three exact RHS columns')
    aug = [list(matrix[i]) + list(right[i]) for i in range(n)]
    for k in range(n):
        pivot = next((i for i in range(k, n) if aug[i][k] != 0), None)
        require(pivot is not None, 'Exact nonsingular saved linear system')
        aug[k], aug[pivot] = aug[pivot], aug[k]
        divisor = aug[k][k]
        aug[k] = [x / divisor for x in aug[k]]
        for i in range(n):
            if i != k:
                factor = aug[i][k]
                aug[i] = [aug[i][j] - factor * aug[k][j] for j in range(n + columns)]
    result = [row[n:] for row in aug]
    residual = [[sum((matrix[i][j] * result[j][c] for j in range(n)), F(0)) - right[i][c]
                 for c in range(columns)] for i in range(n)]
    require(all(x == 0 for row in residual for x in row), 'Exact saved-system residual is zero')
    return result


def transpose(matrix):
    return [list(x) for x in zip(*matrix)]


def matmul(a, b):
    return [[sum((a[i][j] * b[j][c] for j in range(len(b))), F(0))
             for c in range(len(b[0]))] for i in range(len(a))]


def json_safe(value, depth=0):
    require(depth <= 48, 'Bounded output depth')
    if type(value) is F:
        require(max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <= 8192,
                'Bounded output rational words')
        return {'n': str(value.numerator), 'd': str(value.denominator)}
    if type(value) is dict:
        return {key: json_safe(item, depth + 1) for key, item in value.items()}
    if type(value) in (list, tuple):
        return [json_safe(item, depth + 1) for item in value]
    require(value is None or type(value) in (str, int, bool), 'No scientific floating values in output')
    return value


# ---- Initial Gplus profile: next independently reviewable source unit ----

"""Concatenate after jl_math.py. Real four-coordinate mixture joint law."""
STATES = ('0000', '1010', '0101', '1111')
FEATURES = ((-1, -1, 1), (1, -1, -1), (-1, 1, -1), (1, 1, 1))
MODALITIES = ('text', 'audio', 'image', 'video')
KERNEL_COEFFICIENTS = ((4, 1, 1, 1, 1, 1), (1, 4, -1, -1, 1, -1),
                       (-2, 1, 2, 1, -1, -1), (1, -2, -2, -1, -1, 1))
H, RHO, BETA, LAMBDA = F(1, 2), F(1), F(1, 4), F(0)
ALPHA, GAMMA = F(3, 2), F(2, 3)
RESET_TO = (2, 3, 0, 0)
RESET_FEE = F(1, 25)
M0, KMAX = F(1), 2
STOP = tuple(sum((F(w, 10) * int(bit) for w, bit in zip((4, 3, 2, 1), state)), F(0)) - 1
             for state in STATES)
PORTFOLIO_WORDS = tuple((a, b, c, 2 - a - b - c)
                        for a in range(3) for b in range(3 - a) for c in range(3 - a - b))
PORTFOLIOS = tuple(tuple(F(n, 2) for n in word) for word in PORTFOLIO_WORDS)
FLOW_FEES = tuple(sum((a[m] * F(51 + m, 1000) for m in range(4)), F(0)) for a in PORTFOLIOS)
REFERENCE_INPUT = {'name': 'fixed_synthetic_joint_quality_reference_v1',
                   'features': (1, 1, 1), 'targets': STATES,
                   'scope': 'Finite quality simulator; no real multimodal encoder or decoder'}


def make_model(theta, derivatives=True):
    guard()
    COUNTERS['law_tables'] += 1
    require(type(derivatives) is bool and len(theta) == 3
            and all(type(x) is F and -1 <= x <= 1 for x in theta), 'Feasible exact shared parameter box')
    require(len(PORTFOLIOS) == 10 and PORTFOLIO_WORDS == tuple(sorted(set(PORTFOLIO_WORDS))),
            'Entire denominator-two simplex, deterministic complete order')
    kernels, kernel_jacobian = [], []
    for s, (xs, ys, _zs) in enumerate(FEATURES):
        rows, jacobians = [], []
        for a, b, c, sigma, tau, chi in KERNEL_COEFFICIENTS:
            aa = a + xs + theta[0] + sigma * theta[1]
            bb = b + ys + theta[1] + tau * theta[2]
            cc = c + theta[2] + chi * theta[0]
            row = [F(1, 4) + (aa * x + bb * y + cc * xy) / 64 for x, y, xy in FEATURES]
            jac = ([[F(x + chi * xy, 64), F(sigma * x + y, 64), F(tau * y + xy, 64)]
                    for x, y, xy in FEATURES] if derivatives else None)
            same_probability(row)
            require(min(row) >= F(1, 32), 'Uniform positive kernel law')
            if derivatives:
                require(all(sum(jac[i][j] for i in range(4)) == 0 for j in range(3)),
                        'Exactly tangent parameter derivatives')
            rows.append(row); jacobians.append(jac)
        kernels.append(rows); kernel_jacobian.append(jacobians)
    probabilities, jacobian = [], []
    for s in range(4):
        ps, js = [], []
        for a in PORTFOLIOS:
            p = [sum((a[m] * kernels[s][m][i] for m in range(4)), F(0)) for i in range(4)]
            j = ([[sum((a[m] * kernel_jacobian[s][m][i][d] for m in range(4)), F(0))
                   for d in range(3)] for i in range(4)] if derivatives else None)
            same_probability(p)
            require(min(p) >= F(1, 32), 'Actual uniformly positive portfolio mixture law')
            if derivatives:
                require(all(sum(j[i][d] for i in range(4)) == 0 for d in range(3)),
                        'Actual portfolio tangent Jacobian')
            ps.append(p); js.append(j)
        vertices = [PORTFOLIO_WORDS.index(tuple(2 if j == m else 0 for j in range(4))) for m in range(4)]
        require(len({tuple(ps[index]) for index in vertices}) == 4, 'Four portfolio vertices have different actual joint laws')
        probabilities.append(ps); jacobian.append(js)
    nu = [F(1, 4) + sum((theta[d] * F(feature[d], 32) for d in range(3)), F(0))
          for feature in FEATURES]
    initial_jacobian = [[F(x, 32) for x in feature] for feature in FEATURES] if derivatives else None
    same_probability(nu)
    require(min(nu) >= F(5, 32), 'Same shared theta gives a positive fixed-reference soft initial law')
    return {'theta': tuple(theta), 'states': STATES, 'modalities': MODALITIES,
            'reference_input': REFERENCE_INPUT, 'portfolio_words': PORTFOLIO_WORDS, 'portfolios': PORTFOLIOS,
            'modality_kernels': kernels, 'modality_jacobian': kernel_jacobian if derivatives else None,
            'joint_probabilities': probabilities, 'joint_jacobian': jacobian if derivatives else None,
            'nu': nu, 'nu_jacobian': initial_jacobian, 'stop': STOP,
            'flow_fees': FLOW_FEES, 'reset_to': RESET_TO, 'reset_fee': RESET_FEE,
            'h': H, 'rho': RHO, 'lambda': LAMBDA, 'beta': BETA,
            'gamma': GAMMA, 'ranks': (0, 1, 2), 'p_min': F(1, 32),
            'q_min_global': F(73, 3200), 'soft_encoder_min': F(5, 32),
            'parameter_Jacobian_evaluated': derivatives, 'allocation_is_actual_mixture_not_label': True,
            'real_encoder_or_decoder_execution': None}


def flow_action(word):
    return 1 + PORTFOLIO_WORDS.index(tuple(word))


def coverage_policy():
    text = flow_action((2, 0, 0, 0)); audio = flow_action((0, 2, 0, 0))
    mixture = flow_action((1, 1, 0, 0))
    return [[text, audio, mixture, 0], [11, audio, mixture, 0], [11, audio, mixture, 0]]


def legal_actions(rank):
    return list(range(12 if rank else 11))


def action_kind(action):
    return 'Stop' if action == 0 else ('reset' if action == 11 else 'flow')


def value_options(model, rank, state, values, lower, only=None):
    actions = legal_actions(rank) if only is None else [only]
    result = []
    for action in actions:
        require(action in legal_actions(rank), 'Legal fixed rank action')
        if action == 0:
            pair = (STOP[state], STOP[state])
        elif action == 11:
            value = lower[RESET_TO[state]] - RESET_FEE
            pair = (value, value)
        else:
            lo, hi = full_value(model['joint_probabilities'][state][action - 1], values, H, BETA)
            fee = FLOW_FEES[action - 1]
            pair = outward((lo - fee) / ALPHA, (hi - fee) / ALPHA)
        result.append({'action': action, 'kind': action_kind(action), 'interval': pair})
    return result


def enclose(model, policy, label):
    COUNTERS['value_solves'] += 1
    if policy is not None:
        require(len(policy) == 3 and all(len(row) == 4 and all(type(a) is int and a in legal_actions(k) for a in row)
                for k, row in enumerate(policy)), 'Complete fixed policy, not another policy lower')
    layers = []
    for rank in range(3):
        bound = M0 + rank * RESET_FEE
        lo, hi = [-bound] * 4, [F(0)] * 4
        lower_lo = layers[rank - 1]['lower'] if rank else None
        lower_hi = layers[rank - 1]['upper'] if rank else None
        trace = []
        for iteration in range(MAX_SWEEPS):
            guard(); nlo, nhi = [], []
            for state in range(4):
                only = None if policy is None else policy[rank][state]
                low_options = value_options(model, rank, state, lo, lower_lo, only)
                high_options = value_options(model, rank, state, hi, lower_hi, only)
                nlo.append(max(lo[state], max(row['interval'][0] for row in low_options)))
                nhi.append(min(hi[state], max(row['interval'][1] for row in high_options)))
            require(all(-bound <= nlo[s] <= nhi[s] <= 0 for s in range(4)), 'Closed ordered policy/control boxes')
            lo, hi = nlo, nhi
            COUNTERS['sweeps'] += 1
            trace.append({'iteration': iteration + 1, 'lower': lo, 'upper': hi})
            if max(hi[s] - lo[s] for s in range(4)) <= WIDTH:
                break
        else:
            raise ArithmeticError('Finite value enclosure did not reach declared width')
        layers.append({'rank': rank, 'box': (-bound, F(0)), 'iterations': len(trace),
                       'lower': lo, 'upper': hi, 'trace': trace})
    j = (sum((model['nu'][i] * layers[2]['lower'][i] for i in range(4)), F(0)),
         sum((model['nu'][i] * layers[2]['upper'][i] for i in range(4)), F(0)))
    initial = initial_aggregate(model['nu'], layers[2]['lower'], layers[2]['upper'])
    return {'label': label, 'theta': model['theta'], 'policy': policy, 'layers': layers,
            'J_interval': j, 'U_interval': initial['U_interval'], 'initial_gplus': initial,
            'own_lower_rank_values': True, 'nu': model['nu']}


def rank_bound(errors):
    result = []
    for error in errors:
        require(error >= 0, 'Nonnegative uniform rank residual')
        flow = error / (1 - GAMMA)
        result.append(max(flow, result[-1] + error) if result else flow)
    return result


def control_choice(model, label):
    optimal = enclose(model, None, label + ':complete-control')
    candidate = [[(lo + hi) / 2 for lo, hi in zip(layer['lower'], layer['upper'])] for layer in optimal['layers']]
    all_options, policy, full_errors, selected_errors = [], [], [], []
    for rank, values in enumerate(candidate):
        rows, selected, ef, ep = [], [], F(0), F(0)
        for state in range(4):
            options = value_options(model, rank, state, values, candidate[rank - 1] if rank else None)
            action = max(options, key=lambda row: row['interval'][0])['action']
            chosen = next(row['interval'] for row in options if row['action'] == action)
            ml, mh = max(row['interval'][0] for row in options), max(row['interval'][1] for row in options)
            ef = max(ef, abs(values[state] - ml), abs(values[state] - mh))
            ep = max(ep, abs(values[state] - chosen[0]), abs(values[state] - chosen[1]))
            rows.append(options); selected.append(action)
        all_options.append(rows); policy.append(selected); full_errors.append(ef); selected_errors.append(ep)
    deployed = enclose(model, policy, label + ':own-deployed-policy')
    B, P = rank_bound(full_errors), rank_bound(selected_errors)
    loss = (max(F(0), optimal['J_interval'][0] - deployed['J_interval'][1]),
            min(B[2] + P[2], max(F(0), optimal['J_interval'][1] - deployed['J_interval'][0])))
    require(loss[0] <= loss[1], 'Nonempty certified old-control deployment gap')
    u_loss = (max(F(0), optimal['U_interval'][0] - deployed['U_interval'][1]),
              min(B[2] + P[2], max(F(0), optimal['U_interval'][1] - deployed['U_interval'][0])))
    require(u_loss[0] <= u_loss[1], 'Initial Gplus is monotone and one-Lipschitz, giving a separate U policy-loss bound')
    return {'optimal': optimal, 'candidate': candidate, 'complete_options': all_options,
            'selected_policy': policy, 'deployed': deployed, 'full_residuals': full_errors,
            'selected_residuals': selected_errors, 'B': B, 'P': P, 'policy_loss_interval': loss,
            'U_policy_loss_interval': u_loss}


# ---- Initial Gplus profile: next independently reviewable source unit ----

"""Explicit initial risk step; Phi0=id and zero fee, not another time step."""
I_H, I_BETA, I_D = F(1, 2), F(1, 4), F(1)
INITIAL_PARAMETERS = {'h0': I_H, 'beta0': I_BETA, 'Phi0': 'identity',
                      'c0': F(0), 'D0': I_D, 'm0': I_D,
                      'extra_physical_time': F(0), 'q_min_global': F(73, 640),
                      'fixed_preferences': True}


def initial_endpoint(p, values):
    same_probability(p)
    require(len(values) == 4 and all(-F(27, 25) <= v <= 0 for v in values)
            and min(p) >= F(5, 32) and I_BETA * (max(values) - min(values)) < 1,
            'Initial Gplus complete-support domain, independently of the flow clock')
    mean = sum((p[i] * values[i] for i in range(4)), F(0))
    variance = sum((p[i] * (values[i] - mean) ** 2 for i in range(4)), F(0))
    sigma2 = 1 + variance / I_H
    sigma = root_interval(sigma2)
    value = outward(mean + I_H * I_BETA * (1 - sigma[1]),
                    mean + I_H * I_BETA * (1 - sigma[0]))
    return {'values': values, 'mean': mean, 'variance': variance,
            'sigma_squared': sigma2, 'sigma': sigma, 'value_interval': value}


def initial_aggregate(p, lower, upper):
    COUNTERS['initial_value_aggregations'] += 1
    require(len(lower) == len(upper) == 4 and all(lower[i] <= upper[i] for i in range(4)),
            'Own continuation lower and upper values at the initial risk step')
    lo, hi = initial_endpoint(p, lower), initial_endpoint(p, upper)
    value = (lo['value_interval'][0], hi['value_interval'][1])
    require(value[0] <= value[1], 'Monotone initial aggregation encloses one objective')
    return {'parameters': INITIAL_PARAMETERS, 'nu': p,
            'lower_endpoint': lo, 'upper_endpoint': hi, 'U_interval': value,
            'objective': 'U=Gplus(nu,h0,beta0,V_K); Phi0=id,c0=0'}


def initial_boundary(model, evaluated):
    COUNTERS['initial_gradient_assemblies'] += 1
    require(model['parameter_Jacobian_evaluated'] is True
            and evaluated['policy'] is not None,
            'Initial boundary belongs to the same differentiable fixed policy')
    boxes = list(zip(evaluated['layers'][2]['lower'], evaluated['layers'][2]['upper']))
    p, n = model['nu'], model['nu_jacobian']
    require(len(n) == 4 and all(len(row) == 3 for row in n)
            and all(sum((n[i][d] for i in range(4)), F(0)) == 0 for d in range(3)),
            'Exact normalized initial-law tangent, no learned Jacobian substitution')
    require(min(box[0] for box in boxes) >= -F(27, 25)
            and max(box[1] for box in boxes) <= 0 and min(p) >= F(5, 32),
            'Uniform initial complete-support condition holds over the full box')
    detail = local_intervals(p, boxes, I_H, I_BETA)
    q, g = detail['q'], detail['law_g']
    b_hat = [qnearest(midpoint(item)) for item in q]
    gm = [midpoint(item) for item in g]
    a_hat = [sum((n[i][d] * gm[i] for i in range(4)), F(0)) for d in range(3)]
    shifted = [sum((n[i][d] * (gm[i] + F(7, 13)) for i in range(4)), F(0)) for d in range(3)]
    require(shifted == a_hat, 'Initial normalized-law baseline invariance')
    a_interval = [sum_intervals(scalei(n[i][d], subi(g[i], g[0])) for i in range(4))
                  for d in range(3)]
    delta_b = sum((radius_from(q[i], b_hat[i]) for i in range(4)), F(0))
    epsilon_a = sum((radius_from(a_interval[d], a_hat[d]) for d in range(3)), F(0))
    return {'parameters': INITIAL_PARAMETERS, 'nu': p, 'N_exact': n,
            'value_boxes': boxes, 'local_intervals': detail,
            'b0_interval': q, 'a0_interval': a_interval,
            'bhat0': b_hat, 'ahat0': a_hat,
            'delta_b0_l1': delta_b, 'epsilon_a0_l2_upper_by_l1': epsilon_a,
            'baseline_shift': F(7, 13), 'baseline_before': a_hat,
            'baseline_after_shift': shifted,
            'true_b0_mass': F(1), 'approximate_bhat0_mass': sum(b_hat, F(0)),
            'approximate_bhat0_normalization_required': False,
            'delta_nu': F(0), 'delta_N': F(0), 'epsilon_sum': F(0),
            'scope': 'Exact finite synthetic initial law; no real encoder or moving-latent Jacobian'}


def initial_negative_points(risk_point):
    """Two explicit boundary counterexamples, no policy/linear/FD solve."""
    sigma = root_interval(F(3, 2))
    gap = (F(1, 16) / sigma[1], F(1, 16) / sigma[0])
    correct = (F(1, 2) + gap[0], F(1, 2) + gap[1])
    require(gap[0] > 0 and correct[0] > F(1, 2),
            'Using nu in place of q loses a strictly nonzero initial value path')
    require(risk_point['h'] == I_H and risk_point['beta'] == I_BETA
            and risk_point['correct_logit_gradient_interval'][0] > 0,
            'Reuse the exact saved initial-law counterexample at the same initial preferences')
    return {'wrong_seed_point': {'parameters': INITIAL_PARAMETERS,
                'nu': (F(1, 2), F(1, 2)), 'values': (F(-1), F(0)),
                'value_tangent': (F(1), F(0)), 'law_tangent': (F(0), F(0)),
                'sigma_squared': F(3, 2), 'sigma': sigma,
                'correct_derivative_interval': correct,
                'wrong_nu_seed_derivative': F(1, 2),
                'true_minus_wrong_interval': gap, 'wrong_excluded': True},
            'omitted_initial_law_point': {'parameters': INITIAL_PARAMETERS,
                'nu': risk_point['p'], 'values': risk_point['v'],
                'value_tangent': (F(0), F(0)),
                'law_tangent': risk_point['high_logit_tangent'],
                'same_saved_risk_control_reused': True,
                'correct_derivative_interval': risk_point['correct_logit_gradient_interval'],
                'wrong_no_law_derivative': F(0), 'wrong_excluded': True},
            'extra_value_solves': 0, 'extra_linear_solves': 0,
            'scope': 'Two finite boundary counterexamples; separate from actual training-point exclusions'}


# ---- Initial Gplus profile: next independently reviewable source unit ----

"""Concatenate after jl_model.py. Fixed-policy true-gradient error enclosure."""


def linearization_boxes(model, evaluated):
    policy = evaluated['policy']
    require(policy is not None and model['parameter_Jacobian_evaluated'] is True,
            'Differentiate a fixed deployed policy with an explicit Jacobian, never the hard argmax')
    levels = []
    for rank, layer in enumerate(evaluated['layers']):
        boxes = list(zip(layer['lower'], layer['upper']))
        values = [midpoint(box) for box in boxes]
        ai = [[(F(0), F(0)) for _ in range(4)] for _ in range(4)]
        bi = [[(F(0), F(0)) for _ in range(3)] for _ in range(4)]
        ah = [[F(0) for _ in range(4)] for _ in range(4)]
        bh = [[F(0) for _ in range(3)] for _ in range(4)]
        wrong_risk = [[F(0) for _ in range(3)] for _ in range(4)]
        reset = [[F(0) for _ in range(4)] for _ in range(4)]
        local = []
        for state, action in enumerate(policy[rank]):
            row = {'state': state, 'action': action, 'kind': action_kind(action)}
            if action == 11:
                require(rank > 0, 'Actual rank-decreasing reset derivative')
                reset[state][RESET_TO[state]] = F(1)
                row['lower_destination'] = RESET_TO[state]
                row['fee_derivative'] = [F(0)] * 3
            elif action != 0:
                p = model['joint_probabilities'][state][action - 1]
                dp = model['joint_jacobian'][state][action - 1]
                detail = local_intervals(p, boxes, H, BETA)
                q, g = detail['q'], detail['law_g']
                gm = [midpoint(pair) for pair in g]
                before = [sum((gm[i] * dp[i][d] for i in range(4)), F(0)) for d in range(3)]
                shifted = [sum(((gm[i] + F(7, 13)) * dp[i][d] for i in range(4)), F(0)) for d in range(3)]
                require(before == shifted, 'Common law baseline leaves every shared-parameter component unchanged')
                for i in range(4):
                    ai[state][i] = scalei(GAMMA, q[i])
                    ah[state][i] = qnearest(midpoint(ai[state][i]))
                for d in range(3):
                    bi[state][d] = scalei(GAMMA, sum_intervals(scalei(dp[i][d], subi(g[i], g[0]))
                                                              for i in range(4)))
                    bh[state][d] = qnearest(GAMMA * before[d])
                    wrong_risk[state][d] = GAMMA * sum((values[i] * dp[i][d] for i in range(4)), F(0))
                row.update(local_intervals=detail, probability_jacobian=dp,
                           baseline_before=before, baseline_after_shift=shifted,
                           baseline_shift=F(7, 13), risk_omitted_local=wrong_risk[state])
            else:
                row['hard_Stop_derivative'] = [F(0)] * 3
            local.append(row)
        require(all(x >= 0 for row in ah for x in row)
                and max(sum(row, F(0)) for row in ah) < 1,
                'Saved approximate flow matrix remains nonnegative and strictly substochastic')
        matrix = [[F(int(i == j)) - ah[i][j] for j in range(4)] for i in range(4)]
        delta_a = max(sum((radius_from(ai[s][i], ah[s][i]) for i in range(4)), F(0)) for s in range(4))
        delta_b = max(sum((radius_from(bi[s][d], bh[s][d]) for d in range(3)), F(0)) for s in range(4))
        c_b = max(sum((magnitude(bi[s][d]) for d in range(3)), F(0)) for s in range(4))
        levels.append({'rank': rank, 'value_boxes': boxes, 'V_hat': values, 'local_rows': local,
                       'A_interval': ai, 'B_interval': bi, 'A_hat': ah, 'B_hat': bh,
                       'R_exact': reset, 'M_hat': matrix, 'risk_omitted_B': wrong_risk,
                       'delta_A_infinity': delta_a, 'delta_B_row2_upper_by_row1': delta_b,
                       'C_B_row2_upper_by_row1': c_b})
    return levels


def gradient_study(model, evaluated, label):
    guard()
    levels = linearization_boxes(model, evaluated)
    boundary = initial_boundary(model, evaluated)
    b0, initial = boundary['bhat0'], boundary['ahat0']
    forward, forward_rhs = [], []
    for rank, level in enumerate(levels):
        inherited = matmul(level['R_exact'], forward[rank - 1]) if rank else [[F(0)] * 3 for _ in range(4)]
        rhs = [[level['B_hat'][s][d] + inherited[s][d] for d in range(3)] for s in range(4)]
        forward.append(solve_linear(level['M_hat'], rhs)); forward_rhs.append(rhs)
    adjoint = [None] * 3
    rhs_saved, residuals = [None] * 3, [None] * 3
    for rank in range(2, -1, -1):
        rhs = [[x] for x in b0] if rank == 2 else matmul(transpose(levels[rank + 1]['R_exact']),
                                                        [[x] for x in adjoint[rank + 1]])
        solution = solve_linear(transpose(levels[rank]['M_hat']), rhs)
        adjoint[rank] = [row[0] for row in solution]
        rhs_saved[rank] = [row[0] for row in rhs]
        residuals[rank] = [sum((levels[rank]['M_hat'][s][i] * adjoint[rank][s]
                               for s in range(4)), F(0)) - rhs_saved[rank][i] for i in range(4)]
    by_rank = [[sum((level['B_hat'][s][d] * adjoint[rank][s] for s in range(4)), F(0))
                for d in range(3)] for rank, level in enumerate(levels)]
    law = [sum((by_rank[rank][d] for rank in range(3)), F(0)) for d in range(3)]
    ghat = [initial[d] + law[d] for d in range(3)]
    forward_gradient = [initial[d] + sum((b0[s] * forward[2][s][d] for s in range(4)), F(0))
                        for d in range(3)]
    require(ghat == forward_gradient,
            'Exact initial-Gplus forward/adjoint identity uses q seed and normalized-law direct term')
    norms = [sum((abs(x) for x in vector), F(0)) for vector in adjoint]
    saved_residuals = [sum((abs(x) for x in row), F(0)) for row in residuals]
    eta = [saved_residuals[k] + levels[k]['delta_A_infinity'] * norms[k] for k in range(3)]
    ez = [(boundary['delta_b0_l1'] + sum(eta[k:], F(0))) / (1 - GAMMA) for k in range(3)]
    by_rank_error = [levels[k]['delta_B_row2_upper_by_row1'] * norms[k]
                     + levels[k]['C_B_row2_upper_by_row1'] * ez[k] for k in range(3)]
    law_error = sum(by_rank_error, F(0))
    initial_error = boundary['epsilon_a0_l2_upper_by_l1']
    total_error = initial_error + law_error
    gradients = [(g - total_error, g + total_error) for g in ghat]
    wrong_reset = [initial[d] + by_rank[2][d] for d in range(3)]
    wrong_risk = [initial[d] + sum((levels[k]['risk_omitted_B'][s][d] * adjoint[k][s]
                                  for k in range(3) for s in range(4)), F(0)) for d in range(3)]
    wrong_seed = [initial[d] + sum((model['nu'][s] * forward[2][s][d] for s in range(4)), F(0))
                  for d in range(3)]
    wrong_no_initial_law = list(law)
    negatives = []
    for name, wrong in (('omit_reset_lower_ranks', wrong_reset),
                        ('omit_risk_law_term', wrong_risk),
                        ('old_nu_top_seed', wrong_seed),
                        ('omit_initial_law_direct_term', wrong_no_initial_law)):
        exclusion = [abs(wrong[d] - ghat[d]) - total_error for d in range(3)]
        negatives.append({'name': name, 'wrong_stored_gradient': wrong,
                          'distance_from_true_gradient_component_lower': exclusion,
                          'excluded_by_valid_gradient_bound': max(exclusion) > 0})
    old_initial = [sum((model['nu_jacobian'][s][d] * levels[2]['V_hat'][s] for s in range(4)), F(0))
                   for d in range(3)]
    old_boundary_gradient = [old_initial[d] + sum((model['nu'][s] * forward[2][s][d]
                                                  for s in range(4)), F(0)) for d in range(3)]
    return {'label': label, 'theta': model['theta'], 'policy': evaluated['policy'],
            'objective': 'U=Gplus(nu,h0,beta0,V_K); Phi0=id,c0=0',
            'initial_boundary': boundary,
            'levels': levels, 'forward_W': forward, 'forward_rhs': forward_rhs,
            'adjoint_z': adjoint, 'adjoint_rhs': rhs_saved, 'saved_adjoint_residual': residuals,
            'saved_residual_l1': saved_residuals, 'z_hat_l1': norms, 'eta': eta, 'E_z_l1': ez,
            'delta_nu': F(0), 'delta_N': F(0), 'epsilon_sum': F(0),
            'delta_b0_l1': boundary['delta_b0_l1'], 'epsilon_a0_l2_upper_by_l1': initial_error,
            'initial_error': initial_error,
            'rank_gradient_error_upper': by_rank_error, 'law_gradient_error_upper': law_error,
            'epsilon_gradient_l2_upper': total_error, 'gradient_component_intervals': gradients,
            'initial_gradient': initial, 'law_gradient_by_rank': by_rank,
            'law_gradient': law, 'gradient_hat': ghat, 'forward_gradient': forward_gradient,
            'forward_adjoint_equal_exactly': True,
            'law_gradient_nonzero_certified': max(abs(x) for x in law) > law_error,
            'negative_gradients': negatives,
            'old_J_boundary_gradient_of_saved_approximate_system': old_boundary_gradient,
            'old_J_gradient_error_not_claimed_by_U_bound': True,
            'gamma': GAMMA, 'true_adjoint_mass_per_layer_upper': 1 / (1 - GAMMA),
            'true_adjoint_mass_total_upper': 3 / (1 - GAMMA),
            'norm_bounds_use_conservative_row1_for_row2': True,
            'scope': 'True fixed-policy U gradient on this declared finite model, not a learned-world-law guarantee'}




# ---- Initial Gplus profile: next independently reviewable source unit ----

"""Concatenate after jl_adjoint.py. Independent value-only FD and fixed baselines."""


def finite_difference_study(policy, theta, gradient, label):
    """This branch never evaluates a Jacobian, W, z, or a derivative helper."""
    rows = []
    for coordinate in range(3):
        for step in (F(1, 1 << 8), F(1, 1 << 10)):
            plus, minus = list(theta), list(theta)
            plus[coordinate] += step; minus[coordinate] -= step
            plus_model = make_model(plus, derivatives=False)
            minus_model = make_model(minus, derivatives=False)
            require(plus_model['joint_jacobian'] is None and minus_model['joint_jacobian'] is None
                    and plus_model['nu_jacobian'] is None and minus_model['nu_jacobian'] is None,
                    'FD values are generated without evaluating or reading a parameter Jacobian')
            ep = enclose(plus_model, policy, label + ':FD-plus:' + str(coordinate) + ':' + str(step))
            em = enclose(minus_model, policy, label + ':FD-minus:' + str(coordinate) + ':' + str(step))
            quotient = ((ep['U_interval'][0] - em['U_interval'][1]) / (2 * step),
                        (ep['U_interval'][1] - em['U_interval'][0]) / (2 * step))
            old_quotient = ((ep['J_interval'][0] - em['J_interval'][1]) / (2 * step),
                            (ep['J_interval'][1] - em['J_interval'][0]) / (2 * step))
            center = gradient['gradient_hat'][coordinate]
            certified_gap = max(abs(quotient[0] - center), abs(quotient[1] - center))
            certified_gap += gradient['epsilon_gradient_l2_upper']
            rows.append({'coordinate': coordinate, 'step': step,
                         'plus_model': plus_model, 'minus_model': minus_model,
                         'plus_value': ep, 'minus_value': em,
                         'finite_quotient_interval': quotient, 'old_J_finite_quotient_interval': old_quotient,
                         'gradient_interval': gradient['gradient_component_intervals'][coordinate],
                         'pointwise_gap_upper_from_two_valid_intervals': certified_gap,
                         'tolerance': FD_TOLERANCE, 'within_prescribed_tolerance': certified_gap <= FD_TOLERANCE,
                         'uniform_FD_truncation_theorem_claimed': False,
                         'derivative_functions_used_for_value_evaluation': False})
    return {'label': label, 'theta': tuple(theta), 'fixed_policy': policy,
            'objective': 'U=Gplus(nu,h0,beta0,V_K); Phi0=id,c0=0',
            'rows': rows, 'value_evaluations': 12,
            'all_within_tolerance': all(row['within_prescribed_tolerance'] for row in rows),
            'scope': 'Pointwise interval comparison; FD alone does not qualify a true derivative'}


def clipped_negative_control():
    """Fixed support-two KKT example; the law derivative survives q_high=0."""
    t = root_interval(F(399))
    correct = (1 / (2 * t[1]), 1 / (2 * t[0]))
    raw_low = (-2 / t[0], -2 / t[1])
    chain = scalei(F(-1, 4), raw_low)
    require(chain == correct and correct[0] > 0, 'Clipped law-logit gradient has a strictly positive bound')
    finite = []
    for step in (F(1, 1 << 8), F(1, 1 << 10)):
        endpoints = []
        for sign in (1, -1):
            epsilon = sign * step
            p_low = F(1, 2) - epsilon / 4
            p_high = 1 - p_low
            radicand = 401 - 1 / p_low
            require(0 < p_low < 1 and radicand > 0 and radicand >= 1 / (p_low * p_low),
                    'Exact clipped active/inactive KKT for the prescribed probability tangent')
            root = root_interval(radicand)
            endpoints.append({'epsilon': epsilon, 'p': (p_low, p_high), 'q': (F(1), F(0)),
                              't_squared': radicand, 'root_interval': root,
                              'value_interval': (19 - root[1], 19 - root[0])})
        plus, minus = endpoints
        secant = ((plus['value_interval'][0] - minus['value_interval'][1]) / (2 * step),
                  (plus['value_interval'][1] - minus['value_interval'][0]) / (2 * step))
        gap = max(abs(a - b) for a in correct for b in secant)
        finite.append({'step': step, 'endpoints': endpoints, 'finite_quotient_interval': secant,
                       'derivative_vs_quotient_gap_upper': gap,
                       'within_prescribed_tolerance': gap <= FD_TOLERANCE})
    require(all(row['within_prescribed_tolerance'] for row in finite), 'Clipped point value-only FD control')
    return {'h': F(1), 'beta': F(20), 'v': (F(-1), F(0)), 'p': (F(1, 2), F(1, 2)),
            'q': (F(1), F(0)), 't_squared': F(399), 't_interval': t,
            'raw_law_coefficient_intervals': (raw_low, (F(0), F(0))),
            'softmax_Jacobian': ((F(1, 4), F(-1, 4)), (F(-1, 4), F(1, 4))),
            'high_logit_tangent': (F(-1, 4), F(1, 4)), 'correct_high_logit_gradient_interval': correct,
            'wrong_q_masked_logit_gradient': F(0), 'wrong_zero_excluded': correct[0] > 0,
            'value_only_FD': finite,
            'FD_path': 'p(e)=(1/2-e/4,1/2+e/4); same derivative at zero as high logit, not a full softmax path'}


def risk_negative_control():
    """Unclipped nonbalanced law: omitting the risk law term is provably wrong."""
    sigma = root_interval(F(11, 8))
    gap = (F(3, 256) / sigma[1], F(3, 256) / sigma[0])
    correct = (F(3, 16) - gap[1], F(3, 16) - gap[0])
    require(gap[0] > 0 and correct[1] < F(3, 16), 'Ordinary-mean logit gradient is strictly outside the true risk-gradient interval')
    return {'h': F(1, 2), 'beta': F(1, 4), 'p': (F(3, 4), F(1, 4)),
            'v': (F(-1), F(0)), 'mean': F(-3, 4), 'variance': F(3, 16),
            'sigma_squared': F(11, 8), 'sigma_interval': sigma,
            'high_logit_tangent': (F(-3, 16), F(3, 16)),
            'correct_logit_gradient_interval': correct, 'wrong_no_risk_gradient': F(3, 16),
            'wrong_minus_true_interval': gap, 'wrong_no_risk_excluded': True}


def proposed_theta(theta, gradient, sign):
    require(sign in (-1, 1), 'Declared positive or negative proposal only')
    scale = 1 / (2 * max(F(1), max(abs(g) for g in gradient)))
    before_projection = [theta[d] + sign * scale * gradient[d] for d in range(3)]
    projected = [min(F(1), max(F(-1), x)) for x in before_projection]
    actual = [qnearest(x, 20) for x in projected]
    require(all(-1 <= x <= 1 for x in actual), 'Actual quantized parameters and entire convex-box segment are feasible')
    return {'sign': sign, 'scale': scale, 'before_projection': before_projection,
            'projected': projected, 'actual_theta': actual, 'actual_delta': [actual[d] - theta[d] for d in range(3)],
            'quantization': 'floor(x*2^20+1/2)/2^20', 'fixed_common_baseline_theta': tuple(theta)}


def acceptance(new_interval, old_interval):
    gain = (new_interval[0] - old_interval[1], new_interval[1] - old_interval[0])
    return {'new_value_interval': new_interval, 'common_old_value_interval': old_interval,
            'gain_interval': gain, 'decision': 'ACCEPT' if gain[0] > 0 else 'HOLD',
            'strict_lower_over_upper_gate': True}


def one_candidate(proposal, old_control, old_model, label):
    model = make_model(proposal['actual_theta'])
    old_policy = old_control['selected_policy']
    fixed = enclose(model, old_policy, label + ':same-old-policy')
    reselected = control_choice(model, label + ':reselected-control')
    old_j, old_u = old_control['deployed']['J_interval'], old_control['deployed']['U_interval']
    j_gates = {'fixed_policy': acceptance(fixed['J_interval'], old_j),
               'reselected_policy': acceptance(reselected['deployed']['J_interval'], old_j),
               'old_optimal_upper': acceptance(reselected['deployed']['J_interval'], old_control['optimal']['J_interval'])}
    u_gates = {'fixed_policy': acceptance(fixed['U_interval'], old_u),
               'reselected_policy': acceptance(reselected['deployed']['U_interval'], old_u),
               'old_optimal_upper': acceptance(reselected['deployed']['U_interval'], old_control['optimal']['U_interval'])}
    top = fixed['layers'][2]
    held_j = (sum((old_model['nu'][i] * top['lower'][i] for i in range(4)), F(0)),
              sum((old_model['nu'][i] * top['upper'][i] for i in range(4)), F(0)))
    delta_nu = [model['nu'][i] - old_model['nu'][i] for i in range(4)]
    contributions = [scalei(delta_nu[i], (top['lower'][i], top['upper'][i])) for i in range(4)]
    initial_j = sum_intervals(contributions)
    held_j_gate = acceptance(held_j, old_j)
    decomposition_j = addi(held_j_gate['gain_interval'], initial_j)
    direct_j = j_gates['fixed_policy']['gain_interval']
    require(sum(delta_nu, F(0)) == 0 and decomposition_j[0] <= direct_j[0]
            <= direct_j[1] <= decomposition_j[1], 'Signed old-J attribution encloses the direct gain')
    j_attribution = {'old_nu': old_model['nu'], 'new_nu': model['nu'], 'delta_nu': delta_nu,
                     'held_old_initial_J_interval': held_j, 'held_initial_gate': held_j_gate,
                     'signed_initial_state_contribution_intervals': contributions,
                     'signed_initial_contribution_interval': initial_j,
                     'total_gain_decomposition_interval': decomposition_j,
                     'direct_total_gain_interval': direct_j,
                     'identity': 'Jnew-Jold=(nu_old dot Vnew-Jold)+(nu_new-nu_old) dot Vnew',
                     'extra_value_solves': 0, 'extra_FD_evaluations': 0}
    held_initial = initial_aggregate(old_model['nu'], top['lower'], top['upper'])
    held_u = held_initial['U_interval']
    held_u_gate = acceptance(held_u, old_u)
    initial_u = subi(fixed['U_interval'], held_u)
    decomposition_u = addi(held_u_gate['gain_interval'], initial_u)
    direct_u = u_gates['fixed_policy']['gain_interval']
    require(decomposition_u[0] <= direct_u[0] <= direct_u[1] <= decomposition_u[1],
            'Nonlinear initial-risk attribution encloses the direct same-objective gain')
    u_attribution = {'old_nu': old_model['nu'], 'new_nu': model['nu'], 'delta_nu': delta_nu,
                     'held_old_initial_aggregation': held_initial, 'held_initial_gate': held_u_gate,
                     'initial_law_risk_contribution_interval': initial_u,
                     'total_gain_decomposition_interval': decomposition_u,
                     'direct_total_gain_interval': direct_u,
                     'identity': 'Unew-Uold=(Gplus(nu_old,Vnew)-Uold)+(Gplus(nu_new,Vnew)-Gplus(nu_old,Vnew))',
                     'linear_delta_nu_dot_V_not_used_for_U': True,
                     'extra_initial_aggregations': 1, 'extra_value_solves': 0, 'extra_FD_evaluations': 0}
    changed_rows = sum(model['joint_probabilities'][s][a] != old_model['joint_probabilities'][s][a]
                       for s in range(4) for a in range(10))
    return {'label': label, 'proposal': proposal, 'proposal_gradient_objective': 'U', 'model': model,
            'fixed_policy_evaluation': fixed, 'reselected_control': reselected,
            'new_U_gates': u_gates, 'old_J_gates': j_gates,
            'fixed_policy_U_gain_attribution': u_attribution,
            'fixed_policy_J_gain_attribution': j_attribution,
            'both_fixed_policy_objectives_strictly_improve':
                u_gates['fixed_policy']['decision'] == j_gates['fixed_policy']['decision'] == 'ACCEPT',
            'diagnostic_attributions_must_accept': False,
            'real_encoder_abstraction_consistency_proved': False,
            'changed_joint_probability_rows': changed_rows,
            'smooth_step_bound': None, 'verified_global_gradient_L': None,
            'gate_scope': 'Same continuation hard quality/fees/reference; U and old J remain distinct fixed objectives'}


def progress(stream, label):
    body = (json.dumps({'phase': label, 'elapsed_ns': time.monotonic_ns() - START_NS,
                        'counters': COUNTERS}, sort_keys=True, separators=(',', ':')) + '\n').encode()
    require(stream.tell() + len(body) <= 64 << 10, 'Bounded progress log')
    stream.write(body); stream.flush(); os.fsync(stream.fileno())
    sync_current_directory()


def sync_current_directory():
    fd = os.open('.', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def experiment(progress_stream):
    theta = (F(0), F(0), F(0))
    model = make_model(theta)
    PARTIAL['reference_model'] = model
    old_control = control_choice(model, 'baseline')
    PARTIAL['common_baseline_control'] = old_control
    progress(progress_stream, 'baseline_control_and_own_deployment_complete')
    training_gradient = gradient_study(model, old_control['deployed'], 'baseline-deployment')
    PARTIAL['baseline_training_gradient'] = training_gradient
    require(training_gradient['law_gradient_nonzero_certified'],
            'A real joint-law gradient survives baseline control; soft encoder alone is insufficient')
    coverage = enclose(model, coverage_policy(), 'coverage-fixed-policy')
    PARTIAL['coverage_policy_value'] = coverage
    coverage_gradient = gradient_study(model, coverage, 'coverage-fixed-policy')
    PARTIAL['coverage_policy_gradient'] = coverage_gradient
    require(any(row['kind'] == 'reset' for level in coverage_gradient['levels'] for row in level['local_rows'])
            and all(any(row['kind'] == 'flow' for row in level['local_rows']) for level in coverage_gradient['levels']),
            'Real rank-decreasing reset and nonzero-law flow rows are present')
    require(all(row['excluded_by_valid_gradient_bound'] for row in coverage_gradient['negative_gradients'][:2]),
            'Omitting real reset propagation or the risk law term is actually rejected')
    progress(progress_stream, 'two_fixed_policy_gradients_and_valid_error_bounds_complete')
    fd_primary = finite_difference_study(old_control['selected_policy'], theta, training_gradient, 'primary')
    PARTIAL['FD_primary'] = fd_primary
    progress(progress_stream, 'primary_value_only_FD_complete')
    fd_coverage = finite_difference_study(coverage_policy(), theta, coverage_gradient, 'coverage')
    PARTIAL['FD_coverage'] = fd_coverage
    require(fd_primary['all_within_tolerance'] and fd_coverage['all_within_tolerance'],
            'Independent value-only finite differences agree within the fixed declared tolerance')
    progress(progress_stream, 'coverage_value_only_FD_complete')
    clipped = clipped_negative_control()
    omitted_risk_point = risk_negative_control()
    PARTIAL['q_zero_law_logit_control'] = clipped
    PARTIAL['risk_gradient_control'] = omitted_risk_point
    initial_controls = initial_negative_points(omitted_risk_point)
    PARTIAL['initial_boundary_negative_points'] = initial_controls
    candidates = []
    PARTIAL['candidates'] = candidates
    for sign, label in ((1, 'positive_gradient'), (-1, 'negative_gradient_control')):
        proposal = proposed_theta(theta, training_gradient['gradient_hat'], sign)
        candidates.append(one_candidate(proposal, old_control, model, label))
        progress(progress_stream, label + '_both_objectives_all_gates_complete')
    zero = {'label': 'zero_update_control', 'theta': theta,
            'same_old_policy_J_gate': acceptance(old_control['deployed']['J_interval'], old_control['deployed']['J_interval']),
            'same_old_policy_U_gate': acceptance(old_control['deployed']['U_interval'], old_control['deployed']['U_interval']),
            'new_value_evaluations': 0, 'same_saved_evaluation_reused_explicitly': True}
    require(zero['same_old_policy_J_gate']['decision'] == zero['same_old_policy_U_gate']['decision'] == 'HOLD', 'Zero update cannot pass a strict gain gate')
    PARTIAL['zero_update'] = zero
    require(COUNTERS['value_solves'] == 33 and COUNTERS['law_tables'] == 27
            and COUNTERS['linear_solves'] == 12
            and COUNTERS['initial_value_aggregations'] == 35 and COUNTERS['initial_gradient_assemblies'] == 2
            and COUNTERS['sweeps'] <= 19008 and COUNTERS['flow_evaluations'] <= 276840
            and COUNTERS['square_root_enclosures'] <= 276969,
            'Complete fixed workload, including both bad-gradient controls and all candidate/FD branches')
    return {'schema': 'ndu.initial-gplus-joint-law.actual.v1', 'passed': True,
            'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'reference_model': model, 'common_baseline_control': old_control,
            'baseline_training_gradient': training_gradient,
            'coverage_policy_value': coverage, 'coverage_policy_gradient': coverage_gradient,
            'FD_primary': fd_primary, 'FD_coverage': fd_coverage,
            'q_zero_law_logit_control': clipped, 'risk_gradient_control': omitted_risk_point,
            'initial_boundary_negative_points': initial_controls, 'initial_parameters': INITIAL_PARAMETERS,
            'old_c886_actual_reclassified': False,
            'candidates': candidates, 'zero_update': zero,
            'all_candidates_share_same_old_parameter_reference_input_quality_and_fees': True,
            'precision_bits': BITS, 'width_goal': WIDTH, 'fd_tolerance': FD_TOLERANCE,
            'max_sweeps_per_layer': MAX_SWEEPS, 'work_budget_ns': WORK_NS,
            'counters': dict(COUNTERS), 'elapsed_work_ns': time.monotonic_ns() - START_NS,
            'operator_identity': 'Continuation G+ h=1/2,rho=1,lambda=0,beta=1/4; initial G+ h0=1/2,beta0=1/4,Phi0=id,c0=0',
            'reference_defined_law_error': F(0), 'real_world_law_error': None,
            'trained_objects': 'three shared finite-law/synthetic-initial parameters under U; finite policy reselection',
            'scope': 'Four synthetic joint-quality states and ten real mixture-law portfolios; separate initial-risk U and outer-expectation J',
            'real_multimodal_encoder_decoder': None, 'learned_world_law_truth': None,
            'ordinary_paid_J_adoption': False, 'neural_actor_trained': None,
            'parameter_space_global_optimality_claimed': False, 'HIA_actual': None}


def main():
    passed = False; error = None; result_pin = None; logical_pin = None; preservation_errors = []
    report = None
    with Path('IGP_PROGRESS.jsonl').open('xb') as stream:
        try:
            progress(stream, 'started')
            report = experiment(stream)
            guard()
            passed = True
        except Exception as exc:
            error = {'class': type(exc).__name__, 'message': str(exc)[:4000]}
            report = {'schema': 'ndu.initial-gplus-joint-law.failed-prefix.v1',
                      'passed': False, 'error': error, 'complete_available_partial': PARTIAL,
                      'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                      'counters': dict(COUNTERS), 'elapsed_work_ns': time.monotonic_ns() - START_NS}
        try:
            raw = (json.dumps(json_safe(report), sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
            require(len(raw) <= 24 << 20, 'Bounded complete logical result')
            compressed = gzip.compress(raw, compresslevel=6, mtime=0)
            require(len(compressed) <= 4 << 20, 'Bounded complete compressed actual result')
            with Path('INITIAL_GPLUS_ACTUAL.json.gz').open('xb') as output:
                output.write(compressed); output.flush(); os.fsync(output.fileno())
            sync_current_directory()
            require(Path('INITIAL_GPLUS_ACTUAL.json.gz').read_bytes() == compressed, 'Complete result file readback')
            result_pin = {'path': 'INITIAL_GPLUS_ACTUAL.json.gz', 'bytes': len(compressed),
                          'sha256': hashlib.sha256(compressed).hexdigest()}
            logical_pin = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
            progress(stream, 'all_originals_written' if passed else 'failed_prefix_written')
        except Exception as exc:
            passed = False
            preservation_errors.append({'class': type(exc).__name__, 'message': str(exc)[:4000]})
        finally:
            progress_bytes = Path('IGP_PROGRESS.jsonl').read_bytes()
            require(len(progress_bytes) == stream.tell() and len(progress_bytes) <= 64 << 10,
                    'Complete bounded progress file readback')
            state = {'schema': 'ndu.initial-gplus-joint-law-process.v1', 'passed': passed, 'error': error,
                     'artifact': result_pin, 'logical_result': logical_pin,
                     'progress': {'path': 'IGP_PROGRESS.jsonl', 'bytes': len(progress_bytes),
                                  'sha256': hashlib.sha256(progress_bytes).hexdigest()},
                     'counters': COUNTERS, 'elapsed_ns': time.monotonic_ns() - START_NS,
                     'preservation_errors': preservation_errors,
                     'scope': 'Actual finite synthetic law training only; model/world-law/decoder qualifications separate',
                     'platform_admission': None}
            body = (json.dumps(state, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
            with Path('IGP_PROCESS.json').open('xb') as output:
                output.write(body); output.flush(); os.fsync(output.fileno())
            sync_current_directory()
            require(Path('IGP_PROCESS.json').read_bytes() == body, 'Complete process file readback')
    print(body.decode(), end='', flush=True)
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
