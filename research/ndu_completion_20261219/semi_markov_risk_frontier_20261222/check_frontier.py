"""Saved Fraction qualification; no model, sampler, training or cloud dependency."""
import argparse
import hashlib
import importlib.util
import json
import sys
import traceback
from dataclasses import asdict
from fractions import Fraction as F
from itertools import product
from pathlib import Path

PLAN = {"cases": 120, "named_checks": 1752, "model_cases": 108,
        "full_policies": 228, "physical_leaves": 468, "counterexamples": 12}
SOURCES = ("THEORY_ZH.md", "frontier.py", "check_frontier.py", "PROTOCOL.md")
BUDGETS = (F(0), F(1, 2), F(1), F(2), F(4), F(8), F(12))
STEPS = (F(1, 2), F(1, 3))
X = None


def candidate_aggregate(mode):
    def aggregate(p, v):
        mean = sum((q * x for q, x in zip(p, v)), F(0))
        return mean if mode == "mean" else (mean + min(v)) / 2
    return aggregate


def fixture(mode, p, cap, deadline, fee):
    states = {"root": X.State(3, F(1), F(1)),
              "fast": X.State(2, F(2), F(2)),
              "slow": X.State(2, F(3), F(3)),
              "fast_refined": X.State(1, F(3), F(3)),
              "slow_refined": X.State(1, F(4), F(4))}
    terminals = (("done0", 2, 2, 0), ("doneF", 3, 4, 1),
                 ("doneS", 4, 7, 4), ("doneFR", 4, 8, 5),
                 ("doneSR", 5, 10, 8))
    for name, amount, quality, loss in terminals:
        charge = fee * amount + F(amount, 8)
        states[name] = X.State(0, F(amount), F(amount), True,
                               F(loss) + charge, F(quality) - charge)
    agg = candidate_aggregate(mode)
    def edge(child, receipt="settled"):
        return X.Edge(F(1), receipt, child, F(1), F(1))
    def action(name, child):
        return X.Action(name, (edge(child),), agg)
    actions = {"root": (action("STOP", "done0"), X.Action("generate", (
        X.Edge(p / 2, "fast", "fast", F(1), F(1), "hidden0"),
        X.Edge(p / 2, "fast", "fast", F(1), F(1), "hidden1"),
        X.Edge(1 - p, "slow", "slow", F(2), F(2), "hidden2")), agg)),
        "fast": (action("STOP", "doneF"), action("refine", "fast_refined")),
        "slow": (action("STOP", "doneS"), action("refine", "slow_refined")),
        "fast_refined": (action("STOP", "doneFR"),),
        "slow_refined": (action("STOP", "doneSR"),)}
    return X.Model(states, actions, F(cap), F(deadline), F(20))


def all_policies(m, key):
    """Independent exhaustive public policy tree; no frontier/pruning/budget calls."""
    s = m.states[key]
    if s.time > m.deadline or s.paid > m.cap:
        return []
    if s.complete:
        return [("done", ())]
    out = []
    for a in m.actions.get(key, ()):
        groups = {}
        for e in a.edges:
            groups.setdefault(e.receipt, set()).add(e.child)
        if any(len(children) != 1 for children in groups.values()):
            raise ValueError("oracle rejects hidden-state policy split")
        keys = tuple(groups)
        sets = [all_policies(m, next(iter(groups[o]))) for o in keys]
        for branches in product(*sets):
            out.append((a.name, tuple(zip(keys, branches))))
    return out


def replay(m, key, pi, mode):
    """Full atomic trajectories; risk is summed only after reaching all terminals."""
    s = m.states[key]
    if pi[0] == "done":
        return s.value, [(F(1), key, F(0), F(0), ())]
    a = next(a for a in m.actions[key] if a.name == pi[0])
    children, values, leaves = dict(pi[1]), [], []
    for e in a.edges:
        value, tail = replay(m, e.child, children[e.receipt], mode)
        values.append((e.probability, value))
        for mass, end, dt, dc, trace in tail:
            leaves.append((e.probability * mass, end, e.duration + dt,
                           e.cost + dc, ((a.name, e.receipt, e.hidden),) + trace))
    weighted = sum((p * v for p, v in values), F(0))
    if a.name == "reverse":
        result = -weighted
    elif mode == "mean":
        result = weighted
    else:
        result = (weighted + min(v for _, v in values)) / 2
    return result, leaves


