"""Independent saved arithmetic only; never imports or executes the producer."""
from fractions import Fraction as Q
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import time
import zlib

READER_START = time.monotonic_ns()
RELATIONS = 0
NODES = 0
MAX_WORD_BITS = 8192
EXPECTED_COUNTS = {'value_solves': 0, 'law_tables': 0, 'linear_solves': 0,
                   'flow_evaluations': 0, 'sweeps': 0, 'square_root_enclosures': 0,
                   'initial_value_aggregations': 0, 'initial_gradient_assemblies': 0}


def insist(condition, label):
    global RELATIONS
    RELATIONS += 1
    if not condition:
        raise ValueError(label)
    if RELATIONS > 4000000 or (RELATIONS % 128 == 0
            and time.monotonic_ns() - READER_START >= 240 * 10**9):
        raise TimeoutError('Finite saved-relation work budget')


def exact(value, expected, label):
    insist(type(value) is type(expected) and value == expected, label)


def equal(value, expected, label):
    """Structural equality after rational-word decoding; tuple/list both arrays."""
    if type(expected) in (list, tuple):
        insist(type(value) is list and len(value) == len(expected), label + ':array')
        for i, item in enumerate(expected):
            equal(value[i], item, label + ':' + str(i))
    elif type(expected) is dict:
        insist(type(value) is dict and set(value) == set(expected), label + ':keys')
        for key, item in expected.items():
            equal(value[key], item, label + ':' + key)
    else:
        exact(value, expected, label)


def integer_token(token):
    if len(token) > 32:
        raise ValueError('Bounded non-rational JSON integer')
    return int(token)


def reject_float(_token):
    raise ValueError('No floating-point scientific JSON')


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON member')
        result[key] = value
    return result


def load_json(raw):
    return json.loads(raw.decode('utf-8'), parse_int=integer_token,
                      parse_float=reject_float, parse_constant=reject_float,
                      object_pairs_hook=unique_object)


def decode(value, depth=0):
    global NODES
    NODES += 1
    insist(depth <= 48 and NODES <= 600000, 'Finite complete result tree')
    if type(value) is dict and set(value) == {'n', 'd'}:
        n, d = value['n'], value['d']
        insist(type(n) is str and type(d) is str and 1 <= len(n) <= 2468
                and 1 <= len(d) <= 2467, 'Bounded rational decimal words')
        insist((n == '0' or (n.lstrip('-').isascii() and n.lstrip('-').isdigit()
                and not n.lstrip('-').startswith('0') and n.count('-') <= 1
                and ('-' not in n or n.startswith('-'))))
                and d.isascii() and d.isdigit() and not d.startswith('0'), 'Canonical rational syntax')
        ni, di = int(n), int(d)
        insist(max(abs(ni).bit_length(), di.bit_length()) <= MAX_WORD_BITS, 'Rational bit bound')
        result = Q(ni, di)
        insist(result.numerator == ni and result.denominator == di, 'Reduced exact rational')
        return result
    if type(value) is dict:
        return {key: decode(item, depth + 1) for key, item in value.items()}
    if type(value) is list:
        return [decode(item, depth + 1) for item in value]
    insist(value is None or type(value) in (str, int, bool), 'Allowed saved scalar')
    return value


def qa(a, b):
    return (a[0] + b[0], a[1] + b[1])


def qs(a, b):
    return (a[0] - b[1], a[1] - b[0])


def qm(a, b):
    values = [x * y for x in a for y in b]
    return (min(values), max(values))


def qc(c, a):
    return (c * a[0], c * a[1]) if c >= 0 else (c * a[1], c * a[0])


def qd(a, b):
    insist(0 < b[0] <= b[1], 'Positive interval denominator')
    return qm(a, (1 / b[1], 1 / b[0]))


def qsq(a):
    return (Q(0) if a[0] <= 0 <= a[1] else min(a[0]**2, a[1]**2),
            max(a[0]**2, a[1]**2))


def qsum(items):
    out = (Q(0), Q(0))
    for item in items:
        out = qa(out, item)
    return out


def mid(pair):
    return (pair[0] + pair[1]) / 2


