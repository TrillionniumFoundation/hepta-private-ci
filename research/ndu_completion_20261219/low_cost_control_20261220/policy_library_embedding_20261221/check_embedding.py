"""Exact finite checks of complete-contract embedding and safe selection bounds."""
import argparse
import hashlib
import itertools
import json
import time
import traceback
from fractions import Fraction as F
from pathlib import Path

C0, SCALE = 5792, 18000
REFINE = {"T": 3200, "I": 4928}
ROUTES = ((), ("T",), ("I",), ("T", "I"), ("I", "T"))
BUDGETS = (5791, 5792, 6080, 7328, 8992, 9568, 10720, 11296,
           12064, 13792, 13920, 14496, 16992, 18000)
KAPPAS, PRICES = (0, 1, 288), (F(0), F(1, 200000))
MODES = ("stop", "image", "budget", "branch")
CONTRACTS = [("static", 0, 0, route) for route in ROUTES] + [
    (mode, actor, anchor, ())
    for actor, anchors in ((288, (6080, 14496, 18000)),
                          (1536, (7328, 16992, 18000)))
    for anchor in anchors for mode in MODES]
ASSERTIONS = 0


def require(condition, message):
    global ASSERTIONS
    ASSERTIONS += 1
    if not condition:
        raise AssertionError(message)


def name(contract):
    mode, actor, anchor, route = contract
    return f"{mode}:a{actor}:b{anchor}:" + ("".join(route) or "STOP")


def complete_cost(route, actor):
    return C0 + sum(REFINE[a] for a in route) + actor * (1 if not route else 2)


def menu(budget, actor):
    return tuple(route for route in ROUTES if complete_cost(route, actor) <= budget)


def choose(mode, budget, spent, token, image, allowed):
    r = F(budget - spent, SCALE)
    logits = {"stop": (F(3), F(0), F(-1)),
              "image": (F(1), F(0), F(2)),
              "budget": (F(3, 5) - r, F(0), F(-2)),
              "branch": (F(1, 2), 1 - F(token, 2), F(3, 4) + F(image, 8))}[mode]
    # No latent label is accepted by this public-information policy.
    return max(allowed, key=lambda a: (logits[("STOP", "T", "I").index(a)],
                                      -("STOP", "T", "I").index(a)))


def reference(contract):
    """Potential-outcome enumeration; menu membership, not reserve arithmetic."""
    mode, actor, anchor, fixed = contract
    law = {}
    for y, z, w in itertools.product((0, 1), repeat=3):
        probability = F(1, 2) * (F(2, 3) if z == y else F(1, 3))
        probability *= F(3, 4) if w == y else F(1, 4)
        token, image, route = z, 0, ()
        while len(route) < 2:
            if mode == "static":
                action = fixed[len(route)] if len(route) < len(fixed) else "STOP"
            else:
                allowed = ["STOP"] + [a for a in ("T", "I") if any(
                    r[:len(route) + 1] == route + (a,) for r in menu(anchor, actor))]
                spent = C0 + sum(REFINE[a] for a in route) + actor * len(route)
                action = choose(mode, anchor, spent, token, image, allowed)
            if action == "STOP":
                break
            if action == "T":
                token = w
            else:
                image = token
            route += (action,)
        cost = complete_cost(route, actor)
        leaf = (y, z, token, image, route, cost, cost)
        law[leaf] = law.get(leaf, F(0)) + probability
    return law