def stats(m, key, pi, mode):
    value, leaves = replay(m, key, pi, mode)
    risk = sum((p * m.states[end].hinge for p, end, _, _, _ in leaves), F(0))
    return risk, value, leaves, max(len(x[4]) for x in leaves)


def obligations(m, key, entry):
    s = m.states[key]
    if entry.action == "done":
        return s.complete and s.hinge <= entry.risk
    a = next(a for a in m.actions[key] if a.name == entry.action)
    children = dict(entry.children)
    load = sum((e.probability * children[e.receipt].risk for e in a.edges), F(0))
    return load <= entry.risk and all(obligations(m, e.child, children[e.receipt])
                                      for e in a.edges)


def optimal(pairs, z):
    return max((v for r, v in pairs if r <= z), default=None)


def models(emit):
    policy_count = leaf_count = 0
    for mode, p, cap, deadline, fee in product(
            ("mean", "hybrid"), (F(1, 4), F(1, 2), F(3, 4)),
            (3, 4, 5), (3, 4, 5), (F(0), F(1, 4))):
        m = fixture(mode, p, cap, deadline, fee)
        ps = all_policies(m, "root")
        ss = [stats(m, "root", pi, mode) for pi in ps]
        policy_count += len(ps)
        leaf_count += sum(len(x[2]) for x in ss)
        pairs = {(x[0], x[1]) for x in ss}
        expected = {x for x in pairs if not any(
            y != x and y[0] <= x[0] and y[1] >= x[1] for y in pairs)}
        entries = X.frontier(m, "root")
        actual = {(e.risk, e.value) for e in entries}
        checks = [("exact_frontier", actual == expected),
                  ("public_witness", all(X.policy(e) in ps for e in entries)),
                  ("same_witness", all(stats(m, "root", X.policy(e), mode)[:2]
                                       == (e.risk, e.value) for e in entries))]
        ledger_ok = all(sum((x[0] for x in st[2]), F(0)) == 1 and all(
            m.states[end].complete and m.states[end].time == 1 + dt
            and m.states[end].paid == 1 + dc and 1 + dt <= deadline
            and 1 + dc <= cap for _, end, dt, dc, _ in st[2]) for st in ss)
        checks += [("all_atomic_ledgers", ledger_ok),
                   ("budget_values", all(optimal(actual, z) == optimal(pairs, z)
                                         for z in BUDGETS)),
                   ("inherited_budgets", all(obligations(m, "root", e) for e in entries))]
        grids = []
        for step in STEPS:
            grid = X.frontier(m, "root", step)
            gs = [stats(m, "root", X.policy(e), mode) for e in grid]
            checks += [(f"grid_{step}_public", all(X.policy(e) in ps for e in grid)),
                       (f"grid_{step}_upper", all(st[0] <= e.risk <= m.risk_bound
                            and st[1] == e.value for e, st in zip(grid, gs))),
                       (f"grid_{step}_inherit", all(obligations(m, "root", e) for e in grid)),
                       (f"grid_{step}_slack", all(any(e.risk <= r + (d + 1) * step
                            and e.value >= v for e in grid) for r, v, _, d in ss)),
                       (f"grid_{step}_budget", all(
                            X.select(grid, z) is None or (optimal(pairs, z) is not None
                            and X.select(grid, z).value <= optimal(pairs, z))
                            for z in BUDGETS))]
            grids.append({"step": step, "frontier": grid})
        emit("model", checks, {"parameters": [mode, p, cap, deadline, fee],
             "policies": [{"policy": pi, "risk": st[0], "value": st[1],
                           "leaves": st[2]} for pi, st in zip(ps, ss)],
             "frontier": entries, "grids": grids})
    return policy_count, leaf_count


def rejects(m):
    try:
        X.validate(m)
    except ValueError as error:
        return str(error)
    return None


