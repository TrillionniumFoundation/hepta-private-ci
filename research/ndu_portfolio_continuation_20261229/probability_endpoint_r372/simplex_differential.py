"""Exact reference VJP intervals and one-sided JVPs; no model or NDU root solver."""
from fractions import Fraction as Q


def need(ok, message):
    if not ok:
        raise ValueError(message)


def exact(value):
    need(type(value) in (int, str, Q), 'exact rational required')
    return Q(value)


def inputs(p, y, beta, delta):
    p, y = tuple(map(exact, p)), tuple(map(exact, y))
    beta, delta = exact(beta), exact(delta)
    need(len(p) == len(y) > 0 and all(pi > 0 for pi in p) and sum(p) == 1,
         'positive normalized aligned finite law')
    need(beta > 0 and delta > 0, 'this differential interface requires beta > 0 and delta > 0')
    return p, y, beta, delta


def terms(p, y, t):
    u = tuple(max(Q(0), t - yi) for yi in y)
    return sum(pi * ui for pi, ui in zip(p, u)), sum(pi * ui * ui for pi, ui in zip(p, u)), u


def mul(left, right):
    values = [x * y for x in left for y in right]
    return min(values), max(values)


def scale(value, interval):
    return mul((value, value), interval)


def vjp_enclosure(p, y, beta, delta, bracket):
    p, y, beta, delta = inputs(p, y, beta, delta)
    need(len(bracket) == 2, 'two root bracket endpoints')
    low, high = map(exact, bracket)
    need(low <= high, 'ordered root bracket')
    sl, hl, ul = terms(p, y, low)
    sh, hh, uh = terms(p, y, high)
    constant = 1 + beta * beta * delta
    need(sl > 0 and hl + delta - constant * sl * sl >= 0
         and hh + delta - constant * sh * sh <= 0, 'verified scalar root bracket')
    kl, kh = 1 / sh, min(beta, 1 / sl)
    need(0 < kl <= kh <= beta, 'positive kappa enclosure')
    q = tuple((pi * a / sh, min(Q(1), pi * b / sl)) for pi, a, b in zip(p, ul, uh))
    tangent_p = tuple((-kh * b * b / 2, -kl * a * a / 2) for a, b in zip(ul, uh))
    logits = tuple(scale(-pi / 2, mul((kl, kh), (a * a - hh, b * b - hl)))
                   for pi, a, b in zip(p, ul, uh))
    beta_grad = (delta * (1 - beta / kl), delta * (1 - beta / kh))
    delta_grad = (-(beta - kl) ** 2 / (2 * kl), -(beta - kh) ** 2 / (2 * kh))
    return {'kappa': (kl, kh), 'gradient_y': q, 'gradient_p_tangent': tangent_p,
            'gradient_logits': logits, 'gradient_beta': beta_grad, 'gradient_delta': delta_grad,
            'root': (low, high),
            'unresolved_support': tuple(i for i, yi in enumerate(y) if low <= yi < high),
            'exact_ties': tuple(i for i, yi in enumerate(y) if low == high == yi),
            'scope': 'first derivative intervals; no two-sided Hessian claim'}


def exact_state(p, y, beta, delta, threshold):
    p, y, beta, delta = inputs(p, y, beta, delta)
    t = exact(threshold)
    s, h2, u = terms(p, y, t)
    constant = 1 + beta * beta * delta
    need(s > 0 and h2 + delta == constant * s * s, 'exact rational root witness required')
    k = 1 / s
    need(k <= beta, 'exact root in quadratic ball')
    q = tuple(k * pi * ui for pi, ui in zip(p, u))
    active = tuple(i for i, ui in enumerate(u) if ui > 0)
    ties = tuple(i for i, yi in enumerate(y) if yi == t)
    value = t - constant * s + beta * delta
    gradient_p = tuple(-k * ui * ui / 2 for ui in u)
    logits = tuple(-k * pi * (ui * ui - h2) / 2 for pi, ui in zip(p, u))
    return {'p': p, 'y': y, 'beta': beta, 'delta': delta, 't': t, 's': s,
            'h2': h2, 'u': u, 'constant': constant, 'kappa': k, 'q': q,
            'active': active, 'ties': ties, 'value': value,
            'gradient_p_tangent': gradient_p, 'gradient_logits': logits,
            'gradient_beta': delta * (1 - beta / k),
            'gradient_delta': -(beta - k) ** 2 / (2 * k)}


def directional(p, y, beta, delta, threshold, dp, dy, dbeta=0, ddelta=0):
    state = exact_state(p, y, beta, delta, threshold)
    p, y, u = state['p'], state['y'], state['u']
    beta, delta, s, k = state['beta'], state['delta'], state['s'], state['kappa']
    constant, active, ties = state['constant'], state['active'], state['ties']
    dp, dy = tuple(map(exact, dp)), tuple(map(exact, dy))
    dbeta, ddelta = exact(dbeta), exact(ddelta)
    need(len(dp) == len(dy) == len(p) and sum(dp) == 0, 'normalized probability tangent')
    a = sum(ui * dpi for ui, dpi in zip(u, dp)) - sum(p[i] * dy[i] for i in active)
    b = sum(ui * ui * dpi for ui, dpi in zip(u, dp)) - 2 * sum(p[i] * u[i] * dy[i] for i in active)
    dc = 2 * beta * delta * dbeta + beta * beta * ddelta
    right = (b + ddelta - s * s * dc - 2 * constant * s * a) / (2 * s)
    slope = constant * sum(p[i] for i in active) - 1
    need(slope > 0, 'strict positive directional-root slope')
    intercept = Q(0)
    dt = right / slope
    for i in sorted(ties, key=lambda i: (dy[i], i)):
        if dt <= dy[i]:
            break
        slope += constant * p[i]
        intercept += constant * p[i] * dy[i]
        dt = (right + intercept) / slope
    need((constant * sum(p[i] for i in active) - 1) * dt
         + constant * sum(p[i] * max(Q(0), dt - dy[i]) for i in ties) == right,
         'exact boundary tangent root equation')
    du = tuple(dt - dy[i] if i in active else max(Q(0), dt - dy[i]) if i in ties else Q(0)
               for i in range(len(p)))
    ds = sum(dpi * ui + pi * dui for pi, dpi, ui, dui in zip(p, dp, u, du))
    dk = -k * k * ds
    dq = tuple(dk * pi * ui + k * dpi * ui + k * pi * dui
               for pi, dpi, ui, dui in zip(p, dp, u, du))
    value_dot = (sum(qi * dyi for qi, dyi in zip(state['q'], dy))
                 + sum(gi * dpi for gi, dpi in zip(state['gradient_p_tangent'], dp))
                 + state['gradient_beta'] * dbeta + state['gradient_delta'] * ddelta)
    return {'state': state, 'direction': {'p': dp, 'y': dy, 'beta': dbeta, 'delta': ddelta},
            't_dot': dt, 's_dot': ds, 'kappa_dot': dk, 'q_dot': dq, 'u_dot': du,
            'value_dot': value_dot, 'root_direction_rhs': right,
            'scope': 'one-sided derivative along the supplied direction'}