def execute(contract, budget, kappa, cap, mode="embed", feature="anchor"):
    """Recursive physical emissions and separate shadow/actual cost ledgers."""
    policy, actor, anchor, fixed = contract
    admission = cap + kappa if mode == "embed" or policy == "static" else C0 + actor + kappa
    if budget < admission:
        return None
    law = {}

    def walk(y, z, token, image, route, spent, probability):
        require(spent + kappa <= budget, "physical prefix exceeds hard budget")
        if len(route) == 2:
            action, next_spent = "STOP", spent  # No third actor call.
        elif policy == "static":
            action = fixed[len(route)] if len(route) < len(fixed) else "STOP"
            next_spent = spent
        else:
            next_spent = spent + actor
            require(next_spent + kappa <= budget, "actor call exceeds hard budget")
            mask_budget = anchor if mode == "embed" else budget
            mask_spent = next_spent if mode == "embed" else next_spent + kappa
            allowed = ["STOP"]
            for action in ("T", "I"):
                reserve = actor if not route else 0
                if action not in route and mask_spent + REFINE[action] + reserve <= mask_budget:
                    allowed.append(action)
            view_budget = anchor if feature == "anchor" else budget
            view_spent = spent if feature == "anchor" else spent + kappa
            action = choose(policy, view_budget, view_spent, token, image, allowed)
        if action == "STOP":
            leaf = (y, z, token, image, route, next_spent, next_spent + kappa)
            law[leaf] = law.get(leaf, F(0)) + probability
            return
        next_spent += REFINE[action]
        if action == "I":
            walk(y, z, token, token, route + (action,), next_spent, probability)
        else:
            for token2 in (0, 1):
                weight = F(3, 4) if token2 == y else F(1, 4)
                walk(y, z, token2, image, route + (action,), next_spent, probability * weight)

    for y, z in itertools.product((0, 1), repeat=2):
        walk(y, z, z, 0, (), C0, F(1, 2) * (F(2, 3) if z == y else F(1, 3)))
    require(sum(law.values()) == 1, "physical probability mass")
    return law


def shifted(law, kappa):
    return {leaf[:-1] + (leaf[-1] + kappa,): probability for leaf, probability in law.items()}


def value(law, price, reward="joint"):
    total = F(0)
    for (y, _z, token, image, route, _shadow, actual), probability in law.items():
        quality = F(token == y) * (1 - F((image - y) ** 2, 2))
        if reward == "initial":
            quality = F(not route)
        total += probability * (quality - price * actual)
    return total


def packed(law):
    return [{"leaf": leaf, "probability": probability,
             "logical_generator_draws": 1 + ("T" in leaf[4])}
            for leaf, probability in sorted(law.items())]


def json_text(value):
    def fraction(item):
        if isinstance(item, F):
            return f"{item.numerator}/{item.denominator}"
        raise TypeError(type(item).__name__)
    return json.dumps(value, sort_keys=True, default=fraction, ensure_ascii=False)


def source_ids():
    root = Path(__file__).resolve().parent
    return {f: {"bytes": len((root / f).read_bytes()),
                "sha256": hashlib.sha256((root / f).read_bytes()).hexdigest()}
            for f in ("THEORY_ZH.md", "PROTOCOL.md", "check_embedding.py")}