def nearest(value, bits=72):
    shifted = value * (1 << bits) + Q(1, 2)
    return Q(shifted.numerator // shifted.denominator, 1 << bits)


def pair(value, label):
    insist(type(value) is list and len(value) == 2 and all(type(x) is Q for x in value)
            and value[0] <= value[1], label)
    return value


def root_bounds(saved, radicand, label):
    lo, hi = pair(saved, label)
    insist(0 <= lo <= hi and lo * lo <= radicand <= hi * hi
            and hi - lo <= Q(1, 1 << 72), label + ':exact-squares')


def vector(value, n, label):
    insist(type(value) is list and len(value) == n and all(type(x) is Q for x in value), label)


def matrix(value, rows, columns, label):
    insist(type(value) is list and len(value) == rows, label + ':rows')
    for row in value:
        vector(row, columns, label + ':row')


def bounded_file(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        insist(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and 0 <= before.st_size <= cap, 'Single-link bounded original file')
        chunks = []
        while True:
            block = os.read(fd, 65536)
            if not block:
                break
            chunks.append(block)
            insist(sum(map(len, chunks)) <= cap, 'Bounded source read')
        after = os.fstat(fd)
        token = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_nlink)
        insist(token(before) == token(after), 'Original file token unchanged through complete EOF')
        raw = b''.join(chunks)
        insist(len(raw) == before.st_size, 'Complete original file size')
        return raw, {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
                     'token': list(token(before))}
    finally:
        os.close(fd)


def bounded_gzip(raw):
    inflater = zlib.decompressobj(16 + zlib.MAX_WBITS)
    expanded = bytearray()
    cap = 24 << 20
    for offset in range(0, len(raw), 65536):
        expanded.extend(inflater.decompress(raw[offset:offset + 65536], cap + 1 - len(expanded)))
        insist(len(expanded) <= cap and not inflater.unconsumed_tail, 'Bounded single gzip expansion')
    expanded.extend(inflater.flush(cap + 1 - len(expanded)))
    insist(len(expanded) <= cap and inflater.eof and not inflater.unused_data
            and not inflater.unconsumed_tail, 'Complete gzip EOF; no concatenated or trailing streams')
    return bytes(expanded)


# ---- Initial Gplus profile: next independently reviewable source unit ----

"""Independent exact probability and value-bound checks, without a value solver."""
R_STATES = ['0000', '1010', '0101', '1111']
R_FEATURES = [(-1, -1, 1), (1, -1, -1), (-1, 1, -1), (1, 1, 1)]
R_COEFF = [(4, 1, 1, 1, 1, 1), (1, 4, -1, -1, 1, -1),
           (-2, 1, 2, 1, -1, -1), (1, -2, -2, -1, -1, 1)]
R_WORDS = [(a, b, c, 2-a-b-c) for a in range(3) for b in range(3-a) for c in range(3-a-b)]
R_PORTFOLIOS = [[Q(n, 2) for n in row] for row in R_WORDS]
R_FEES = [sum((a[m] * Q(51+m, 1000) for m in range(4)), Q(0)) for a in R_PORTFOLIOS]
R_STOP, R_DEST = [Q(-1), Q(-2, 5), Q(-3, 5), Q(0)], [2, 3, 0, 0]
R_H, R_BETA, R_ALPHA, R_GAMMA = Q(1, 2), Q(1, 4), Q(3, 2), Q(2, 3)
R_WIDTH, R_FD_TOL = Q(1, 1 << 48), Q(1, 1 << 20)


def model_check(model, theta, derivatives):
    EXPECTED_COUNTS['law_tables'] += 1
    vector(model['theta'], 3, 'Three exact shared parameters')
    equal(model['theta'], theta, 'Exact expected parameter point')
    insist(all(-1 <= x <= 1 for x in theta), 'Full parameter box')
    equal(model['states'], R_STATES, 'Joint quality states')
    equal(model['modalities'], ['text', 'audio', 'image', 'video'], 'Modality coordinate order')
    equal(model['reference_input'], {'name': 'fixed_synthetic_joint_quality_reference_v1',
          'features': (1, 1, 1), 'targets': R_STATES,
          'scope': 'Finite quality simulator; no real multimodal encoder or decoder'}, 'Same fixed input')
    equal(model['portfolio_words'], R_WORDS, 'All ten simplex words')
    equal(model['portfolios'], R_PORTFOLIOS, 'Actual simplex fractions')
    kernels, jacobians = [], []
    for xs, ys, _xy in R_FEATURES:
        rows, js = [], []
        for a, b, c, sigma, tau, chi in R_COEFF:
            aa, bb, cc = a+xs+theta[0]+sigma*theta[1], b+ys+theta[1]+tau*theta[2], c+theta[2]+chi*theta[0]
            rows.append([Q(1, 4)+(aa*x+bb*y+cc*xy)/64 for x, y, xy in R_FEATURES])
            if derivatives:
                js.append([[Q(x+chi*xy, 64), Q(sigma*x+y, 64), Q(tau*y+xy, 64)] for x, y, xy in R_FEATURES])
        kernels.append(rows); jacobians.append(js)
    equal(model['modality_kernels'], kernels, 'Every saved kernel probability')
    equal(model['modality_jacobian'], jacobians if derivatives else None, 'Full or deliberately absent Jacobian')
    expected_p, expected_dp = [], []
    for s in range(4):
        rows, js = [], []
        for a in R_PORTFOLIOS:
            p = [sum((a[m]*kernels[s][m][i] for m in range(4)), Q(0)) for i in range(4)]
            insist(min(p) >= Q(1, 32) and sum(p, Q(0)) == 1, 'Actual joint-law normalization and positive bound')
            rows.append(p)
            if derivatives:
                j = [[sum((a[m]*jacobians[s][m][i][d] for m in range(4)), Q(0)) for d in range(3)] for i in range(4)]
                insist(all(sum((j[i][d] for i in range(4)), Q(0)) == 0 for d in range(3)), 'Exact tangent Jacobian')
                js.append(j)
        vertices = [R_WORDS.index(tuple(2 if j == m else 0 for j in range(4))) for m in range(4)]
        insist(len({tuple(rows[i]) for i in vertices}) == 4, 'Four actual vertex laws differ')
        expected_p.append(rows); expected_dp.append(js)
    equal(model['joint_probabilities'], expected_p, 'Complete four by ten by four laws')
    equal(model['joint_jacobian'], expected_dp if derivatives else None, 'Joint Jacobian source scope')
    nu = [Q(1, 4)+sum((theta[d]*Q(f[d], 32) for d in range(3)), Q(0)) for f in R_FEATURES]
    insist(min(nu) >= Q(5, 32) and sum(nu, Q(0)) == 1, 'Exact soft initial law')
    equal(model['nu'], nu, 'Soft initial law uses same theta')
    equal(model['nu_jacobian'], [[Q(x, 32) for x in row] for row in R_FEATURES] if derivatives else None, 'Initial Jacobian')
    for key, expected in {'stop': R_STOP, 'flow_fees': R_FEES, 'reset_to': R_DEST, 'reset_fee': Q(1, 25),
             'h': R_H, 'rho': Q(1), 'lambda': Q(0), 'beta': R_BETA, 'gamma': R_GAMMA, 'ranks': (0, 1, 2),
             'p_min': Q(1, 32), 'q_min_global': Q(73, 3200), 'soft_encoder_min': Q(5, 32),
             'parameter_Jacobian_evaluated': derivatives, 'allocation_is_actual_mixture_not_label': True,
             'real_encoder_or_decoder_execution': None}.items():
        equal(model[key], expected, 'Fixed model field:' + key)


def flow_relation(p, values, fee, bound, direction):
    """Compare T(v) with a rational bound by squaring; no root/iteration solve."""
    mean = sum((p[i]*values[i] for i in range(4)), Q(0))
    variance = sum((p[i]*(values[i]-mean)**2 for i in range(4)), Q(0))
    radicand = 1+variance/R_H
    d = mean+R_H*R_BETA-fee-R_ALPHA*bound
    square = (R_H*R_BETA)**2*radicand
    if direction == 'ge':
        return d >= 0 and d*d >= square
    insist(direction == 'le', 'Declared exact value comparison direction')
    return d <= 0 or d*d <= square


def action_relation(model, rank, state, action, values, lower, bound, direction):
    if action == 0:
        target = R_STOP[state]
    elif action == 11:
        insist(rank > 0 and lower is not None, 'Rank-decreasing reset only')
        target = lower[R_DEST[state]]-Q(1, 25)
    else:
        insist(1 <= action <= 10, 'Whole flow action set')
        return flow_relation(model['joint_probabilities'][state][action-1], values, R_FEES[action-1], bound, direction)
    return target >= bound if direction == 'ge' else target <= bound


def policy_check(policy):
    insist(type(policy) is list and len(policy) == 3, 'All fixed-policy ranks')
    for k, row in enumerate(policy):
        insist(type(row) is list and len(row) == 4 and all(type(a) is int
                and 0 <= a < (12 if k else 11) for a in row), 'Legal complete fixed policy')


def value_check(model, saved, policy, label):
    EXPECTED_COUNTS['value_solves'] += 1
    equal(saved['label'], label, 'Value evaluation label')
    equal(saved['theta'], model['theta'], 'Value/model parameter identity')
    equal(saved['policy'], policy, 'This value uses its own declared policy')
    equal(saved['nu'], model['nu'], 'Same initial law in scalar J')
    exact(saved['own_lower_rank_values'], True, 'Own-policy lower-rank evaluation')
    if policy is not None:
        policy_check(policy)
    insist(type(saved['layers']) is list and len(saved['layers']) == 3, 'All three value layers')
    for rank, layer in enumerate(saved['layers']):
        exact(layer['rank'], rank, 'Value rank order')
        bound = Q(1)+rank*Q(1, 25)
        equal(layer['box'], (-bound, Q(0)), 'Closed rank box')
        traces = layer['trace']
        insist(type(traces) is list and 1 <= len(traces) <= 192, 'Finite complete value trace')
        exact(layer['iterations'], len(traces), 'Iteration count')
        previous_lo, previous_hi = [-bound]*4, [Q(0)]*4
        lower_lo = saved['layers'][rank-1]['lower'] if rank else None
        lower_hi = saved['layers'][rank-1]['upper'] if rank else None
        for index, row in enumerate(traces):
            equal(row['iteration'], index+1, 'Trace order')
            lo, hi = row['lower'], row['upper']
            vector(lo, 4, 'Complete lower values'); vector(hi, 4, 'Complete upper values')
            insist(all(-bound <= previous_lo[s] <= lo[s] <= hi[s] <= previous_hi[s] <= 0 for s in range(4)),
                    'Monotone closed saved trace')
            for s in range(4):
                actions = range(12 if rank else 11) if policy is None else [policy[rank][s]]
                insist(any(action_relation(model, rank, s, a, lo, lower_lo, lo[s], 'ge') for a in actions),
                        'Saved lower is a true Bellman or fixed-policy subsolution')
                insist(all(action_relation(model, rank, s, a, hi, lower_hi, hi[s], 'le') for a in actions),
                        'Saved upper is a true Bellman or fixed-policy supersolution')
            previous_lo, previous_hi = lo, hi
        equal(layer['lower'], previous_lo, 'Final lower equals full trace tail')
        equal(layer['upper'], previous_hi, 'Final upper equals full trace tail')
        insist(max(previous_hi[s]-previous_lo[s] for s in range(4)) <= R_WIDTH, 'Declared final interval width')
        EXPECTED_COUNTS['sweeps'] += len(traces)
        flows = 40 if policy is None else sum(1 <= a <= 10 for a in policy[rank])
        EXPECTED_COUNTS['flow_evaluations'] += 2*flows*len(traces)
    top = saved['layers'][2]
    j = (sum((model['nu'][s]*top['lower'][s] for s in range(4)), Q(0)),
         sum((model['nu'][s]*top['upper'][s] for s in range(4)), Q(0)))
    equal(saved['J_interval'], j, 'Exact old-J aggregation from own saved values')
    initial_aggregate_check(saved['initial_gplus'], model['nu'], top['lower'], top['upper'])
    equal(saved['U_interval'], saved['initial_gplus']['U_interval'], 'Separate initial-risk U from same continuation values')


def rank_error(errors):
    out = []
    for e in errors:
        insist(type(e) is Q and e >= 0, 'Uniform nonnegative residual')
        out.append(max(e/(1-R_GAMMA), out[-1]+e) if out else e/(1-R_GAMMA))
    return out


def control_check(model, saved, label):
    value_check(model, saved['optimal'], None, label+':complete-control')
    candidate = [[mid((l, u)) for l, u in zip(level['lower'], level['upper'])] for level in saved['optimal']['layers']]
    equal(saved['candidate'], candidate, 'Candidate from saved optimal enclosure')
    all_options = saved['complete_options']
    insist(type(all_options) is list and len(all_options) == 3, 'Complete options at all ranks')
    policy, full_errors, selected_errors = [], [], []
    for k in range(3):
        insist(type(all_options[k]) is list and len(all_options[k]) == 4, 'Options for every state')
        selected, ef, ep = [], Q(0), Q(0)
        for s in range(4):
            options = all_options[k][s]
            insist(type(options) is list and len(options) == (12 if k else 11), 'Stop and all flow/reset options')
            for action, row in enumerate(options):
                equal(row['action'], action, 'Complete deterministic action order')
                equal(row['kind'], 'Stop' if action == 0 else ('reset' if action == 11 else 'flow'), 'Action kind')
                lo, hi = pair(row['interval'], 'Saved option interval')
                lower = candidate[k-1] if k else None
                insist(action_relation(model, k, s, action, candidate[k], lower, lo, 'ge')
                        and action_relation(model, k, s, action, candidate[k], lower, hi, 'le'),
                        'Saved option encloses exact G+/Stop/reset value')
            action = max(range(len(options)), key=lambda i: options[i]['interval'][0])
            chosen = options[action]['interval']
            selected.append(action)
            ml, mh = max(row['interval'][0] for row in options), max(row['interval'][1] for row in options)
            ef = max(ef, abs(candidate[k][s]-ml), abs(candidate[k][s]-mh))
            ep = max(ep, abs(candidate[k][s]-chosen[0]), abs(candidate[k][s]-chosen[1]))
            EXPECTED_COUNTS['flow_evaluations'] += 10
        policy.append(selected); full_errors.append(ef); selected_errors.append(ep)
    equal(saved['selected_policy'], policy, 'Lower-bound greedy selection and deterministic ties')
    equal(saved['full_residuals'], full_errors, 'Complete option residuals')
    equal(saved['selected_residuals'], selected_errors, 'Actual selected-policy residuals')
    b, p = rank_error(full_errors), rank_error(selected_errors)
    equal(saved['B'], b, 'Finite-rank candidate error recurrence')
    equal(saved['P'], p, 'Finite-rank deployed-policy error recurrence')
    value_check(model, saved['deployed'], policy, label+':own-deployed-policy')
    optimal, deployed = saved['optimal']['J_interval'], saved['deployed']['J_interval']
    loss = (max(Q(0), optimal[0]-deployed[1]), min(b[2]+p[2], max(Q(0), optimal[1]-deployed[0])))
    insist(loss[0] <= loss[1], 'Nonempty loss enclosure')
    equal(saved['policy_loss_interval'], loss, 'Own deployed policy old-J loss')
    ou, du = saved['optimal']['U_interval'], saved['deployed']['U_interval']
    u_loss = (max(Q(0), ou[0]-du[1]), min(b[2]+p[2], max(Q(0), ou[1]-du[0])))
    insist(u_loss[0] <= u_loss[1], 'Nonempty U policy-loss enclosure')
    equal(saved['U_policy_loss_interval'], u_loss, 'Monotone one-Lipschitz initial Gplus policy-loss bound')


# ---- Initial Gplus profile: next independently reviewable source unit ----

"""Independent saved initial-risk values and Jacobian/error bounds; no roots solved."""
R_I_H, R_I_BETA = Q(1, 2), Q(1, 4)
R_INITIAL_PARAMETERS = {'h0': R_I_H, 'beta0': R_I_BETA, 'Phi0': 'identity',
                        'c0': Q(0), 'D0': Q(1), 'm0': Q(1),
                        'extra_physical_time': Q(0), 'q_min_global': Q(73, 640),
                        'fixed_preferences': True}
R_INITIAL_OBJECTIVE = 'U=Gplus(nu,h0,beta0,V_K); Phi0=id,c0=0'


def outward_saved_pair(lo, hi):
    def floor_word(x):
        value = x * (1 << 72)
        return Q(value.numerator // value.denominator, 1 << 72)
    insist(lo <= hi, 'Ordered exact saved initial value')
    return (floor_word(lo), -floor_word(-hi))


def initial_endpoint_check(saved, p, values):
    vector(p, 4, 'Four exact initial masses'); vector(values, 4, 'Four own continuation endpoint values')
    insist(min(p) >= Q(5, 32) and sum(p, Q(0)) == 1
            and all(-Q(27, 25) <= v <= 0 for v in values)
            and R_I_BETA*(max(values)-min(values)) < 1,
            'Proved initial complete-support domain over the full parameter/value box')
    mean = sum((p[i]*values[i] for i in range(4)), Q(0))
    variance = sum((p[i]*(values[i]-mean)**2 for i in range(4)), Q(0))
    sigma2 = 1+variance/R_I_H
    root_bounds(saved['sigma'], sigma2, 'Initial endpoint sqrt by saved exact squares')
    sigma = saved['sigma']
    value = outward_saved_pair(mean+R_I_H*R_I_BETA*(1-sigma[1]),
                               mean+R_I_H*R_I_BETA*(1-sigma[0]))
    equal(saved, {'values': values, 'mean': mean, 'variance': variance,
                  'sigma_squared': sigma2, 'sigma': sigma, 'value_interval': value},
          'Complete initial endpoint identity and outward value enclosure')
    EXPECTED_COUNTS['square_root_enclosures'] += 1


def initial_aggregate_check(saved, p, lower, upper):
    EXPECTED_COUNTS['initial_value_aggregations'] += 1
    equal(saved['parameters'], R_INITIAL_PARAMETERS, 'Initial operator has independent fixed preferences and no discount')
    equal(saved['nu'], p, 'Actual initial law is bound to this endpoint')
    insist(len(lower) == len(upper) == 4 and all(lower[i] <= upper[i] for i in range(4)),
            'Own continuation monotone initial endpoints')
    initial_endpoint_check(saved['lower_endpoint'], p, lower)
    initial_endpoint_check(saved['upper_endpoint'], p, upper)
    u = (saved['lower_endpoint']['value_interval'][0], saved['upper_endpoint']['value_interval'][1])
    insist(u[0] <= u[1], 'Initial monotone value interval')
    equal(saved, {'parameters': R_INITIAL_PARAMETERS, 'nu': p,
                  'lower_endpoint': saved['lower_endpoint'], 'upper_endpoint': saved['upper_endpoint'],
                  'U_interval': u, 'objective': R_INITIAL_OBJECTIVE}, 'Complete U aggregation schema and identity')


def initial_boundary_check(model, evaluated, saved):
    EXPECTED_COUNTS['initial_gradient_assemblies'] += 1
    exact(model['parameter_Jacobian_evaluated'], True, 'Actual initial Jacobian is present')
    insist(evaluated['policy'] is not None, 'Initial derivative uses a fixed policy')
    p, n = model['nu'], model['nu_jacobian']
    matrix(n, 4, 3, 'Complete exact initial Jacobian')
    insist(all(sum((n[i][d] for i in range(4)), Q(0)) == 0 for d in range(3)),
            'Normalized initial-law derivative is an exact tangent')
    boxes = list(zip(evaluated['layers'][2]['lower'], evaluated['layers'][2]['upper']))
    insist(min(x[0] for x in boxes) >= -Q(27, 25) and max(x[1] for x in boxes) <= 0
            and min(p) >= Q(5, 32), 'Entire initial box satisfies the global full-support theorem')
    detail = saved['local_intervals']
    q, g = local_check(detail, p, boxes, R_I_H, R_I_BETA)
    b = [nearest(mid(item)) for item in q]
    gm = [mid(item) for item in g]
    a = [sum((n[i][d]*gm[i] for i in range(4)), Q(0)) for d in range(3)]
    shifted = [sum((n[i][d]*(gm[i]+Q(7, 13)) for i in range(4)), Q(0)) for d in range(3)]
    insist(a == shifted, 'Initial law common-baseline invariance')
    ai = [qsum(qc(n[i][d], qs(g[i], g[0])) for i in range(4)) for d in range(3)]
    db = sum((max(abs(x-b[i]) for x in q[i]) for i in range(4)), Q(0))
    ea = sum((max(abs(x-a[d]) for x in ai[d]) for d in range(3)), Q(0))
    equal(saved, {'parameters': R_INITIAL_PARAMETERS, 'nu': p, 'N_exact': n,
          'value_boxes': boxes, 'local_intervals': detail, 'b0_interval': q, 'a0_interval': ai,
          'bhat0': b, 'ahat0': a, 'delta_b0_l1': db, 'epsilon_a0_l2_upper_by_l1': ea,
          'baseline_shift': Q(7, 13), 'baseline_before': a, 'baseline_after_shift': shifted,
          'true_b0_mass': Q(1), 'approximate_bhat0_mass': sum(b, Q(0)),
          'approximate_bhat0_normalization_required': False,
          'delta_nu': Q(0), 'delta_N': Q(0), 'epsilon_sum': Q(0),
          'scope': 'Exact finite synthetic initial law; no real encoder or moving-latent Jacobian'},
          'Complete initial q seed/direct-law/uncertainty boundary')


def initial_negative_points_check(saved, risk):
    seed = saved['wrong_seed_point']
    sigma = seed['sigma']; root_bounds(sigma, Q(3, 2), 'Initial wrong-seed negative root')
    gap = (Q(1, 16)/sigma[1], Q(1, 16)/sigma[0])
    correct = (Q(1, 2)+gap[0], Q(1, 2)+gap[1])
    insist(gap[0] > 0 and correct[0] > Q(1, 2), 'Old nu seed strictly excludes a real initial value derivative')
    equal(seed, {'parameters': R_INITIAL_PARAMETERS, 'nu': (Q(1, 2), Q(1, 2)),
          'values': (Q(-1), Q(0)), 'value_tangent': (Q(1), Q(0)), 'law_tangent': (Q(0), Q(0)),
          'sigma_squared': Q(3, 2), 'sigma': sigma,
          'correct_derivative_interval': correct, 'wrong_nu_seed_derivative': Q(1, 2),
          'true_minus_wrong_interval': gap, 'wrong_excluded': True}, 'Complete wrong-seed negative point')
    insist(risk['h'] == R_I_H and risk['beta'] == R_I_BETA
            and risk['correct_logit_gradient_interval'][0] > 0,
            'Same-preference saved initial-law omission example has nonzero derivative')
    omitted = {'parameters': R_INITIAL_PARAMETERS, 'nu': risk['p'], 'values': risk['v'],
               'value_tangent': (Q(0), Q(0)), 'law_tangent': risk['high_logit_tangent'],
               'same_saved_risk_control_reused': True,
               'correct_derivative_interval': risk['correct_logit_gradient_interval'],
               'wrong_no_law_derivative': Q(0), 'wrong_excluded': True}
    equal(saved, {'wrong_seed_point': seed, 'omitted_initial_law_point': omitted,
          'extra_value_solves': 0, 'extra_linear_solves': 0,
          'scope': 'Two finite boundary counterexamples; separate from actual training-point exclusions'},
          'Both independent initial-boundary negative controls')
    EXPECTED_COUNTS['square_root_enclosures'] += 1


# ---- Initial Gplus profile: next independently reviewable source unit ----

"""Independent saved interval/linear-residual proof; no elimination or FD runs."""


def multiply(a, b):
    return [[sum((a[i][j]*b[j][c] for j in range(len(b))), Q(0))
             for c in range(len(b[0]))] for i in range(len(a))]


def trans(a):
    return [list(row) for row in zip(*a)]


def local_check(detail, p, boxes, h=R_H, beta=R_BETA):
    equal(detail['p'], p, 'Local conditional law identity')
    equal(detail['boxes'], boxes, 'Local values from this fixed policy')
    mean = qsum(qc(p[i], boxes[i]) for i in range(4))
    variance = qsum(qc(p[i]*p[j], qsq(qs(boxes[i], boxes[j]))) for i in range(4) for j in range(i+1, 4))
    sigma2 = qa((Q(1), Q(1)), qc(1/h, variance))
    equal(detail['mean'], mean, 'Exact interval mean')
    equal(detail['variance'], variance, 'Exact pairwise variance interval')
    equal(detail['sigma_squared'], sigma2, 'Exact sigma squared interval')
    sigma = pair(detail['sigma'], 'Saved sigma enclosure')
    eps = Q(1, 1 << 72)
    insist(1 <= sigma[0] <= sigma[1] and sigma[0]**2 <= sigma2[0] <= (sigma[0]+eps)**2
            and (sigma[1]-eps)**2 <= sigma2[1] <= sigma[1]**2,
            'Both endpoint square-root bounds by exact rational inequalities')
    q, g = [], []
    for mass, box in zip(p, boxes):
        delta = qs(box, mean)
        q.append(qc(mass, qs((Q(1), Q(1)), qc(beta, qd(delta, sigma)))))
        g.append(qs(box, qc(beta/2, qd(qsq(delta), sigma))))
    equal(detail['q'], q, 'Complete true value-Jacobian interval')
    equal(detail['law_g'], g, 'Complete normalized-law tangent coefficient interval')
    insist(all(x[0] > 0 for x in q), 'Certified positive full support')
    EXPECTED_COUNTS['square_root_enclosures'] += 2
    return q, g


def gradient_check(model, evaluated, saved, label):
    equal(saved['label'], label, 'Gradient study label')
    equal(saved['theta'], model['theta'], 'Gradient parameter identity')
    equal(saved['policy'], evaluated['policy'], 'Differentiate this fixed policy')
    equal(saved['objective'], R_INITIAL_OBJECTIVE, 'Explicit new gradient objective')
    initial_boundary_check(model, evaluated, saved['initial_boundary'])
    levels = saved['levels']
    insist(type(levels) is list and len(levels) == 3, 'All gradient ranks')
    for k, level in enumerate(levels):
        equal(level['rank'], k, 'Gradient rank order')
        boxes = list(zip(evaluated['layers'][k]['lower'], evaluated['layers'][k]['upper']))
        values = [mid(box) for box in boxes]
        equal(level['value_boxes'], boxes, 'Whole fixed-policy value boxes')
        equal(level['V_hat'], values, 'Saved point values')
        ai = [[(Q(0), Q(0)) for _ in range(4)] for _ in range(4)]
        bi = [[(Q(0), Q(0)) for _ in range(3)] for _ in range(4)]
        ah, bh = [[Q(0)]*4 for _ in range(4)], [[Q(0)]*3 for _ in range(4)]
        reset, risk = [[Q(0)]*4 for _ in range(4)], [[Q(0)]*3 for _ in range(4)]
        local = level['local_rows']
        insist(type(local) is list and len(local) == 4, 'Every local state derivative row')
        for s, action in enumerate(evaluated['policy'][k]):
            row = local[s]
            equal(row['state'], s, 'Local state identity')
            equal(row['action'], action, 'Local chosen action')
            equal(row['kind'], 'Stop' if action == 0 else ('reset' if action == 11 else 'flow'), 'Derivative row kind')
            if action == 11:
                insist(k > 0, 'No rank-zero reset derivative')
                reset[s][R_DEST[s]] = Q(1)
                equal(row['lower_destination'], R_DEST[s], 'Actual reset destination')
                equal(row['fee_derivative'], [Q(0)]*3, 'Fixed reset fee')
            elif action:
                p = model['joint_probabilities'][s][action-1]
                dp = model['joint_jacobian'][s][action-1]
                q, g = local_check(row['local_intervals'], p, boxes)
                equal(row['probability_jacobian'], dp, 'Exact actual joint-law parameter Jacobian')
                gm = [mid(item) for item in g]
                before = [sum((gm[i]*dp[i][d] for i in range(4)), Q(0)) for d in range(3)]
                shifted = [sum(((gm[i]+Q(7, 13))*dp[i][d] for i in range(4)), Q(0)) for d in range(3)]
                insist(before == shifted, 'Normalization baseline invariance')
                equal(row['baseline_before'], before, 'Original baseline chain')
                equal(row['baseline_after_shift'], shifted, 'Shifted common baseline chain')
                equal(row['baseline_shift'], Q(7, 13), 'Declared baseline constant')
                for i in range(4):
                    ai[s][i] = qc(R_GAMMA, q[i])
                    ah[s][i] = nearest(mid(ai[s][i]))
                for d in range(3):
                    bi[s][d] = qc(R_GAMMA, qsum(qc(dp[i][d], qs(g[i], g[0])) for i in range(4)))
                    bh[s][d] = nearest(R_GAMMA*before[d])
                    risk[s][d] = R_GAMMA*sum((values[i]*dp[i][d] for i in range(4)), Q(0))
                equal(row['risk_omitted_local'], risk[s], 'Saved deliberately wrong local risk gradient')
            else:
                equal(row['hard_Stop_derivative'], [Q(0)]*3, 'Fixed hard Stop derivative')
        insist(all(x >= 0 for row in ah for x in row) and max(sum(row, Q(0)) for row in ah) < 1,
                'Approximate system is rigorously nonsingular by row sums')
        m = [[Q(int(i == j))-ah[i][j] for j in range(4)] for i in range(4)]
        da = max(sum((max(abs(endpoint-ah[s][i]) for endpoint in ai[s][i]) for i in range(4)), Q(0)) for s in range(4))
        db = max(sum((max(abs(endpoint-bh[s][d]) for endpoint in bi[s][d]) for d in range(3)), Q(0)) for s in range(4))
        cb = max(sum((max(abs(endpoint) for endpoint in bi[s][d]) for d in range(3)), Q(0)) for s in range(4))
        for key, expected in {'A_interval': ai, 'B_interval': bi, 'A_hat': ah, 'B_hat': bh,
                             'R_exact': reset, 'M_hat': m, 'risk_omitted_B': risk,
                             'delta_A_infinity': da, 'delta_B_row2_upper_by_row1': db,
                             'C_B_row2_upper_by_row1': cb}.items():
            equal(level[key], expected, 'Independent gradient matrix relation:' + key)
    boundary = saved['initial_boundary']
    b0, initial = boundary['bhat0'], boundary['ahat0']
    w, z = saved['forward_W'], saved['adjoint_z']
    insist(type(w) is list and len(w) == 3 and type(z) is list and len(z) == 3, 'All fixed-policy sensitivities')
    forward_rhs, adjoint_rhs, residuals = [], [None]*3, [None]*3
    for k, level in enumerate(levels):
        matrix(w[k], 4, 3, 'Saved forward solution'); vector(z[k], 4, 'Saved adjoint solution')
        inherited = multiply(level['R_exact'], w[k-1]) if k else [[Q(0)]*3 for _ in range(4)]
        rhs = [[level['B_hat'][s][d]+inherited[s][d] for d in range(3)] for s in range(4)]
        equal(multiply(level['M_hat'], w[k]), rhs, 'Exact forward residual, no elimination or new solve')
        forward_rhs.append(rhs)
    for k in range(2, -1, -1):
        rhs = [[x] for x in b0] if k == 2 else multiply(trans(levels[k+1]['R_exact']), [[x] for x in z[k+1]])
        lhs = multiply(trans(levels[k]['M_hat']), [[x] for x in z[k]])
        equal(lhs, rhs, 'Exact adjoint residual uses the new q seed and real lower-rank propagation')
        adjoint_rhs[k] = [row[0] for row in rhs]
        residuals[k] = [lhs[i][0]-rhs[i][0] for i in range(4)]
    EXPECTED_COUNTS['linear_solves'] += 6
    equal(saved['forward_rhs'], forward_rhs, 'Every saved forward RHS')
    equal(saved['adjoint_rhs'], adjoint_rhs, 'Every new-boundary reverse RHS')
    equal(saved['saved_adjoint_residual'], residuals, 'Every saved reverse residual')
    by_rank = [[sum((level['B_hat'][s][d]*z[k][s] for s in range(4)), Q(0)) for d in range(3)]
               for k, level in enumerate(levels)]
    law = [sum((by_rank[k][d] for k in range(3)), Q(0)) for d in range(3)]
    g = [initial[d]+law[d] for d in range(3)]
    forward_g = [initial[d]+sum((b0[s]*w[2][s][d] for s in range(4)), Q(0)) for d in range(3)]
    insist(g == forward_g, 'Same saved approximate-system forward/adjoint identity for U')
    norms = [sum((abs(x) for x in row), Q(0)) for row in z]
    rhat = [sum((abs(x) for x in row), Q(0)) for row in residuals]
    eta = [rhat[k]+levels[k]['delta_A_infinity']*norms[k] for k in range(3)]
    ez = [(boundary['delta_b0_l1']+sum(eta[k:], Q(0)))/(1-R_GAMMA) for k in range(3)]
    rank_errors = [levels[k]['delta_B_row2_upper_by_row1']*norms[k]
                   + levels[k]['C_B_row2_upper_by_row1']*ez[k] for k in range(3)]
    law_error = sum(rank_errors, Q(0)); initial_error = boundary['epsilon_a0_l2_upper_by_l1']
    error = initial_error+law_error
    old_initial = [sum((model['nu_jacobian'][s][d]*levels[2]['V_hat'][s] for s in range(4)), Q(0)) for d in range(3)]
    old_gradient = [old_initial[d]+sum((model['nu'][s]*w[2][s][d] for s in range(4)), Q(0)) for d in range(3)]
    for key, expected in {'saved_residual_l1': rhat, 'z_hat_l1': norms, 'eta': eta, 'E_z_l1': ez,
              'delta_nu': Q(0), 'delta_N': Q(0), 'epsilon_sum': Q(0),
              'delta_b0_l1': boundary['delta_b0_l1'], 'epsilon_a0_l2_upper_by_l1': initial_error,
              'initial_error': initial_error,
              'rank_gradient_error_upper': rank_errors, 'law_gradient_error_upper': law_error,
              'epsilon_gradient_l2_upper': error, 'gradient_component_intervals': [(x-error, x+error) for x in g],
              'initial_gradient': initial, 'law_gradient_by_rank': by_rank, 'law_gradient': law,
              'gradient_hat': g, 'forward_gradient': forward_g, 'forward_adjoint_equal_exactly': True,
              'law_gradient_nonzero_certified': max(abs(x) for x in law) > law_error,
              'old_J_boundary_gradient_of_saved_approximate_system': old_gradient,
              'old_J_gradient_error_not_claimed_by_U_bound': True,
              'gamma': R_GAMMA, 'true_adjoint_mass_per_layer_upper': Q(3),
              'true_adjoint_mass_total_upper': Q(9), 'norm_bounds_use_conservative_row1_for_row2': True,
              'scope': 'True fixed-policy U gradient on this declared finite model, not a learned-world-law guarantee'}.items():
        equal(saved[key], expected, 'New initial-risk true-gradient error relation:' + key)
    wrong_reset = [initial[d]+by_rank[2][d] for d in range(3)]
    wrong_risk = [initial[d]+sum((levels[k]['risk_omitted_B'][s][d]*z[k][s]
                                 for k in range(3) for s in range(4)), Q(0)) for d in range(3)]
    wrong_seed = [initial[d]+sum((model['nu'][s]*w[2][s][d] for s in range(4)), Q(0)) for d in range(3)]
    negatives = []
    for name, wrong in [('omit_reset_lower_ranks', wrong_reset), ('omit_risk_law_term', wrong_risk),
                        ('old_nu_top_seed', wrong_seed), ('omit_initial_law_direct_term', law)]:
        exclusion = [abs(wrong[d]-g[d])-error for d in range(3)]
        negatives.append({'name': name, 'wrong_stored_gradient': wrong,
                          'distance_from_true_gradient_component_lower': exclusion,
                          'excluded_by_valid_gradient_bound': max(exclusion) > 0})
    equal(saved['negative_gradients'], negatives, 'All four negative gradients retained even without exclusion')

def fd_check(saved, policy, theta, gradient, label):
    equal(saved['label'], label, 'FD study label')
    equal(saved['objective'], R_INITIAL_OBJECTIVE, 'FD uses the new objective U, not old J')
    equal(saved['theta'], theta, 'FD common baseline point')
    equal(saved['fixed_policy'], policy, 'FD uses the same fixed policy')
    equal(saved['value_evaluations'], 12, 'Full paired FD workload')
    rows = saved['rows']
    insist(type(rows) is list and len(rows) == 6, 'Every coordinate and both steps')
    expected_flags = []
    for index, (coordinate, step) in enumerate((d, h) for d in range(3) for h in (Q(1, 256), Q(1, 1024))):
        row = rows[index]
        equal(row['coordinate'], coordinate, 'FD coordinate'); equal(row['step'], step, 'FD step')
        plus, minus = list(theta), list(theta)
        plus[coordinate] += step; minus[coordinate] -= step
        model_check(row['plus_model'], plus, False); model_check(row['minus_model'], minus, False)
        value_check(row['plus_model'], row['plus_value'], policy, label+':FD-plus:'+str(coordinate)+':'+str(step))
        value_check(row['minus_model'], row['minus_value'], policy, label+':FD-minus:'+str(coordinate)+':'+str(step))
        ep, em = row['plus_value']['U_interval'], row['minus_value']['U_interval']
        jp, jm = row['plus_value']['J_interval'], row['minus_value']['J_interval']
        old_quotient = ((jp[0]-jm[1])/(2*step), (jp[1]-jm[0])/(2*step))
        quotient = ((ep[0]-em[1])/(2*step), (ep[1]-em[0])/(2*step))
        gap = max(abs(x-gradient['gradient_hat'][coordinate]) for x in quotient)+gradient['epsilon_gradient_l2_upper']
        for key, expected in {'finite_quotient_interval': quotient, 'old_J_finite_quotient_interval': old_quotient,
                  'gradient_interval': gradient['gradient_component_intervals'][coordinate],
                  'pointwise_gap_upper_from_two_valid_intervals': gap, 'tolerance': R_FD_TOL,
                  'within_prescribed_tolerance': gap <= R_FD_TOL,
                  'uniform_FD_truncation_theorem_claimed': False,
                  'derivative_functions_used_for_value_evaluation': False}.items():
            equal(row[key], expected, 'Saved-only FD relation:' + key)
        expected_flags.append(gap <= R_FD_TOL)
    exact(saved['all_within_tolerance'], all(expected_flags), 'Complete FD result')
    insist(all(expected_flags), 'Prespecified pointwise FD tolerance actually holds')
    equal(saved['scope'], 'Pointwise interval comparison; FD alone does not qualify a true derivative', 'FD limitation')


# ---- Initial Gplus profile: next independently reviewable source unit ----

"""Saved q=0/risk negatives, actual proposals, common gates and gain attribution."""


def negative_points_check(clipped, risk):
    for key, expected in {'h': Q(1), 'beta': Q(20), 'v': (Q(-1), Q(0)),
                          'p': (Q(1, 2), Q(1, 2)), 'q': (Q(1), Q(0)),
                          't_squared': Q(399)}.items():
        equal(clipped[key], expected, 'Fixed clipped negative point:' + key)
    t = clipped['t_interval']; root_bounds(t, Q(399), 'Clipped t square enclosure')
    correct = (1/(2*t[1]), 1/(2*t[0])); raw_low = (-2/t[0], -2/t[1])
    insist(correct[0] > 0 and qc(Q(-1, 4), raw_low) == correct, 'q_high zero with strictly positive high-logit gradient')
    for key, expected in {'raw_law_coefficient_intervals': (raw_low, (Q(0), Q(0))),
               'softmax_Jacobian': ((Q(1, 4), Q(-1, 4)), (Q(-1, 4), Q(1, 4))),
               'high_logit_tangent': (Q(-1, 4), Q(1, 4)), 'correct_high_logit_gradient_interval': correct,
               'wrong_q_masked_logit_gradient': Q(0), 'wrong_zero_excluded': True,
               'FD_path': 'p(e)=(1/2-e/4,1/2+e/4); same derivative at zero as high logit, not a full softmax path'}.items():
        equal(clipped[key], expected, 'Clipped chain-rule relation:' + key)
    finite = clipped['value_only_FD']
    insist(type(finite) is list and len(finite) == 2, 'Both clipped-point FD steps')
    for row, step in zip(finite, (Q(1, 256), Q(1, 1024))):
        equal(row['step'], step, 'Clipped FD step')
        endpoints = row['endpoints']
        insist(type(endpoints) is list and len(endpoints) == 2, 'Both clipped probability endpoints')
        for endpoint, sign in zip(endpoints, (1, -1)):
            epsilon = sign*step; p = Q(1, 2)-epsilon/4; radicand = 401-1/p
            insist(0 < p < 1 and radicand >= 1/(p*p), 'Exact fixed-support active/inactive KKT inequalities')
            equal(endpoint['epsilon'], epsilon, 'Clipped endpoint sign')
            equal(endpoint['p'], (p, 1-p), 'Actual probability tangent endpoint')
            equal(endpoint['q'], (Q(1), Q(0)), 'Same clipped support')
            equal(endpoint['t_squared'], radicand, 'Clipped exact radicand')
            root = endpoint['root_interval']; root_bounds(root, radicand, 'Clipped endpoint root bound')
            equal(endpoint['value_interval'], (19-root[1], 19-root[0]), 'Clipped endpoint value interval')
        ep, em = endpoints[0]['value_interval'], endpoints[1]['value_interval']
        quotient = ((ep[0]-em[1])/(2*step), (ep[1]-em[0])/(2*step))
        gap = max(abs(a-b) for a in correct for b in quotient)
        equal(row['finite_quotient_interval'], quotient, 'Clipped saved finite quotient')
        equal(row['derivative_vs_quotient_gap_upper'], gap, 'Clipped finite-step pointwise gap')
        exact(row['within_prescribed_tolerance'], gap <= R_FD_TOL, 'Clipped finite-step gate')
        insist(gap <= R_FD_TOL, 'Clipped finite-step control passed')
    for key, expected in {'h': Q(1, 2), 'beta': Q(1, 4), 'p': (Q(3, 4), Q(1, 4)),
                          'v': (Q(-1), Q(0)), 'mean': Q(-3, 4), 'variance': Q(3, 16),
                          'sigma_squared': Q(11, 8), 'high_logit_tangent': (Q(-3, 16), Q(3, 16)),
                          'wrong_no_risk_gradient': Q(3, 16)}.items():
        equal(risk[key], expected, 'Fixed risk negative point:' + key)
    sigma = risk['sigma_interval']; root_bounds(sigma, Q(11, 8), 'Risk point sigma enclosure')
    gap = (Q(3, 256)/sigma[1], Q(3, 256)/sigma[0])
    correct = (Q(3, 16)-gap[1], Q(3, 16)-gap[0])
    insist(gap[0] > 0 and correct[1] < Q(3, 16), 'Ordinary-mean risk omission is strictly excluded')
    equal(risk['correct_logit_gradient_interval'], correct, 'Correct risk logit gradient')
    equal(risk['wrong_minus_true_interval'], gap, 'Exact risk omission gap')
    exact(risk['wrong_no_risk_excluded'], True, 'Risk negative result')
    EXPECTED_COUNTS['square_root_enclosures'] += 6


def gate_check(saved, new, old):
    gain = (new[0]-old[1], new[1]-old[0])
    equal(saved, {'new_value_interval': new, 'common_old_value_interval': old,
                  'gain_interval': gain, 'decision': 'ACCEPT' if gain[0] > 0 else 'HOLD',
                  'strict_lower_over_upper_gate': True}, 'Same-old strict interval acceptance')


def candidate_check(saved, sign, label, old_model, old_control, gradient):
    equal(saved['label'], label, 'Candidate identity')
    equal(saved['proposal_gradient_objective'], 'U', 'The update is generated from the new objective gradient')
    proposal = saved['proposal']; theta = old_model['theta']; g = gradient['gradient_hat']
    scale = 1/(2*max(Q(1), max(abs(x) for x in g)))
    before = [theta[d]+sign*scale*g[d] for d in range(3)]
    projected = [min(Q(1), max(Q(-1), x)) for x in before]
    actual = [nearest(x, 20) for x in projected]
    equal(proposal, {'sign': sign, 'scale': scale, 'before_projection': before,
                     'projected': projected, 'actual_theta': actual,
                     'actual_delta': [actual[d]-theta[d] for d in range(3)],
                     'quantization': 'floor(x*2^20+1/2)/2^20',
                     'fixed_common_baseline_theta': theta}, 'Exact projected and quantized U update')
    model_check(saved['model'], actual, True)
    model, fixed = saved['model'], saved['fixed_policy_evaluation']
    value_check(model, fixed, old_control['selected_policy'], label+':same-old-policy')
    control_check(model, saved['reselected_control'], label+':reselected-control')
    old_j, old_u = old_control['deployed']['J_interval'], old_control['deployed']['U_interval']
    reselected = saved['reselected_control']['deployed']
    for name, field, old in [('old_J_gates', 'J_interval', old_j), ('new_U_gates', 'U_interval', old_u)]:
        gates = saved[name]
        insist(type(gates) is dict and set(gates) == {'fixed_policy', 'reselected_policy', 'old_optimal_upper'},
                'All three gates remain distinct for each objective')
        gate_check(gates['fixed_policy'], fixed[field], old)
        gate_check(gates['reselected_policy'], reselected[field], old)
        gate_check(gates['old_optimal_upper'], reselected[field], old_control['optimal'][field])
    top = fixed['layers'][2]
    held_j = (sum((old_model['nu'][i]*top['lower'][i] for i in range(4)), Q(0)),
              sum((old_model['nu'][i]*top['upper'][i] for i in range(4)), Q(0)))
    dn = [model['nu'][i]-old_model['nu'][i] for i in range(4)]
    terms = [qc(dn[i], (top['lower'][i], top['upper'][i])) for i in range(4)]
    initial_j = qsum(terms); held_j_gain = (held_j[0]-old_j[1], held_j[1]-old_j[0])
    decomp_j = qa(held_j_gain, initial_j)
    direct_j = saved['old_J_gates']['fixed_policy']['gain_interval']
    insist(sum(dn, Q(0)) == 0 and decomp_j[0] <= direct_j[0] <= direct_j[1] <= decomp_j[1],
            'Signed linear old-J decomposition encloses the direct gain')
    ja = saved['fixed_policy_J_gain_attribution']
    gate_check(ja['held_initial_gate'], held_j, old_j)
    equal(ja, {'old_nu': old_model['nu'], 'new_nu': model['nu'], 'delta_nu': dn,
               'held_old_initial_J_interval': held_j, 'held_initial_gate': ja['held_initial_gate'],
               'signed_initial_state_contribution_intervals': terms,
               'signed_initial_contribution_interval': initial_j,
               'total_gain_decomposition_interval': decomp_j, 'direct_total_gain_interval': direct_j,
               'identity': 'Jnew-Jold=(nu_old dot Vnew-Jold)+(nu_new-nu_old) dot Vnew',
               'extra_value_solves': 0, 'extra_FD_evaluations': 0}, 'Complete old-J gain attribution')
    ua = saved['fixed_policy_U_gain_attribution']; held = ua['held_old_initial_aggregation']
    initial_aggregate_check(held, old_model['nu'], top['lower'], top['upper'])
    held_u = held['U_interval']
    gate_check(ua['held_initial_gate'], held_u, old_u)
    initial_u = qs(fixed['U_interval'], held_u)
    held_u_gain = (held_u[0]-old_u[1], held_u[1]-old_u[0])
    decomp_u = qa(held_u_gain, initial_u)
    direct_u = saved['new_U_gates']['fixed_policy']['gain_interval']
    insist(decomp_u[0] <= direct_u[0] <= direct_u[1] <= decomp_u[1],
            'Nonlinear initial-risk decomposition encloses the direct U gain')
    equal(ua, {'old_nu': old_model['nu'], 'new_nu': model['nu'], 'delta_nu': dn,
               'held_old_initial_aggregation': held, 'held_initial_gate': ua['held_initial_gate'],
               'initial_law_risk_contribution_interval': initial_u,
               'total_gain_decomposition_interval': decomp_u, 'direct_total_gain_interval': direct_u,
               'identity': 'Unew-Uold=(Gplus(nu_old,Vnew)-Uold)+(Gplus(nu_new,Vnew)-Gplus(nu_old,Vnew))',
               'linear_delta_nu_dot_V_not_used_for_U': True,
               'extra_initial_aggregations': 1, 'extra_value_solves': 0, 'extra_FD_evaluations': 0},
          'Complete nonlinear U attribution, never a linear delta-nu dot value shortcut')
    changed = sum(model['joint_probabilities'][s][a] != old_model['joint_probabilities'][s][a]
                  for s in range(4) for a in range(10))
    for key, expected in {'both_fixed_policy_objectives_strictly_improve':
                saved['new_U_gates']['fixed_policy']['decision'] == saved['old_J_gates']['fixed_policy']['decision'] == 'ACCEPT',
              'diagnostic_attributions_must_accept': False, 'real_encoder_abstraction_consistency_proved': False,
              'changed_joint_probability_rows': changed, 'smooth_step_bound': None, 'verified_global_gradient_L': None,
              'gate_scope': 'Same continuation hard quality/fees/reference; U and old J remain distinct fixed objectives'}.items():
        equal(saved[key], expected, 'Candidate scientific boundary:' + key)



# ---- Initial Gplus profile: next independently reviewable source unit ----

"""CLI for a complete saved-only mathematical admission, independent of producer."""
EXPECTED_SOURCE_SHA256 = '51ce77dc663c23409424839128d5feb1c8071dc2c6c7f685da02484fb5cc5419'


def report_check(report):
    equal(report['schema'], 'ndu.initial-gplus-joint-law.actual.v1', 'Successful complete scientific schema')
    exact(report['passed'], True, 'Producer reports complete success; failed prefixes are not admitted')
    equal(report['source_sha256'], EXPECTED_SOURCE_SHA256, 'Actual mathematical source identity')
    theta = [Q(0)]*3
    model, control = report['reference_model'], report['common_baseline_control']
    model_check(model, theta, True)
    control_check(model, control, 'baseline')
    primary = report['baseline_training_gradient']
    gradient_check(model, control['deployed'], primary, 'baseline-deployment')
    exact(primary['law_gradient_nonzero_certified'], True, 'A real law gradient survives complete baseline control')
    text = 1+R_WORDS.index((2, 0, 0, 0)); audio = 1+R_WORDS.index((0, 2, 0, 0))
    mixture = 1+R_WORDS.index((1, 1, 0, 0))
    coverage_policy = [[text, audio, mixture, 0], [11, audio, mixture, 0], [11, audio, mixture, 0]]
    coverage, cg = report['coverage_policy_value'], report['coverage_policy_gradient']
    value_check(model, coverage, coverage_policy, 'coverage-fixed-policy')
    gradient_check(model, coverage, cg, 'coverage-fixed-policy')
    insist(any(row['kind'] == 'reset' for level in cg['levels'] for row in level['local_rows'])
            and all(any(row['kind'] == 'flow' for row in level['local_rows']) for level in cg['levels']),
            'True reset and parameter-dependent lower flow are present')
    insist(all(row['excluded_by_valid_gradient_bound'] for row in cg['negative_gradients'][:2]),
            'Both omitted-reset and omitted-risk gradients are independently excluded')
    fd_check(report['FD_primary'], control['selected_policy'], theta, primary, 'primary')
    fd_check(report['FD_coverage'], coverage_policy, theta, cg, 'coverage')
    negative_points_check(report['q_zero_law_logit_control'], report['risk_gradient_control'])
    initial_negative_points_check(report['initial_boundary_negative_points'], report['risk_gradient_control'])
    equal(report['initial_parameters'], R_INITIAL_PARAMETERS, 'Explicit immutable initial-risk preferences')
    exact(report['old_c886_actual_reclassified'], False, 'New objective does not rewrite prior actuals')
    candidates = report['candidates']
    insist(type(candidates) is list and len(candidates) == 2, 'Both signed candidate branches retained')
    candidate_check(candidates[0], 1, 'positive_gradient', model, control, primary)
    candidate_check(candidates[1], -1, 'negative_gradient_control', model, control, primary)
    zero = report['zero_update']
    equal(zero['label'], 'zero_update_control', 'Zero update identity')
    equal(zero['theta'], theta, 'Zero update unchanged parameter')
    gate_check(zero['same_old_policy_J_gate'], control['deployed']['J_interval'], control['deployed']['J_interval'])
    gate_check(zero['same_old_policy_U_gate'], control['deployed']['U_interval'], control['deployed']['U_interval'])
    exact(zero['new_value_evaluations'], 0, 'Zero control reuses original saved value')
    exact(zero['same_saved_evaluation_reused_explicitly'], True, 'Zero reuse declared')
    exact(zero['same_old_policy_J_gate']['decision'], 'HOLD', 'No old-J zero-update improvement')
    exact(zero['same_old_policy_U_gate']['decision'], 'HOLD', 'No new-U zero-update improvement')
    for key, expected in {'all_candidates_share_same_old_parameter_reference_input_quality_and_fees': True,
              'precision_bits': 72, 'width_goal': R_WIDTH, 'fd_tolerance': R_FD_TOL,
              'max_sweeps_per_layer': 192, 'work_budget_ns': 240*10**9,
              'operator_identity': 'Continuation G+ h=1/2,rho=1,lambda=0,beta=1/4; initial G+ h0=1/2,beta0=1/4,Phi0=id,c0=0',
              'reference_defined_law_error': Q(0), 'real_world_law_error': None,
              'trained_objects': 'three shared finite-law/synthetic-initial parameters under U; finite policy reselection',
              'scope': 'Four synthetic joint-quality states and ten real mixture-law portfolios; separate initial-risk U and outer-expectation J',
              'real_multimodal_encoder_decoder': None, 'learned_world_law_truth': None,
              'ordinary_paid_J_adoption': False, 'neural_actor_trained': None,
              'parameter_space_global_optimality_claimed': False, 'HIA_actual': None}.items():
        equal(report[key], expected, 'Scientific boundary:' + key)
    EXPECTED_COUNTS['square_root_enclosures'] += EXPECTED_COUNTS['flow_evaluations']
    equal(report['counters'], EXPECTED_COUNTS, 'All logical operation counts from complete saved branches')
    insist(EXPECTED_COUNTS['value_solves'] == 33 and EXPECTED_COUNTS['law_tables'] == 27
            and EXPECTED_COUNTS['linear_solves'] == 12 and EXPECTED_COUNTS['sweeps'] <= 19008
            and EXPECTED_COUNTS['initial_value_aggregations'] == 35 and EXPECTED_COUNTS['initial_gradient_assemblies'] == 2
            and EXPECTED_COUNTS['flow_evaluations'] <= 276840
            and EXPECTED_COUNTS['square_root_enclosures'] <= 276969, 'Fixed finite complete workload')
    insist(type(report['elapsed_work_ns']) is int and 0 <= report['elapsed_work_ns'] < 240*10**9,
            'Producer cooperative work period')


def progress_check(raw, counters):
    expected = [('started', 0, 0, 0, 0, 0),
                ('baseline_control_and_own_deployment_complete', 2, 1, 0, 2, 0),
                ('two_fixed_policy_gradients_and_valid_error_bounds_complete', 3, 1, 12, 3, 2),
                ('primary_value_only_FD_complete', 15, 13, 12, 15, 2),
                ('coverage_value_only_FD_complete', 27, 25, 12, 27, 2),
                ('positive_gradient_both_objectives_all_gates_complete', 30, 26, 12, 31, 2),
                ('negative_gradient_control_both_objectives_all_gates_complete', 33, 27, 12, 35, 2),
                ('all_originals_written', 33, 27, 12, 35, 2)]
    insist(raw.endswith(b'\n'), 'Complete progress EOF')
    rows = [load_json(line) for line in raw.splitlines()]
    insist(len(rows) == len(expected), 'All and only success progress phases')
    previous_ns = 0; previous_counts = {key: 0 for key in counters}
    for row, (phase, values, laws, linear, initial_values, initial_gradients) in zip(rows, expected):
        insist(type(row) is dict and set(row) == {'phase', 'elapsed_ns', 'counters'}, 'Progress exact fields')
        equal(row['phase'], phase, 'Progress phase order')
        insist(type(row['elapsed_ns']) is int and row['elapsed_ns'] >= previous_ns, 'Monotone phase times')
        c = row['counters']
        insist(type(c) is dict and set(c) == set(counters)
                and all(type(c[key]) is int and previous_counts[key] <= c[key] <= counters[key] for key in counters),
                'Complete monotone finite progress counters')
        equal(c['value_solves'], values, 'Phase value count')
        equal(c['law_tables'], laws, 'Phase law-table count')
        equal(c['linear_solves'], linear, 'Phase linear-system count')
        equal(c['initial_value_aggregations'], initial_values, 'Phase initial-risk aggregation count')
        equal(c['initial_gradient_assemblies'], initial_gradients, 'Phase initial-risk derivative assembly count')
        previous_ns, previous_counts = row['elapsed_ns'], c
    equal(rows[-1]['counters'], counters, 'Final progress equals complete report counts')
    return len(rows)


def write_report(path, result):
    # Finite closing I/O remains possible after the arithmetic work guard fires.
    if not (Path(path).parent.resolve() == Path.cwd().resolve()
            and Path(path).name == 'IGP_SAVED_READER_RESULT.json'):
        raise ValueError('Create only this task-owned reader result')
    body = (json.dumps(result, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()
    if len(body) > 64 << 10:
        raise ValueError('Bounded reader result')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(body); stream.flush(); os.fsync(stream.fileno())
    except BaseException:
        raise
    directory = os.open('.', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        with os.fdopen(fd, 'rb') as stream:
            checked = stream.read((64 << 10)+1)
            if checked != body or stream.read(1) != b'':
                raise ValueError('Complete reader result readback')
    except BaseException:
        raise
    print(body.decode('utf-8'), end='', flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', required=True)
    parser.add_argument('--result', default='INITIAL_GPLUS_ACTUAL.json.gz')
    parser.add_argument('--process', default='IGP_PROCESS.json')
    parser.add_argument('--progress', default='IGP_PROGRESS.jsonl')
    parser.add_argument('--output', default='IGP_SAVED_READER_RESULT.json')
    args = parser.parse_args()
    originals = {}; passed = False; error = None; phase_count = None
    try:
        source, source_pin = bounded_file(args.source, 256 << 10)
        originals['source'] = source_pin
        insist(hashlib.sha256(source).hexdigest() == EXPECTED_SOURCE_SHA256, 'Entire frozen producer source')
        compressed, gzip_pin = bounded_file(args.result, 4 << 20)
        originals['gzip'] = gzip_pin
        process_raw, process_pin = bounded_file(args.process, 64 << 10)
        progress_raw, progress_pin = bounded_file(args.progress, 64 << 10)
        originals['process'] = process_pin; originals['progress'] = progress_pin
        process = load_json(process_raw)
        equal(process['schema'], 'ndu.initial-gplus-joint-law-process.v1', 'Actual process schema')
        exact(process['passed'], True, 'Producer must have passed its complete finite run')
        equal(process['error'], None, 'No hidden scientific error')
        equal(process['preservation_errors'], [], 'No hidden failed preservation')
        equal(process['platform_admission'], None, 'Local process does not impersonate root/platform admission')
        equal(process['scope'], 'Actual finite synthetic law training only; model/world-law/decoder qualifications separate', 'Process scientific scope')
        equal(process['artifact'], {'path': 'INITIAL_GPLUS_ACTUAL.json.gz', 'bytes': gzip_pin['bytes'], 'sha256': gzip_pin['sha256']}, 'Actual complete compressed artifact pin')
        equal(process['progress'], {'path': 'IGP_PROGRESS.jsonl', 'bytes': progress_pin['bytes'], 'sha256': progress_pin['sha256']}, 'Actual complete progress pin')
        expanded = bounded_gzip(compressed)
        equal(process['logical_result'], {'bytes': len(expanded), 'sha256': hashlib.sha256(expanded).hexdigest()}, 'Actual complete logical result pin')
        report = decode(load_json(expanded))
        report_check(report)
        equal(process['counters'], report['counters'], 'Process/scientific workload identity')
        insist(type(process['elapsed_ns']) is int and process['elapsed_ns'] >= report['elapsed_work_ns'], 'Process contains complete scientific period')
        phase_count = progress_check(progress_raw, report['counters'])
        originals['logical_result'] = {'bytes': len(expanded), 'sha256': hashlib.sha256(expanded).hexdigest()}
        passed = True
    except Exception as exc:
        error = {'class': type(exc).__name__, 'message': str(exc)[:4000]}
    result = {'schema': 'ndu.initial-gplus-joint-law.saved-reader.v1', 'passed': passed, 'error': error,
              'source_sha256': EXPECTED_SOURCE_SHA256, 'originals': originals,
              'saved_relation_checks': RELATIONS, 'decoded_nodes': NODES,
              'complete_logical_counts': EXPECTED_COUNTS, 'complete_progress_phases': phase_count,
              'elapsed_ns': time.monotonic_ns()-READER_START,
              'all_saved_value_bounds_proved': passed, 'all_joint_laws_and_gradient_relations_checked': passed,
              'initial_q_law_direct_and_gradient_error_checked': passed,
              'old_J_and_new_U_gates_checked_separately': passed,
              'exact_rounding_trace_replayed': False,
              'value_bound_method': 'Every saved layer trace is checked as a sub/supersolution by exact rational square comparisons',
              'model_solver_training_FD_calls': 0, 'producer_imported_or_executed': False,
              'ordinary_paid_J_adoption': False, 'real_encoder_abstraction_admission': None,
              'root_outer_normal_source_runtime_admission': None}
    write_report(args.output, result)
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
