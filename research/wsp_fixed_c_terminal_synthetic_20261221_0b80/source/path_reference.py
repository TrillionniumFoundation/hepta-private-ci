"""Independent history enumeration and payoff audit; no optimizer or Actor."""
from fractions import Fraction
import math
import struct


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def rational(x):
    require(type(x) in (int, float) and math.isfinite(x), "finite input word")
    f = float(x)
    require(type(x) is not int or int(f) == x, "integer round trip")
    return Fraction.from_float(struct.unpack("<d", struct.pack("<d", f))[0])


def limited(q):
    require(abs(q.numerator).bit_length() <= 16384 and q.denominator.bit_length() <= 16384,
            "reference Fraction cap")
    return q


def enumerate_fixed(world, raw_law, actions, check_budget=None):
    """Explicit path tree; shares no heap, merge, or row-normalization code."""
    states, masks = world["states"], world["masks"]
    require(world["root"] == 0 and len(states) == len(masks) == len(actions), "axes")
    stack = [(0, Fraction(0), Fraction(1), 0)]
    arrivals, structures = {}, {}
    calls = continuation = expected_fee = Fraction(0)
    nodes = leaves = 0
    while stack:
        if check_budget is not None:
            check_budget()
        i, charge, mass, branch_count = stack.pop()
        nodes += 1
        require(nodes <= 121 and branch_count <= 3, "fixed C history bound")
        a, state = actions[i], states[i]
        require(0 <= a < 6 and masks[i][a] and 0 <= state["tick"] <= 6, "legal action")
        calls = limited(calls + mass)
        if a in (0, 4, 5):
            leaves += 1
            require(leaves <= 27, "terminal history bound")
            p = rational(raw_law["posterior"][i])
            require(0 <= p <= 1, "posterior")
            q = 1 - p if a == 4 else p
            key = f"{i}:{charge.numerator}/{charge.denominator}"
            if key not in arrivals:
                arrivals[key] = dict(key=key, state_index=i, fee=charge, mass=Fraction(0),
                                     correct=q, positive_p=p, can_commit=a in (4, 5),
                                     original_action=a, formal_histories=0,
                                     owner_fee_word=rational(state["charges"]))
            row = arrivals[key]
            require(row["correct"] == q and row["original_action"] == a, "merged terminal identity")
            row["mass"] = limited(row["mass"] + mass)
            row["formal_histories"] += 1
            continue
        continuation = limited(continuation + mass)
        outgoing = raw_law["edges"][i][a - 1]
        require(len(outgoing) in (1, 3) and state["tick"] < 6, "full selected row")
        weight_sum = limited(sum((rational(x[0]) for x in outgoing), Fraction(0)))
        require(weight_sum > 0, "positive normalization")
        signature = tuple((j, struct.pack("<d", float(c)).hex()) for _, j, c in outgoing)
        if i in structures:
            require(structures[i] == signature, "row identity")
        structures[i] = signature
        for weight, j, c in reversed(outgoing):
            require(type(j) is int and i < j < len(states), "topological child")
            require(states[j]["tick"] == state["tick"] + 1 and
                    states[j]["budget"] == state["budget"] - int(a == 2), "physical step")
            probability, fee = limited(rational(weight) / weight_sum), rational(c)
            require(probability >= 0 and fee >= 0, "positive row values")
            expected_fee = limited(expected_fee + mass * probability * fee)
            stack.append((j, limited(charge + fee), limited(mass * probability),
                          branch_count + int(len(outgoing) == 3)))
    rows = sorted(arrivals.values(), key=lambda r: (r["state_index"], r["fee"]))
    require(sum((r["mass"] for r in rows), Fraction(0)) == 1, "terminal mass")
    require(calls == continuation + 1, "decision count identity")
    require(expected_fee == sum((r["mass"] * r["fee"] for r in rows), Fraction(0)),
            "fee identity")
    return dict(rows=rows, fixed_C_structure=structures, calls=calls,
                continuation=continuation, task_fees=expected_fee,
                explicit_history_nodes=nodes, explicit_terminal_histories=leaves,
                original_submit_probability=sum((r["mass"] for r in rows if r["can_commit"]), Fraction(0)))


def audit_policy(rows, decisions_by_key, alpha):
    """Alternate-law evaluation preserves the nominal decision mapping."""
    require(type(alpha) is Fraction and 0 <= alpha < 1, "exact audit alpha")
    limited(alpha)
    require(type(decisions_by_key) is dict, "explicit frozen decision map")
    require(set(decisions_by_key) == {r["key"] for r in rows}, "complete frozen policy cells")
    losses = {}
    controls = retained = changed = random_draws = Fraction(0)
    for r in rows:
        x = decisions_by_key[r["key"]]
        require(type(x) is Fraction, "exact frozen decision probability")
        limited(x)
        require(0 <= x <= 1 and (r["can_commit"] or x == 0), "frozen terminal action family")
        mu, fee, q = r["mass"], r["fee"], r["correct"]
        require(all(type(v) is Fraction for v in (mu, fee, q)), "exact terminal audit row")
        for value in (mu, fee, q):
            limited(value)
        require(mu >= 0 and fee >= 0 and 0 <= q <= 1, "audit distribution domain")
        if r["can_commit"]:
            controls += mu
            retained += mu * x
            changed += mu * (1 - x)
            if 0 < x < 1:
                random_draws += mu
        for loss, probability in ((fee, mu * (1 - x)),
                                  (fee - 1, mu * x * q),
                                  (fee + 1, mu * x * (1 - q))):
            loss, probability = limited(loss), limited(probability)
            if probability:
                losses[loss] = limited(losses.get(loss, Fraction(0)) + probability)
    require(sum(losses.values(), Fraction(0)) == 1 and 0 <= alpha < 1, "audit unit PMF")
    average_reward = limited(-sum((l * p for l, p in losses.items()), Fraction(0)))
    # Quantile/hinge evaluation differs from the primary direct tail integral.
    cumulative, eta = Fraction(0), None
    for loss, probability in sorted(losses.items()):
        cumulative += probability
        if cumulative >= alpha:
            eta = loss
            break
    require(eta is not None, "loss quantile")
    excess = limited(sum((p * max(Fraction(0), l - eta) for l, p in losses.items()), Fraction(0)))
    risk = limited(eta + excess / (1 - alpha))
    return dict(payoff={-l: p for l, p in losses.items()}, mean=average_reward, cvar=risk,
                control_calls=limited(controls), retained_submit_probability=limited(retained),
                C_relative_first_change_probability=limited(changed),
                fractional_control_draws=limited(random_draws))
