"""Exact prefix support selection using raw first and second moments."""
from fractions import Fraction
from as2_exact import interval, require, wire


def prefixes(p, v, h, beta, math, retained):
    """Append every full tie-group prefix before selecting the unique admissible one."""
    n = len(p)
    order = sorted(range(n), key=lambda i: (v[i], i))
    groups = []
    for index in order:
        if not groups or v[groups[-1][0]] != v[index]:
            groups.append([])
        groups[-1].append(index)
    retained['value_groups'] = [{'value': wire(v[g[0]]), 'indices': list(g)} for g in groups]
    retained['prefixes'] = []
    P = S1 = S2 = Fraction(0)
    active = set()
    selected = []
    internal = []
    radius = math.mul(h, math.mul(beta, beta))
    for ordinal, group in enumerate(groups):
        math.bump('prefix_candidates')
        for i in group:
            active.add(i)
            P = math.add(P, p[i])
            S1 = math.add(S1, math.mul(p[i], v[i]))
            S2 = math.add(S2, math.mul(p[i], math.mul(v[i], v[i])))
        m = math.div(S1, P)
        C = math.sub(S2, math.div(math.mul(S1, S1), P))
        require(math.compare(C, Fraction(0)) >= 0, 'Raw-moment centered variance is nonnegative')
        r = math.div(math.sub(Fraction(1), P), P)
        M = math.sub(radius, r)
        H = math.add(h, C)
        M_positive = math.compare(M, Fraction(0)) > 0
        Z = math.mul(M, H)
        stats = {'P': P, 'S1': S1, 'S2': S2, 'm': m, 'C': C, 'r': r, 'M': M, 'H': H, 'Z': Z}
        record = {'group_count': ordinal + 1, 'active_indices': sorted(active),
                  'raw_moments': {'S0': wire(P), 'S1': wire(S1), 'S2': wire(S2)},
                  'constants': {key: wire(stats[key]) for key in ('P', 'm', 'C', 'r', 'M', 'H', 'Z')},
                  'centered': [], 'support_checks': [], 'rejection_codes': [], 'admissible': False}
        retained['prefixes'].append(record)
        if beta > 0 and not M_positive:
            record['rejection_codes'].append('M_NONPOSITIVE')
        if beta == 0 and len(active) != n:
            record['rejection_codes'].append('BETA_ZERO_NONFULL_SUPPORT')
        for i in range(n):
            math.bump('coordinate_checks')
            c = math.sub(v[i], m)
            lhs = math.mul(math.mul(M, math.mul(P, P)), math.mul(c, c))
            record['centered'].append(wire(c))
            check = {'index': i, 'active': i in active, 'c': wire(c),
                     'lhs': wire(lhs), 'rhs': wire(H), 'relation': None, 'passed': None}
            record['support_checks'].append(check)
            if beta == 0:
                check['relation'] = 'BETA_ZERO_SINGLETON_NOT_KKT'
                continue
            if not M_positive:
                check['relation'] = 'M_NONPOSITIVE_NOT_APPLIED'
                continue
            if i in active:
                if math.compare(c, Fraction(0)) <= 0:
                    check['relation'] = 'ACTIVE_NONPOSITIVE'
                    check['passed'] = True
                else:
                    check['relation'] = 'ACTIVE_STRICT_LT'
                    check['passed'] = math.compare(lhs, H) < 0
                    if not check['passed']:
                        record['rejection_codes'].append('ACTIVE_NOT_STRICTLY_POSITIVE:' + str(i))
            else:
                check['relation'] = 'INACTIVE_WEAK_GE'
                check['passed'] = math.compare(c, Fraction(0)) >= 0 and math.compare(lhs, H) >= 0
                if not check['passed']:
                    record['rejection_codes'].append('INACTIVE_KKT_FAILED:' + str(i))
        record['admissible'] = not record['rejection_codes']
        internal.append((sorted(active), stats))
        if record['admissible']:
            selected.append(ordinal)
    require(len(selected) == 1, 'Exactly one complete positive support; all candidates retained')
    retained['selected_prefix_index'] = selected[0]
    chosen = retained['prefixes'][selected[0]]
    for name in ('active_indices', 'raw_moments', 'constants', 'centered', 'support_checks'):
        retained[name] = chosen[name]
    return internal[selected[0]]


def affine_q(p, v, active, P, m, tau_lo, tau_hi, math):
    lower, upper, qhat = [], [], []
    for i, pi in enumerate(p):
        if i not in active:
            lower.append(Fraction(0)); upper.append(Fraction(0)); qhat.append(Fraction(0))
            continue
        intercept = math.div(pi, P)
        slope = math.mul(pi, math.sub(v[i], m))
        at_lo = math.sub(intercept, math.mul(tau_lo, slope))
        at_hi = math.sub(intercept, math.mul(tau_hi, slope))
        qhat.append(at_lo)
        lower.append(max(Fraction(0), min(at_lo, at_hi)))
        upper.append(min(Fraction(1), max(at_lo, at_hi)))
        require(lower[-1] <= upper[-1], 'Theorem-based probability interval intersection is nonempty')
    return lower, upper, qhat


def derivatives(p, q_lo, q_hi, tau_lo, tau_hi, h, beta, math):
    q_intervals = [interval(a, b) for a, b in zip(q_lo, q_hi)]
    require(beta > 0 and 0 <= tau_lo <= tau_hi <= beta, 'Positive-beta effective tau interval')
    if tau_lo == 0:
        return {'status': 'Q96_TAU_LOWER_ZERO', 'value': q_intervals,
                'law': {'gauge': 'negative_q_over_p_square_over_2tau',
                        'domain': 'sum_dp_zero_positive_reference_law', 'values': None},
                'h': None, 'beta': {'kind': 'positive_but_Q96_denominator_unqualified', 'interval': None}}
    two_lo = math.mul(Fraction(2), tau_lo)
    two_hi = math.mul(Fraction(2), tau_hi)
    law = []
    for pi, lo, hi in zip(p, q_lo, q_hi):
        ratio_lo, ratio_hi = math.div(lo, pi), math.div(hi, pi)
        ell_lo = math.sub(Fraction(0), math.div(math.mul(ratio_hi, ratio_hi), two_lo))
        ell_hi = math.sub(Fraction(0), math.div(math.mul(ratio_lo, ratio_lo), two_hi))
        law.append(interval(ell_lo, ell_hi))
    b_lo = math.mul(h, math.sub(Fraction(1), math.div(beta, tau_lo)))
    b_hi = math.mul(h, math.sub(Fraction(1), math.div(beta, tau_hi)))

    def h_derivative(tau):
        delta = math.sub(beta, tau)
        return math.sub(Fraction(0), math.div(math.mul(delta, delta), math.mul(Fraction(2), tau)))

    h_lo, h_hi = h_derivative(tau_lo), h_derivative(tau_hi)
    return {'status': 'FINITE_INTERVALS', 'value': q_intervals,
            'law': {'gauge': 'negative_q_over_p_square_over_2tau',
                    'domain': 'sum_dp_zero_positive_reference_law', 'values': law},
            'h': interval(h_lo, h_hi), 'beta': {'kind': 'two_sided_positive', 'interval': interval(b_lo, b_hi)}}
