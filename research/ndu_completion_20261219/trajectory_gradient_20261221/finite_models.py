"""Independent rational finite models; no repository models or datasets."""
from fractions import Fraction as Q
from itertools import product


def add(x, y):
    return tuple(a + b for a, b in zip(x, y, strict=True))


def scale(c, x):
    return tuple(c * a for a in x)


def dot(x, y):
    return sum((a * b for a, b in zip(x, y, strict=True)), Q(0))


def mean(rows, key):
    first = rows[0][key]
    if isinstance(first, tuple):
        return tuple(sum((r['prob'] * r[key][k] for r in rows), Q(0)) for k in range(len(first)))
    return sum((r['prob'] * r[key] for r in rows), Q(0))


def primitive(theta, phi, fee, e, token, action):
    h = theta
    confidence = theta if token else 1 - theta
    payload = theta * theta + Q(e, 4) + Q(token, 8)
    rho = (1 + phi + h + confidence + payload) / 8
    token_p = theta if token else 1 - theta
    action_p = rho if action else 1 - rho
    prob = (Q(2, 3) if e else Q(1, 3)) * token_p * action_p
    quality = (payload + action * theta + token) / 3
    cost = 1 + 2 * action
    return dict(prob=prob, rho=rho, payload=payload, quality=quality,
                cost=cost, value=quality - fee * cost)


def joint_terms(theta, phi, fee, e, token, action):
    r = primitive(theta, phi, fee, e, token, action)
    path = ((2 * theta + action) / 3, Q(0))
    token_score = (Q(token) / theta - Q(1 - token) / (1 - theta), Q(0))
    rho_theta = (1 + (1 if token else -1) + 2 * theta) / 8
    factor = Q(action) / r['rho'] - Q(1 - action) / (1 - r['rho'])
    actor_score = scale(factor, (rho_theta, Q(1, 8)))
    score = add(token_score, actor_score)
    return dict(**r, e=e, token=token, action=action, path=path,
                token_score=token_score, actor_score=actor_score, score=score,
                gradient=add(path, scale(r['value'], score)))


def coupled_rows(theta, phi, fee):
    return [joint_terms(theta, phi, fee, e, token, action)
            for e, token, action in product((0, 1), repeat=3)]


def integrated(theta, phi, fee):
    # Closed integration over action, then token, then e: not leaf differentiation.
    rho_bar = (2 + phi - Q(7, 8) * theta + 3 * theta * theta + Q(1, 6)) / 8
    delta = theta / 3 - 2 * fee
    value = theta * theta / 3 + Q(1, 18) + 3 * theta / 8 - fee + delta * rho_bar
    gradient = (2 * theta / 3 + Q(3, 8) + rho_bar / 3
                + delta * (-Q(7, 8) + 6 * theta) / 8, delta / 8)
    return value, gradient


def stencil(function, point, h=Q(1, 64)):
    # Exact derivative for a polynomial of degree <= 4, evaluated with Fractions.
    return (function(point - 2*h) - 8*function(point - h)
            + 8*function(point + h) - function(point + 2*h)) / (12*h)


def surrogate_derivative(theta, phi, fee, row, baseline, coordinate):
    anchor_p, coefficient = row['prob'], row['value'] - baseline

    def shifted(x):
        t, p = (x, phi) if coordinate == 0 else (theta, x)
        new = primitive(t, p, fee, row['e'], row['token'], row['action'])
        return new['value'] + coefficient * new['prob'] / anchor_p

    return stencil(shifted, theta if coordinate == 0 else phi)


def cancellation_rows(cost):
    theta = Q(1, 2)
    return [dict(prob=theta, value=theta-cost, path=(Q(-1),), score=(Q(2),)),
            dict(prob=theta, value=theta-cost, path=(Q(1),), score=(Q(-2),))]


def batch_rows(theta, n):
    outcomes = (dict(prob=theta, value=theta, path=Q(1), score=1/theta),
                dict(prob=1-theta, value=1-theta, path=Q(-1), score=-1/(1-theta)))
    rows = []
    for choices in product((0, 1), repeat=n):
        chosen = [outcomes[k] for k in choices]
        prob = Q(1)
        for item in chosen:
            prob *= item['prob']
        average = sum((r['value'] for r in chosen), Q(0)) / n
        path = sum((r['path'] for r in chosen), Q(0)) / n
        centered = sum(((r['value'] - average) * r['score'] for r in chosen), Q(0)) / n
        loo = None
        if n > 1:
            loo = sum((r['path'] + (r['value'] - (n*average-r['value'])/(n-1))*r['score']
                       for r in chosen), Q(0)) / n
        rows.append(dict(choices=list(choices), prob=prob, path=path, centered_score=centered,
                         self_including=path+centered, loo=loo,
                         corrected_score=None if n == 1 else path + Q(n, n-1)*centered,
                         incorrectly_scaled_all=None if n == 1 else Q(n, n-1)*(path+centered)))
    return rows