def check_all(emit, output):
    laws = {name(c): reference(c) for c in CONTRACTS}
    caps = {key: max(leaf[-1] for leaf in law) for key, law in laws.items()}
    require(len(laws) == 29, "29 distinct complete contracts")
    for c in CONTRACTS:
        require(sum(laws[name(c)].values()) == 1, "reference probability mass")
        if c[0] != "static":
            require(caps[name(c)] <= c[2], "reference anchor feasibility")
    (output / "baseline_contracts.json").write_text(json_text([
        {"contract": c, "id": name(c), "cap": caps[name(c)], "law": packed(laws[name(c)])}
        for c in CONTRACTS]) + "\n", encoding="utf-8")
    for c, budget, kappa in itertools.product(CONTRACTS, BUDGETS, KAPPAS):
        law = execute(c, budget, kappa, caps[name(c)])
        feasible = caps[name(c)] + kappa <= budget
        require((law is not None) == feasible, "complete-contract admission")
        record = {"contract": name(c), "budget": budget, "kappa_MAC": kappa, "admitted": feasible}
        if feasible:
            require(law == shifted(laws[name(c)], kappa), "coupled old trajectory law")
            require(all(value(law, p) == value(laws[name(c)], p) - p * kappa
                        for p in PRICES), "linear-cost value shift")
            record.update(law=packed(law), values=[value(law, p) for p in PRICES])
        emit("embedding", record)
    programs = [(name(c), k, caps[name(c)] + k, shifted(laws[name(c)], k))
                for c, k in itertools.product(CONTRACTS, KAPPAS)]
    for price in PRICES:
        old_best = None
        for budget in BUDGETS:
            admitted = [(value(law, price), key, k) for key, k, cap, law in programs if cap <= budget]
            best = max(admitted, default=None)
            require(old_best is None or (best is not None and best[0] >= old_best[0]), "nested envelope")
            emit("library", {"budget": budget, "price": price, "admitted_count": len(admitted),
                             "selected": best, "empty_library_is_undefined": best is None})
            old_best = best
    incumbent = ("static", 0, 0, ("T",))
    triples = [(incumbent, 0), (("branch", 288, 18000, ()), 1), (("static", 0, 0, ()), 0)]
    epsilon = F(1, 20)
    for budget, price, styles in itertools.product(BUDGETS, PRICES, itertools.product(range(4), repeat=3)):
        keys = [name(c) for c, _ in triples]
        admitted = [i for i, (c, k) in enumerate(triples) if caps[name(c)] + k <= budget]
        record = {"budget": budget, "price": price, "styles": styles, "admitted_indices": admitted}
        if 0 not in admitted:
            record.update(applicable=False, reason="incumbent does not fit")
        else:
            js = [value(shifted(laws[name(c)], k), price) for c, k in triples]
            bounds = [(j - epsilon * (style in (1, 3)), j + epsilon * (style in (2, 3)))
                      for j, style in zip(js, styles)]
            require(all(lo <= j <= hi for j, (lo, hi) in zip(js, bounds)), "simultaneous event")
            winner = max(admitted, key=lambda i: (bounds[i][0], -i))
            improvement = bounds[winner][0] - bounds[0][1]
            selected = winner if improvement >= 0 else 0
            lower = max(F(0), improvement)
            require(js[selected] - js[0] >= lower, "safe improvement lower bound")
            record.update(applicable=True, contracts=keys, values=js, intervals=bounds,
                          selected=selected, gain=js[selected] - js[0], lower_bound=lower)
        emit("safe_selection", record)
    for actor, policy in itertools.product((288, 1536), MODES):
        c = (policy, actor, 18000, ())
        previous = None
        full_cap = max(complete_cost(route, actor) for route in ROUTES)
        require(full_cap == (14496 if actor == 288 else 16992), "full-route cap")
        for budget in BUDGETS:
            law = execute(c, budget, 0, caps[name(c)], mode="shield")
            available = menu(budget, actor)
            if law is not None:
                if previous is not None and previous[0] == available:
                    require(law == previous[1], "same complete menu: identical law")
                if budget >= full_cap:
                    require(law == laws[name(c)], "complete-menu old-anchor equivalence")
                previous = available, law
            emit("shield", {"contract": name(c), "budget": budget, "admitted": law is not None,
                            "menu": available, "law": None if law is None else packed(law)})
    for actor, used, budget, delta in itertools.product((288, 1536), ((), ("T",), ("I",)),
                                                       BUDGETS, (F(-2), F(1, 3), F(2))):
        spent = C0 + sum(REFINE[a] + actor for a in used)
        r = F(budget - spent, SCALE)
        shift = delta * (r - F(SCALE - C0, SCALE))
        shift += sum(delta * F(REFINE[a] + actor, SCALE) for a in used)
        expected = delta * F(budget - SCALE, SCALE)
        require(shift == expected, "single-anchor real-coordinate null direction")
        emit("null_direction", {"actor": actor, "used": used, "budget": budget,
                                "delta": delta, "logit_shift": shift, "expected": expected})
    counterexamples(emit)


