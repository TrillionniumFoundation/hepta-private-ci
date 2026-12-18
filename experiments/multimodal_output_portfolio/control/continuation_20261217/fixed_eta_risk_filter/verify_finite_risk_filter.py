#!/usr/bin/env python3
"""Unexecuted fixed plan: exact filter against complete original-path sums."""
import argparse
import hashlib
import json
import sys
import types
from dataclasses import FrozenInstanceError
from fractions import Fraction as F
from pathlib import Path

WORK_LIMIT = 250000
PATH_CAP = 1792 * 1024
REPORT_CAP = 262144


def need(ok, reason):
    if not ok:
        raise AssertionError(reason)


def encode(x):
    if type(x) is F:
        return [str(x.numerator), str(x.denominator)]
    if type(x) is dict:
        return {k: encode(v) for k, v in x.items()}
    if type(x) in (tuple, list):
        return [encode(v) for v in x]
    return x


class Paths:
    def __init__(self, path):
        self.file = path.open("xb")
        self.bytes = self.lines = 0
        self.sha = hashlib.sha256()

    def add(self, row):
        raw = (json.dumps(encode(row), separators=(",", ":"), allow_nan=False) + "\n").encode()
        need(len(raw) <= 256 and self.bytes + len(raw) <= PATH_CAP, "path bytes cap")
        need(self.file.write(raw) == len(raw), "path complete write")
        self.sha.update(raw)
        self.bytes += len(raw)
        self.lines += 1

    def flush(self):
        self.file.flush()


def primary(f):
    rows = []
    for k in range(3):
        for s in range(2):
            for a in range(2):
                row = []
                for sp in range(2):
                    for obs in range(2):
                        gross = (2 if sp == 0 else 0) if a == 0 else (4 if sp == 1 else 0)
                        count = (3 if sp == s else 1) * (3 if obs == sp else 1)
                        row.append((sp, gross - (a + 1), obs, count))
                rows.append(tuple(row))
    return f.Kernel(2, 2, 2, 3, (1, 2), (3, 3, 3), (0, 1), tuple(rows))


def regime(f):
    rows = []
    for k in range(2):
        for s in range(2):
            for a in range(2):
                rows.append(tuple((s, int(s != obs), obs, 1) for obs in range(2))
                            if k == 0 else ((s, int(a == s), 0, 1),))
    return f.Kernel(2, 2, 2, 2, (0, 0), (1, 3), (0, 0), tuple(rows))


def oracle(model, prior, policy, budget, log, label, code, work):
    """Direct joint-path enumeration; never calls filter/tilt/DPP helpers."""
    need(len(policy) == sum(model.observations ** k for k in range(model.horizon)),
         "oracle policy shape")
    need(all(type(a) is int and 0 <= a < model.actions for a in policy), "oracle action domain")
    need(sum(prior, F(0)) == 1, "oracle prior")
    value, mass, leaves = F(0), F(0), 0

    def visit(k, s, history, probability, remaining, states, rewards, actions, budgets):
        nonlocal value, mass, leaves
        if k == model.horizon:
            total = sum(rewards) + model.terminal[s]
            factor = F(1, 2 ** total) if total >= 0 else F(2 ** (-total))
            value += probability * factor
            mass += probability
            leaves += 1
            log.add((label, code, states, rewards, history, actions, budgets,
                     probability, model.terminal[s], total))
            return
        # Only observed o-history selects action; hidden s/r never enter this lookup.
        offset = sum(model.observations ** j for j in range(k))
        word = sum(o * model.observations ** (k - 1 - j) for j, o in enumerate(history))
        a = policy[offset + word]
        need(model.masks[k] & (1 << a), "oracle time menu")
        need(remaining >= model.costs[a], "oracle physical budget")
        row = model.rows[k * model.states * model.actions + s * model.actions + a]
        denominator = sum(atom[3] for atom in row)
        for sp, reward, obs, count in row:
            work.tick()
            visit(k + 1, sp, history + (obs,), probability * F(count, denominator),
                  remaining - model.costs[a], states + (sp,), rewards + (reward,),
                  actions + (a,), budgets + (remaining - model.costs[a],))

    for s, p in enumerate(prior):
        if p:
            visit(0, s, (), p, budget, (s,), (), (), (budget,))
    need(mass == 1, "oracle complete physical mass")
    log.flush()
    return value, leaves


def slot(history, observations):
    offset = (observations ** len(history) - 1) // (observations - 1) if observations > 1 else len(history)
    word = 0
    for o in history:
        word = word * observations + o
    return offset + word


