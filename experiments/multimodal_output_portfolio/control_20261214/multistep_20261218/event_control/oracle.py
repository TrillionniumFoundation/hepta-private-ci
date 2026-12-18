"""Independent mp arithmetic: closed first-hit transforms and event-count renewal law."""
import itertools

import mpmath as mp


def number(x):
    return mp.mpf(x)


def reward(m, s):
    return number(m["base"]) + mp.fsum(number(g) * n for g, n in zip(m["gains"], s["progress"])) + (number(m["bonus"]) if all(s["progress"]) else 0) + number(m["budget_credit"]) * (number(s["B"]) - m["e_B"]) - number(m["lateness"]) * s["t"]


def rho(m, s):
    return number(m["rho_base"]) + number(m["rho_time"]) * s["t"] / m["H"] + number(m["rho_missing"]) * sum(n == 0 for n in s["progress"]) / len(s["progress"])


def cdf(distance, drift, sigma, T):
    if T <= 0:
        return mp.mpf(0)
    a, mu, sig, T = map(number, (distance, drift, sigma, T))
    phi = lambda z: mp.erfc(-z / mp.sqrt(2)) / 2
    return phi((mu * T - a) / (sig * mp.sqrt(T))) + mp.exp(2 * mu * a / sig**2) * phi((-mu * T - a) / (sig * mp.sqrt(T)))


def mean_duration(distance, drift, sigma, T):
    a, mu, sig, T = map(number, (distance, drift, sigma, T))
    F = cdf(a, mu, sig, T)
    phi = lambda z: mp.erfc(-z / mp.sqrt(2)) / 2
    if mu == 0:
        truncated = mp.sqrt(2 / mp.pi) * a * mp.sqrt(T) / sig * mp.exp(-a**2 / (2 * sig**2 * T)) - a**2 / sig**2 * F
    else:
        truncated = a / mu * (phi((mu * T - a) / (sig * mp.sqrt(T))) - mp.exp(2 * mu * a / sig**2) * phi((-mu * T - a) / (sig * mp.sqrt(T))))
    return truncated + T * (1 - F)


def geometry(m, s, index):
    a = m["actions"][index]
    if s["progress"][a["mode"]] >= m["limits"][a["mode"]] or number(s["B"]) <= number(m["e_B"]) + a["k_B"]:
        return a, mp.mpf(0)
    return a, min(number(m["H"]) - s["t"], (number(s["B"]) - m["e_B"] - a["k_B"]) / a["c_B"])


def after(s, a, u, hit):
    progress = list(s["progress"])
    if hit:
        progress[a["mode"]] += 1
    return {"t": number(s["t"]) + u, "B": number(s["B"]) - number(a["c_B"]) * u - (number(a["k_B"]) if hit else 0), "progress": progress}


def density(a, u):
    if u == 0:
        return mp.mpf(0)
    gap, mu, sig = map(number, (a["gap"], a["mu"], a["sigma"]))
    return gap * mp.exp(-(gap - mu * u)**2 / (2 * sig**2 * u)) / (sig * mp.sqrt(2 * mp.pi * u**3))


def one_action(m, s, index):
    a, T = geometry(m, s, index)
    emit = reward(m, s) - m["emit_U"]
    if T <= 0:
        return emit
    risk = rho(m, s)
    F = cdf(a["gap"], a["mu"], a["sigma"], T)
    if a["delta"] != 0:
        qh = lambda u: -number(a["c_U"]) * u - a["k_U"] + mp.exp(-number(a["delta"]) * u) * (reward(m, after(s, a, u, True)) - m["emit_U"])
        qn = -number(a["c_U"]) * T + mp.exp(-number(a["delta"]) * T) * (reward(m, after(s, a, T, False)) - m["emit_U"])
        if risk == 0:
            return mp.quad(lambda u: density(a, u) * qh(u), [0, T], maxdegree=8) + (1 - F) * qn
        moment = mp.quad(lambda u: density(a, u) * mp.exp(-risk * qh(u)), [0, T], maxdegree=8) + (1 - F) * mp.exp(-risk * qn)
        return -mp.log(moment) / risk
    A_h = reward(m, after(s, a, mp.mpf(0), True)) - m["emit_U"] - a["k_U"]
    C = number(a["c_U"]) + number(m["budget_credit"]) * a["c_B"] + m["lateness"]
    if risk == 0:
        return A_h * F + emit * (1 - F) - C * mean_duration(a["gap"], a["mu"], a["sigma"], T)
    radicand = number(a["mu"])**2 - 2 * number(a["sigma"])**2 * risk * C
    if radicand < 0:
        raise ValueError("registered closed-transform oracle requires real root")
    drift = mp.sqrt(radicand)
    I = mp.exp(number(a["gap"]) * (number(a["mu"]) - drift) / number(a["sigma"])**2) * cdf(a["gap"], drift, a["sigma"], T)
    moment = mp.exp(-risk * A_h) * I + mp.exp(-risk * emit + risk * C * T) * (1 - F)
    return -mp.log(moment) / risk