def counterexamples(emit):
    price = PRICES[1]
    c = ("budget", 288, 14496, ())
    old = reference(c)
    new = execute(c, 18000, 0, 6080, mode="shield", feature="physical")
    require(value(new, price, "initial") - value(old, price, "initial") == -1 - 3488 * price,
            "larger real budget changes coordinate and lowers value")
    emit("counterexample", {"id": "coordinate_drift", "old": packed(old), "new": packed(new),
                            "value_change": -1 - 3488 * price})
    c = ("image", 288, 6080, ())
    old, new = reference(c), execute(c, 14496, 0, 6080, mode="shield")
    require(old != new and {x[4] for x in old} == {()} and {x[4] for x in new} == {("I",)},
            "retaining coordinate but changing old mask is not embedding")
    emit("counterexample", {"id": "mask_drift", "old": packed(old), "new": packed(new)})
    c = ("static", 0, 0, ("T",))
    old, new = reference(c), execute(c, 8993, 1, 8992)
    require(execute(c, 8992, 1, 8992) is None and new == shifted(old, 1), "dispatch MAC boundary")
    require(value(new, price) - value(old, price) == -price, "positive dispatch value charge")
    emit("counterexample", {"id": "dispatch_MAC", "old_cap": 8992, "wrapped_cap": 8993,
                            "tight_budget_rejected": True, "value_change": -price})
    resources, budget = (8992, 1), (8992, 1)
    require(all(k <= b for k, b in zip(resources, budget)), "time and MAC dimensions remain distinct")
    require(F(1, 2) - F(1) == F(-1, 2), "separate delayed terminal discount example")
    emit("counterexample", {"id": "dispatch_time", "units": ["MAC", "abstract_time"],
                            "resources": resources, "budget": budget, "kappa_MAC": 0,
                            "terminal_discount_old": F(1), "terminal_discount_new": F(1, 2)})
    bounds, js = ((F(0), F(1)), (F(9, 10), F(9, 10))), (F(1), F(9, 10))
    naive = max(range(2), key=lambda i: bounds[i][0])
    safe = naive if bounds[naive][0] >= bounds[0][1] else 0
    require(js[naive] < js[0] and safe == 0, "max-L alone cannot protect incumbent")
    emit("counterexample", {"id": "unguarded_max_L", "intervals": bounds, "values": js,
                            "naive_selected": naive, "safe_selected": safe})
    c = ("image", 288, 18000, ())
    small = execute(c, 6080, 0, 11296, mode="shield")
    large = execute(c, 11296, 0, 11296, mode="shield")
    change = value(large, price, "initial") - value(small, price, "initial")
    require(change == -1 - 5216 * price, "menu expansion can lower utility")
    emit("counterexample", {"id": "menu_expansion", "small": packed(small),
                            "large": packed(large), "value_change": change})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started, counts = time.perf_counter(), {}
    before = source_ids()
    try:
        freeze_raw = Path(__file__).with_name("SOURCE_FREEZE.json").read_bytes()
        require(json.loads(freeze_raw)["files"] == before, "frozen input identity")
        with (args.output / "cases.jsonl").open("w", encoding="utf-8") as stream:
            def emit(group, record):
                counts[group] = counts.get(group, 0) + 1
                stream.write(json_text({"group": group, "index": counts[group], **record}) + "\n")
            check_all(emit, args.output)
        require(counts == {"embedding": 1218, "library": 28, "safe_selection": 1792,
                           "shield": 112, "null_direction": 252, "counterexample": 6}, "frozen case counts")
        after = source_ids()
        require(before == after, "source inputs unchanged")
        summary = {"passed": True, "groups": counts, "case_count": sum(counts.values()),
                   "assertion_count": ASSERTIONS, "contracts": len(CONTRACTS),
                   "source_before": before, "source_after": after,
                   "freeze_sha256": hashlib.sha256(freeze_raw).hexdigest(),
                   "elapsed_seconds": time.perf_counter() - started}
        (args.output / "summary.json").write_text(json_text(summary) + "\n", encoding="utf-8")
        print(json_text(summary))
    except Exception:
        failure = {"passed": False, "groups_completed": counts, "source_before": before,
                   "assertion_count": ASSERTIONS, "traceback": traceback.format_exc(),
                   "elapsed_seconds": time.perf_counter() - started}
        (args.output / "failure.json").write_text(json_text(failure) + "\n", encoding="utf-8")
        raise


if __name__ == "__main__":
    main()