def filtered(f, model, prior, policy, budget, q, work):
    prefixes, zeros = 0, 0

    def walk(k, b, nu, rho, likelihood, remaining, history, reference_mass):
        nonlocal prefixes, zeros
        if k == model.horizon:
            expected_budget = budget - sum(model.costs[policy[slot(history[:j], model.observations)]]
                                           for j in range(model.horizon))
            need(remaining == expected_budget and remaining >= 0, "terminal observable budget")
            return reference_mass * f.terminal_value(model, rho, work)
        a = policy[slot(history, model.observations)]
        total = F(0)
        for o in range(model.observations):
            ref = f.reference_update(model, k, b, rho, a, o, remaining, q, work)
            if not ref.physical_probability:
                need(ref.risk == (F(0),) * model.states and ref.b is None, "reference zero branch")
                zeros += 1
                continue
            phy = f.physical_update(model, k, b, nu, a, o, remaining, work)
            new_likelihood = likelihood * phy.physical_probability / q[o]
            need(phy.b == ref.b and phy.budget == ref.budget, "physical/reference state")
            need(ref.risk == tuple(new_likelihood * x for x in phy.risk), "rho=L nu")
            need(phy.beta == ref.beta and phy.mass > 0 and ref.mass > 0, "risk normalization")
            need(sum(phy.b, F(0)) == 1 and sum(phy.beta, F(0)) == 1, "normalized beliefs")
            prefixes += 1
            total += walk(k + 1, phy.b, phy.risk, ref.risk, new_likelihood, phy.budget,
                          history + (o,), reference_mass * q[o])
        return total

    value = walk(0, prior, prior, prior, F(1), budget, (), F(1))
    return value, prefixes, zeros


def tree_policy(tree, observations, horizon):
    policy = [None] * sum(observations ** k for k in range(horizon))

    def walk(k, history, node):
        if k == horizon:
            need(node is None, "terminal tree")
            return
        need(type(node) is tuple and len(node) == 2, "positive-history tree")
        a, children = node
        policy[slot(history, observations)] = a
        need(len(children) == observations, "tree children")
        for o, child in enumerate(children):
            walk(k + 1, history + (o,), child)
    walk(0, (), tree)
    return tuple(policy)


def rejected(thunk, reason, cls=ValueError):
    try:
        thunk()
    except cls as exc:
        need(reason in str(exc), "specific rejection reason")
        return {"type": type(exc).__name__, "reason": reason}
    raise AssertionError("expected rejection: " + reason)


def describe(model):
    return {"identity": model.identity, "canonical_fields":
            (model.states, model.observations, model.actions, model.horizon,
             model.costs, model.masks, model.terminal, model.rows)}