def tiny(hinges, values, reverse=False):
    states = {"r": X.State(2, F(0), F(0)), "c": X.State(1, F(0), F(0))}
    actions = {"c": tuple(X.Action(str(i), (X.Edge(F(1), "end", str(i), F(0), F(0)),),
                       candidate_aggregate("mean")) for i in range(len(hinges)))}
    for i, (r, v) in enumerate(zip(hinges, values)):
        states[str(i)] = X.State(0, F(0), F(0), True, r, v)
    actions["r"] = (X.Action("reverse" if reverse else "continue",
        (X.Edge(F(1), "child", "c", F(0), F(0)),),
        (lambda p, v: -v[0]) if reverse else candidate_aggregate("mean")),)
    return X.Model(states, actions, F(0), F(0), F(20))


def counterexamples(emit):
    def put(name, checks, values):
        emit("counterexample", [(name + "_1", checks[0]), (name + "_2", checks[1])],
             {"name": name, "values": values})
    times = (F(1), F(3))
    mean_time = sum(times, F(0)) / 2 + 1
    put("mean_holding", (mean_time == 3, max(times) + 1 > 3),
        {"mean_plus_STOP": mean_time, "worst_plus_STOP": max(times) + 1})
    exact = (F(1, 2) * 0 + F(1, 4) * 8) / 2
    separated = (F(1, 2) + F(1, 4)) / 2 * F(8, 2)
    put("time_quality_dependence", (exact == 1, separated == F(3, 2) != exact),
        [exact, separated])
    m = tiny((F(0), F(1)), (F(1), F(0)))
    m.actions["r"] = (X.Action("hidden_split", tuple(
        X.Edge(F(1, 2), "same", str(i), F(0), F(0)) for i in range(2)),
        candidate_aggregate("mean")),)
    public_success = max(sum(F(int(guess == hidden), 2) for hidden in (0, 1))
                         for guess in (0, 1))
    put("hidden_information", (public_success == F(1, 2), rejects(m) is not None),
        {"public_success": public_success, "clairvoyant": F(1), "rejection": rejects(m)})
    agg = candidate_aggregate("hybrid")
    risky = agg((F(1, 2), F(1, 2)), (F(0), F(6)))
    put("nonlinear_not_mean", (risky == F(3, 2) < 2, F(3) > 2), [risky, F(3), F(2)])
    physical, tilted = F(1, 4) * 4, F(1, 2) * 4
    put("inherited_budget_increase", (physical == 1 and 4 > physical, tilted == 2),
        {"physical": physical, "child": F(4), "wrong_adjoint_risk": tilted})
    m = tiny((F(0), F(0)), (F(0), F(1)), True)
    pruned = X.frontier(m, "r")[0].value
    full = max(stats(m, "r", p, "mean")[1] for p in all_policies(m, "r"))
    put("nonmonotone_pruning", (full == 0, pruned == -1 < full), [full, pruned])
    shared = [F(theta + (1 - theta), 2) for theta in (0, 1)]
    put("shared_parameter_pasting", (max(shared) == F(1, 2), F(1) > max(shared)),
        {"shared": shared, "illicit_childwise": F(1)})
    child = (agg((F(1, 2),) * 2, (F(0), F(0))),
             agg((F(1, 2),) * 2, (F(0), F(8))))
    nested = agg((F(1, 2),) * 2, child)
    flat = agg((F(1, 4),) * 4, (F(0), F(0), F(0), F(8)))
    put("regrouping", (nested == F(1, 2), flat == 1 > nested), [nested, flat])
    charges = (F(1), F(1), F(1))
    put("paid_planning_STOP", (sum(charges, F(0)) == 3 > 2,
                             sum(charges[1:], F(0)) == 2), charges)
    dead = X.Model({"r": X.State(0, F(0), F(0))}, {}, F(0), F(0), F(1))
    loop = tiny((F(0),), (F(0),))
    loop.actions["r"] = (X.Action("loop", (X.Edge(F(1), "again", "r", F(0), F(0)),),
                                 candidate_aggregate("mean")),)
    put("completion_and_zeno", (X.frontier(dead, "r") == (), rejects(loop) is not None),
        {"dead_frontier": [], "cycle_rejection": rejects(loop)})
    m = tiny((F(0), F(1, 3)), (F(0), F(1)))
    grids = [X.frontier(m, "r", F(1, 2 ** n)) for n in (1, 2, 3)]
    put("zero_slack_grid", (X.select(X.frontier(m, "r"), F(1, 3)).value == 1,
        all(X.select(g, F(1, 3)).value == 0 for g in grids)), grids)
    m = tiny((F(0), F(1)), (F(0), F(10)))
    entries = X.frontier(m, "r")
    put("risk_value_splice", (X.select(entries, F(0)).value == 0,
                             (F(0), F(10)) not in {(e.risk, e.value) for e in entries}),
        entries)