def one_step(m, s, requested=None):
    emit = reward(m, s) - m["emit_U"]
    if requested == -1:
        return emit
    if requested is not None:
        return one_action(m, s, requested)
    return max([emit] + [one_action(m, s, j) for j in range(len(m["actions"]))])


def two_step(m, s, first=None, second=None):
    """Independent analytic inner actions; mp outer integral with explicit switch splits."""
    alternatives = [(-1, reward(m, s) - m["emit_U"])]
    for index in range(len(m["actions"])):
        if first is not None and first != index:
            continue
        a, T = geometry(m, s, index)
        if T <= 0:
            continue
        risk = rho(m, s)
        F = cdf(a["gap"], a["mu"], a["sigma"], T)
        qh = lambda u: -number(a["c_U"]) * u - a["k_U"] + mp.exp(-number(a["delta"]) * u) * one_step(m, after(s, a, u, True), second)
        qn = -number(a["c_U"]) * T + mp.exp(-number(a["delta"]) * T) * (reward(m, after(s, a, T, False)) - m["emit_U"])
        points = [mp.mpf(0), T]
        for b in m["actions"]:
            free = number(s["B"]) - a["k_B"] - m["e_B"] - b["k_B"]
            points += [free / a["c_B"]]
            if b["c_B"] != a["c_B"]:
                points += [(number(b["c_B"]) * (number(m["H"]) - s["t"]) - free) / (number(b["c_B"]) - a["c_B"])]
        points = sorted(set(p for p in points if 0 <= p <= T))
        if second is None:
            choices = [-1] + list(range(len(m["actions"])))
            functions = {j: (lambda u, j=j: one_step(m, after(s, a, u, True), j)) for j in choices}
            grid = sorted(set(points + [T * j / 32 for j in range(33)]))
            roots = []
            for left, right in zip(grid[:-1], grid[1:]):
                for j, k in itertools.combinations(choices, 2):
                    fn = lambda u: functions[j](u) - functions[k](u)
                    lo, hi, flo, fhi = left, right, fn(left), fn(right)
                    if flo * fhi < 0:
                        for _ in range(70):
                            mid = (lo + hi) / 2
                            fmid = fn(mid)
                            if flo * fmid <= 0:
                                hi = mid
                            else:
                                lo, flo = mid, fmid
                        roots.append((lo + hi) / 2)
            points = sorted(set(points + roots))
        if risk == 0:
            q = mp.quad(lambda u: density(a, u) * qh(u), points, maxdegree=8) + (1 - F) * qn
        else:
            moment = mp.quad(lambda u: density(a, u) * mp.exp(-risk * qh(u)), points, maxdegree=8) + (1 - F) * mp.exp(-risk * qn)
            q = -mp.log(moment) / risk
        alternatives.append((index, q))
    return alternatives[-1][1] if first is not None else max(v for _, v in alternatives)


def renewal(m, s, events):
    """Constant-risk, zero utility fees/discount, one identical reset cell, deadline limited."""
    a = m["actions"][0]
    T = number(m["H"]) - s["t"]
    if len(m["actions"]) != 1 or s["progress"] != [0] or any(m[k] != 0 for k in ("bonus", "budget_credit", "lateness", "rho_time", "rho_missing")) or any(a[k] != 0 for k in ("c_U", "k_U", "delta")) or number(s["B"]) - number(a["c_B"]) * T - events * number(a["k_B"]) < m["e_B"]:
        raise ValueError("outside registered renewal comparison")
    hits = [mp.mpf(1)] + [cdf(number(a["gap"]) * n, a["mu"], a["sigma"], T) for n in range(1, events + 1)] + [mp.mpf(0)]
    probabilities = [hits[n] - hits[n + 1] for n in range(events + 1)]
    count = mp.fsum(n * probabilities[n] for n in range(events + 1))
    elapsed = mean_duration(number(a["gap"]) * events, a["mu"], a["sigma"], T)
    values = [number(m["base"]) + number(m["gains"][0]) * n - m["emit_U"] for n in range(events + 1)]
    risk = number(m["rho_base"])
    value = mp.fsum(p * v for p, v in zip(probabilities, values)) if risk == 0 else -mp.log(mp.fsum(p * mp.exp(-risk * v) for p, v in zip(probabilities, values))) / risk
    return {"value": value, "work": number(m["e_B"]) + number(a["c_B"]) * elapsed + number(a["k_B"]) * count, "elapsed": elapsed, "hits": count, "terminal_reward": number(m["base"]) + number(m["gains"][0]) * count}