def run_groups(f, log, report):
    work = f.Work(WORK_LIMIT)
    report["_work"] = work
    report["work_limit"] = work.limit
    report["completed_groups"] = []
    report["policies"] = []
    b = (F(1, 2), F(1, 2))
    qs = ((F(1, 2), F(1, 2)), (F(1, 3), F(2, 3)))
    model = primary(f)
    report["primary_kernel"] = model.identity
    report["kernels"] = [describe(model)]
    report["pending_policy"] = None
    for code in range(128):
        policy = tuple((code >> i) & 1 for i in range(7))
        pending = {"case": "main", "code": code, "policy": policy, "reference_results": []}
        report["pending_policy"] = pending
        exact, leaves = oracle(model, b, policy, 6, log, "main", code, work)
        pending.update(oracle=exact, paths=leaves)
        vals = pending["reference_results"]
        for q in qs:
            vals.append(filtered(f, model, b, policy, 6, q, work))
        need(leaves == 128 and all(v[0] == exact and v[1:] == (14, 0) for v in vals),
             "all original paths vs both reference filters")
        report["policies"].append(pending)
        report["pending_policy"] = None
    minimum = min(row["oracle"] for row in report["policies"])
    solutions = [f.dpp(model, 0, b, b, 6, q, work) for q in qs]
    for value, tree in solutions:
        policy = tree_policy(tree, 2, 3)
        code = sum(a * (1 << i) for i, a in enumerate(policy))
        need(value == minimum == report["policies"][code]["oracle"], "DPP complete policy minimum")
    report["primary_dpp"] = solutions
    report["completed_groups"].append("128_policies_full_paths_and_two_q_DPP")
    rm = regime(f)
    report["kernels"].append(describe(rm))
    report["regime_policies"] = []
    rv = []
    for left in range(2):
        for right in range(2):
            policy = (0, left, right)
            pending = {"case": "regime", "code": 2 * left + right, "policy": policy,
                       "reference_results": []}
            report["pending_policy"] = pending
            exact, leaves = oracle(rm, b, policy, 0, log, "regime", 2 * left + right, work)
            pending.update(oracle=exact, paths=leaves)
            vals = pending["reference_results"]
            for q in qs:
                vals.append(filtered(f, rm, b, policy, 0, q, work))
            need(leaves == 4 and all(v == (exact, 4, 2) for v in vals), "regime path/filter")
            rv.append(exact)
            report["regime_policies"].append(pending)
            report["pending_policy"] = None
    need(rv == [F(9, 16), F(1, 2), F(5, 8), F(9, 16)], "information-loss original paths")
    regimes = [f.physical_update(rm, 0, b, b, 0, o, 0, work) for o in range(2)]
    need(all(u.b == b for u in regimes), "same ordinary posterior")
    need([u.risk for u in regimes] == [(F(1, 2), F(1, 4)), (F(1, 4), F(1, 2))],
         "different hidden-past correlations")
    rsolutions = [f.dpp(rm, 0, b, b, 0, q, work) for q in qs]
    need(all(v == F(1, 2) and t[0] == 0 and t[1][0][0] == 0 and t[1][1][0] == 1
             for v, t in rsolutions), "regime DPP and adaptive actions")
    report["regime"] = {"kernel": rm.identity, "policy_values": rv, "dpp": rsolutions,
                        "b": [u.b for u in regimes], "nu": [u.risk for u in regimes],
                        "beta": [u.beta for u in regimes],
                        "collapsed_mixture_one_third": rv[0] / 3 + 2 * rv[3] / 3}
    report["completed_groups"].append("hidden_past_regime_information_loss")
    bv, bt = f.dpp(model, 0, b, b, 3, qs[0], work)
    need(tree_policy(bt, 2, 3) == (0,) * 7, "budget forces low-cost actions")
    need(bv == report["policies"][0]["oracle"], "same-law all-zero policy budget")
    need(filtered(f, model, b, (0,) * 7, 3, qs[0], work) == (bv, 14, 0), "budget propagation")
    budget_rejects = [
        rejected(lambda: f.physical_update(model, 0, b, b, 1, 0, 3, work), "infeasible action"),
        rejected(lambda: f.dpp(model, 0, b, b, 2, qs[0], work), "no feasible continuation")]
    report["budget"] = {"initial": 3, "spent": 3, "value": bv, "rejections": budget_rejects}
    report["completed_groups"].append("observable_budget_viability")
    mm = f.Kernel(1, 1, 2, 1, (0, 0), (3,), (0,), (((0, 0, 0, 1),), ((0, 1, 0, 1),)))
    report["kernels"].append(describe(mm))
    mb, mq = (F(1),), (F(1),)
    mv = [oracle(mm, mb, (a,), 0, log, "mass", a, work)[0] for a in range(2)]
    mu = [f.physical_update(mm, 0, mb, mb, a, 0, 0, work) for a in range(2)]
    md, mt = f.dpp(mm, 0, mb, mb, 0, mq, work)
    need(mv == [F(1), F(1, 2)] and [u.mass for u in mu] == mv, "mass keeps action reward")
    need(all(u.beta == mb for u in mu) and md == mv[1] and mt[0] == 1, "same beta different value")
    report["action_mass"] = {"kernel": mm.identity, "values": mv, "betas": [u.beta for u in mu],
                             "dpp": md, "tree": mt}
    report["completed_groups"].append("risk_mass_cannot_be_dropped")
    z = f.reference_update(rm, 1, b, regimes[0].risk, 0, 1, 0, qs[0], work)
    need(z.mass == 0 and z.beta is None and z.b is None, "zero reference observation")
    zr = rejected(lambda: f.physical_update(rm, 1, b, regimes[0].risk, 0, 1, 0, work),
                  "zero physical observation")
    hv, _ = f.dpp(model, 0, b, tuple(2 * x for x in b), 6, qs[1], work)
    zv, zt = f.dpp(model, 0, b, (F(0), F(0)), 6, qs[0], work)
    need(hv == 2 * minimum and zv == 0 and zt is None, "homogeneity and zero risk branch")
    report["support"] = {"zero_reference_mass": z.mass, "physical_rejection": zr,
                          "double_mass_value": hv, "zero_value": zv}
    report["completed_groups"].append("zero_support_and_homogeneity")
    def changed(**changes):
        fields = {k: getattr(model, k) for k in
                  ("states", "observations", "actions", "horizon", "costs", "masks", "terminal", "rows")}
        fields.update(changes)
        return f.Kernel(**fields)
    first = model.rows[0][0]
    bad_count_rows = ((first[:3] + (0,),) + model.rows[0][1:],) + model.rows[1:]
    bad_reward_rows = (((first[0], F(1, 2), first[2], first[3]),) + model.rows[0][1:],) + model.rows[1:]
    duplicate_rows = ((first, first),) + model.rows[1:]
    tests = [
        (lambda: changed(states=3), "dimension"),
        (lambda: changed(horizon=4), "horizon"),
        (lambda: changed(costs=[1, 2]), "immutable tuple"),
        (lambda: changed(masks=(0, 3, 3)), "mask domain"),
        (lambda: changed(terminal=(0, 0.5)), "terminal domain"),
        (lambda: changed(rows=bad_count_rows), "positive atom count"),
        (lambda: changed(rows=bad_reward_rows), "net reward"),
        (lambda: changed(rows=duplicate_rows), "duplicate joint atom"),
        (lambda: f.physical_update(model, 0, (F(-1), F(2)), b, 0, 0, 6, work), "nonnegative belief"),
        (lambda: f.physical_update(model, 0, (F(1, 4), F(1, 4)), b, 0, 0, 6, work),
         "physical belief normalization"),
        (lambda: f.reference_update(model, 0, (F(1), F(0)), (F(0), F(1)), 0, 0, 6, qs[0], work),
         "compatible support"),
        (lambda: f.reference_update(model, 0, b, b, 0, 0, 6, (F(0), F(1)), work),
         "positive reference probability"),
        (lambda: f.reference_update(model, 0, b, b, 0, 0, 6, (F(1), F(1)), work),
         "reference normalization"),
        (lambda: f.physical_update(model, 0, b, b, 0, 0, -1, work), "observable budget"),
        (lambda: f.physical_update(model, 0, b, b, True, 0, 6, work), "action"),
        (lambda: f.Work(0), "work limit domain"),
        (lambda: f.dpp(model, 0, b, b, 6, qs[0], f.Work(1)), "work limit exhausted"),
        (lambda: f.physical_update(model, 0, b, (F(0), F(0)), 0, 0, 6, work),
         "positive physical risk mass"),
        (lambda: f.physical_update(model, 0, (0.5, 0.5), b, 0, 0, 6, work),
         "bounded exact fraction")]
    report["input_rejections"] = [rejected(fn, reason) for fn, reason in tests]
    report["input_rejections"].append(
        rejected(lambda: setattr(model, "horizon", 1), "cannot assign", FrozenInstanceError))
    need(len(report["input_rejections"]) == 20, "input rejection count")
    need(log.lines == 16402 and len(report["policies"]) == 128, "complete finite oracle path set")
    report["completed_groups"].append("20_domain_rejections_and_frozen_kernel")
    report["work_used"] = work.used


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--core", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--expected-core-sha256", required=True)
    parser.add_argument("--expected-source-sha256", required=True)
    args = parser.parse_args()
    expected = (args.expected_core_sha256, args.expected_source_sha256)
    need(all(len(s) == 64 and all(c in "0123456789abcdef" for c in s) for s in expected),
         "canonical source pins")
    core_path, source_path = Path(args.core).resolve(), Path(__file__).resolve()
    core_raw, source_raw = core_path.read_bytes(), source_path.read_bytes()
    before = (hashlib.sha256(core_raw).hexdigest(), hashlib.sha256(source_raw).hexdigest())
    need(before == expected, "source identities before")
    out = Path(args.out)
    out.mkdir(parents=False, exist_ok=False)
    report = {"schema": "finite-risk-filter-exact.v1", "passed": False,
              "eta": "ln(2)", "source_before": before, "candidate_accepted": False,
              "production_authority": False, "numerical_approximation_used": False,
              "new_physical_samples": 0, "training_updates": 0,
              "policy_tree_guarantee": "nonzero_equal_support_and_viable_budget_only",
              "zero_or_subset_cone": "value_only_not_deployable; zero is algebraic convention"}
    log = Paths(out / "original_paths.jsonl")
    status = 1
    try:
        f = types.ModuleType("finite_risk_filter_reference")
        f.__file__ = str(core_path)
        sys.modules[f.__name__] = f
        exec(compile(core_raw, str(core_path), "exec"), f.__dict__)
        run_groups(f, log, report)
        need(len(report["completed_groups"]) == 6, "six complete groups")
        after = (hashlib.sha256(core_path.read_bytes()).hexdigest(),
                 hashlib.sha256(source_path.read_bytes()).hexdigest())
        report["source_after"] = after
        need(after == before, "source identities after")
        report["passed"], status = True, 0
    except Exception as exc:
        report["failure"] = {"type": type(exc).__name__, "message": str(exc)[:2048]}
    finally:
        live_work = report.pop("_work", None)
        if live_work is not None:
            report["work_used"] = live_work.used
        log.flush()
        log.file.close()
        report["path_log"] = {"lines": log.lines, "bytes": log.bytes, "sha256": log.sha.hexdigest()}
    raw = (json.dumps(encode(report), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    need(len(raw) <= REPORT_CAP, "report bytes cap")
    with (out / "verification.json").open("xb") as handle:
        need(handle.write(raw) == len(raw), "report complete write")
    print(json.dumps({"passed": report["passed"], "completed_groups": len(report.get("completed_groups", [])),
                      "completed_primary_policies": len(report.get("policies", [])),
                      "path_lines": log.lines, "work_used": report.get("work_used"),
                      "report_bytes": len(raw)}, sort_keys=True))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