def identity(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def encode(value):
    return str(value) if isinstance(value, F) else asdict(value)


def save(path, value):
    path.write_text(json.dumps(value, default=encode, ensure_ascii=False,
                               sort_keys=True, indent=2) + "\n", encoding="utf-8")


def main():
    global X
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--publication", required=True)
    args = parser.parse_args()
    base, out = Path(__file__).resolve().parent, Path(args.output).resolve()
    if out == base or base in out.parents:
        raise ValueError("output must be separate from the closed source directory")
    out.mkdir(parents=True, exist_ok=False)
    names = (*SOURCES, "SOURCE_FREEZE.json")
    counts = {"cases": 0, "named_checks": 0, "model_cases": 0, "counterexamples": 0}
    before = after = None
    passed, error = False, None
    try:
        if not sys.flags.isolated or not sys.flags.no_site or sys.flags.optimize:
            raise ValueError("requires -I -S -B and assertions enabled")
        if not sys.dont_write_bytecode:
            raise ValueError("requires -B")
        if len(args.publication) != 40 or any(c not in "0123456789abcdef" for c in args.publication):
            raise ValueError("publication must be a fixed commit identity")
        if {p.name for p in base.iterdir()} != set(names):
            raise ValueError("closed source inventory differs")
        if any((base / n).is_symlink() or not (base / n).is_file() for n in names):
            raise ValueError("sources must be ordinary files")
        before = {n: identity(base / n) for n in names}
        save(out / "IDENTITY_BEFORE.json", before)
        frozen = json.loads((base / "SOURCE_FREEZE.json").read_text())
        assert frozen["schema"] == "hepta.semi-markov-risk-frontier.freeze.v1"
        assert frozen["plan"] == PLAN and set(frozen["files"]) == set(SOURCES)
        assert all(before[n] == frozen["files"][n] for n in SOURCES)
        spec = importlib.util.spec_from_file_location("_fixed_frontier", base / "frontier.py")
        X = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = X
        spec.loader.exec_module(X)
        with (out / "cases.jsonl").open("x", encoding="utf-8") as stream:
            def emit(kind, checks, payload):
                counts["cases"] += 1
                counts["named_checks"] += len(checks)
                counts["model_cases" if kind == "model" else "counterexamples"] += 1
                row = {"id": counts["cases"], "kind": kind, "checks": checks, "data": payload}
                stream.write(json.dumps(row, default=encode, sort_keys=True) + "\n")
                stream.flush()
                assert all(ok for _, ok in checks), [name for name, ok in checks if not ok]
            counts["full_policies"], counts["physical_leaves"] = models(emit)
            counterexamples(emit)
        assert counts == PLAN
        after = {n: identity(base / n) for n in names}
        assert before == after
        passed = True
    except BaseException:
        error = traceback.format_exc()
        traceback.print_exc()
        save(out / "FAILED.json", {"error": error, "partial_counts": counts})
    save(out / "IDENTITY_AFTER.json", after)
    result = {"passed": passed, "publication": args.publication, "plan": PLAN,
              "actual": counts, "identity_before": before, "identity_after": after, "error": error}
    save(out / "RESULT.json", result)
    save(out / "MANIFEST.json", {p.name: identity(p) for p in sorted(out.iterdir()) if p.is_file()})
    print(json.dumps({"passed": passed, "cases": counts["cases"], "checks": counts["named_checks"]}))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())




