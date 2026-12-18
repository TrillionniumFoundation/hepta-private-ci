"""Independent mp fixed-duration leaves and exact segment enumeration for a narrow N=2 law."""
import mpmath as mp

import oracle as law


FIELDS = ("value", "work", "elapsed", "hits", "terminal_reward")


def grid(quantum):
    return tuple(mp.mpf(quantum) * j for j in range(1, int(4 / quantum) + 1))


def allowed(m, s, a, L):
    return s["progress"][a["mode"]] < m["limits"][a["mode"]] and mp.mpf(s["t"]) + L <= m["H"] and mp.mpf(s["B"]) - mp.mpf(a["c_B"]) * L - a["k_B"] >= m["e_B"]


def emit(m, s):
    return {"value": law.reward(m, s) - m["emit_U"], "work": mp.mpf(m["e_B"]), "elapsed": mp.mpf(0), "hits": mp.mpf(0), "terminal_reward": law.reward(m, s), "action": -1, "duration": mp.mpf(0)}


def atom(m, s, index, L):
    """The selected duration is explicit; m['H'] is never replaced."""
    a, r = m["actions"][index], law.rho(m, s)
    L = mp.mpf(L)
    F = law.cdf(a["gap"], a["mu"], a["sigma"], L)
    duration = law.mean_duration(a["gap"], a["mu"], a["sigma"], L)
    g0 = law.reward(m, s)
    gain = law.reward(m, law.after(s, a, mp.mpf(0), True)) - g0
    A_h, A_n = g0 + gain - m["emit_U"] - a["k_U"], g0 - m["emit_U"]
    C = mp.mpf(a["c_U"]) + mp.mpf(m["budget_credit"]) * a["c_B"] + m["lateness"]
    if a["delta"] != 0:
        qh = lambda u: -mp.mpf(a["c_U"]) * u - a["k_U"] + mp.exp(-mp.mpf(a["delta"]) * u) * (law.reward(m, law.after(s, a, u, True)) - m["emit_U"])
        qn = -mp.mpf(a["c_U"]) * L + mp.exp(-mp.mpf(a["delta"]) * L) * (law.reward(m, law.after(s, a, L, False)) - m["emit_U"])
        moment = mp.quad(lambda u: law.density(a, u) * (qh(u) if r == 0 else mp.exp(-r * qh(u))), [0, L], maxdegree=8) + (1 - F) * (qn if r == 0 else mp.exp(-r * qn))
        value = moment if r == 0 else -mp.log(moment) / r
    elif r == 0:
        value = A_h * F + A_n * (1 - F) - C * duration
    else:
        radicand = mp.mpf(a["mu"])**2 - 2 * mp.mpf(a["sigma"])**2 * r * C
        if radicand < 0:
            raise ValueError("registered mp closed leaf requires a real root")
        drift = mp.sqrt(radicand)
        transform = mp.exp(mp.mpf(a["gap"]) * (mp.mpf(a["mu"]) - drift) / mp.mpf(a["sigma"])**2) * law.cdf(a["gap"], drift, a["sigma"], L)
        value = -mp.log(mp.exp(-r * A_h) * transform + mp.exp(-r * A_n + r * C * L) * (1 - F)) / r
    return {"value": value, "work": mp.mpf(m["e_B"]) + a["c_B"] * duration + a["k_B"] * F, "elapsed": duration, "hits": F, "terminal_reward": g0 + F * gain - (mp.mpf(m["budget_credit"]) * a["c_B"] + m["lateness"]) * duration, "action": index, "duration": L}


def one(m, s, quantum):
    alternatives = [emit(m, s)]
    for index, a in enumerate(m["actions"]):
        alternatives += [atom(m, s, index, L) for L in grid(quantum) if allowed(m, s, a, L)]
    return max(alternatives, key=lambda x: x["value"])


def two(m, s, quantum):
    """All child choices are constant between exact time/budget feasibility breakpoints."""
    if any(m[k] != 0 for k in ("budget_credit", "lateness", "rho_time")) or any(a["delta"] != 0 for a in m["actions"]):
        raise ValueError("segment oracle requires time/budget-independent leaf rewards/risk and delta=0")
    alternatives = [emit(m, s)]
    for index, a in enumerate(m["actions"]):
        for L in grid(quantum):
            if not allowed(m, s, a, L):
                continue
            progress = law.after(s, a, mp.mpf(0), True)["progress"]
            points = [mp.mpf(0), L]
            for b in m["actions"]:
                if progress[b["mode"]] >= m["limits"][b["mode"]]:
                    continue
                for length in grid(quantum):
                    points.extend((mp.mpf(m["H"]) - s["t"] - length, (mp.mpf(s["B"]) - a["k_B"] - m["e_B"] - b["k_B"] - mp.mpf(b["c_B"]) * length) / a["c_B"]))
            points = sorted(set(u for u in points if 0 <= u <= L))
            r, totals, moment, segments = law.rho(m, s), {k: mp.mpf(0) for k in FIELDS}, mp.mpf(0), []
            for left, right in zip(points[:-1], points[1:]):
                child = one(m, law.after(s, a, (left + right) / 2, True), quantum)
                Fl, Fr = (law.cdf(a["gap"], a["mu"], a["sigma"], u) for u in (left, right))
                prob = Fr - Fl
                truncated = lambda u, F: mp.mpf(0) if u == 0 else law.mean_duration(a["gap"], a["mu"], a["sigma"], u) - u * (1 - F)
                first = truncated(right, Fr) - truncated(left, Fl)
                q0 = child["value"] - a["k_U"]
                if r == 0:
                    moment += q0 * prob - a["c_U"] * first
                else:
                    radicand = mp.mpf(a["mu"])**2 - 2 * mp.mpf(a["sigma"])**2 * r * a["c_U"]
                    if radicand < 0:
                        raise ValueError("registered mp outer transform requires a real root")
                    drift = mp.sqrt(radicand)
                    integral = mp.exp(mp.mpf(a["gap"]) * (mp.mpf(a["mu"]) - drift) / mp.mpf(a["sigma"])**2) * (law.cdf(a["gap"], drift, a["sigma"], right) - law.cdf(a["gap"], drift, a["sigma"], left))
                    moment += mp.exp(-r * q0) * integral
                totals["work"] += a["c_B"] * first + (mp.mpf(a["k_B"]) + child["work"]) * prob
                totals["elapsed"] += first + child["elapsed"] * prob
                totals["hits"] += (1 + child["hits"]) * prob
                totals["terminal_reward"] += child["terminal_reward"] * prob
                segments.append({"left": left, "right": right, "child_action": child["action"], "child_duration": child["duration"], "child_value": child["value"], "physical_mass": prob})
            S = 1 - law.cdf(a["gap"], a["mu"], a["sigma"], L)
            timeout_reward = law.reward(m, law.after(s, a, L, False))
            qn = timeout_reward - m["emit_U"] - mp.mpf(a["c_U"]) * L
            moment += S * (qn if r == 0 else mp.exp(-r * qn))
            totals["value"] = moment if r == 0 else -mp.log(moment) / r
            totals["work"] += S * (mp.mpf(a["c_B"]) * L + m["e_B"])
            totals["elapsed"] += S * L
            totals["terminal_reward"] += S * timeout_reward
            alternatives.append({**totals, "action": index, "duration": L, "segments": segments})
    return {"decision": max(alternatives, key=lambda x: x["value"]), "alternatives": alternatives}
