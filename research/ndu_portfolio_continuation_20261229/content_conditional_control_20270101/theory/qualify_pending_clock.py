"""Finite Decimal diagnostic: complete observer tree versus pending elimination.

No model, native solver, owner, data bank, network, or asynchronous execution.
Shared scalar arithmetic is high-precision numerical reference, not intervals.
"""
import argparse
from collections import defaultdict
from decimal import Decimal, localcontext
import hashlib
import json
from pathlib import Path
import platform
import time

D = Decimal
TOLERANCE = D("1e-55")
ROOT_STEPS = 256


def atom(count, duration, receipt, fee, terminal):
    return dict(count=count, duration=duration, receipt=receipt,
                fee=fee, terminal=terminal)


def case(name, deltas, rho, lam, beta, setup, waiting, tail, atoms):
    return dict(name=name, deltas=deltas, rho=rho, lam=lam, beta=beta,
                setup=setup, waiting=waiting, tail=tail, atoms=atoms)


CASES = [
    case("radical_anchor", ["1", "1"], "1", "0", ".25", "0",
         ["0", "0"], ["0", "0"],
         [atom(1, 1, "short", "0", "0"), atom(1, 2, "long", "0", "-1")]),
    case("three_times_joint_fees", [".25", ".75", "1.5"], ".2", ".05", ".1", ".01",
         [".02", ".03", ".04"], [".005"] * 3,
         [atom(2, 1, "short", ".03", "-.2"), atom(3, 2, "slow", ".08", "-.5"),
          atom(3, 3, "charged_failure", ".15", "-1.2")]),
    case("hidden_future_shared_receipt", ["1", ".5", ".25"], ".02", ".005", ".1", ".03",
         [".01", ".02", ".03"], [".004"] * 3,
         [atom(3, 1, "A", ".02", "-.2"), atom(1, 1, "A", ".02", "-.8"),
          atom(2, 2, "B", ".04", "-.4"), atom(2, 2, "B", ".04", "-.9"),
          atom(3, 3, "C", ".06", "-.1"), atom(5, 3, "C", ".06", "-1.1")]),
    case("zero_middle_completion_mass", [".25"] * 4, ".3", ".1", ".25", ".01",
         [".01", ".02", ".01", ".02"], [".002"] * 4,
         [atom(1, 1, "early", ".01", "-.4"), atom(3, 4, "late", ".05", "-.9")]),
    case("same_time_content_receipt", [".5", "1", ".25", ".75"], ".15", ".03", ".2", ".02",
         [".01"] * 4, [".003"] * 4,
         [atom(1, 2, "A", "0", "-.1"), atom(1, 2, "A", "0", "-.8"),
          atom(1, 2, "B", ".05", "-.2"), atom(1, 2, "B", ".05", "-.4")]),
    case("all_return_early_hidden_future", ["1"] * 3, ".2", ".04", ".1", ".01",
         [".01"] * 3, [".005"] * 3,
         [atom(1, 1, "same", ".02", "-1"), atom(3, 1, "same", ".02", "-.1")]),
    case("risk_neutral_fee_anchor", [".25", ".75", "1.5"], ".2", "0", "0", ".01",
         [".02", ".03", ".04"], [".005"] * 3,
         [atom(2, 1, "short", ".03", "-.2"), atom(3, 2, "slow", ".08", "-.5"),
          atom(3, 3, "charged_failure", ".15", "-1.2")]),
    case("deterministic_last_receipt", [".25", ".5", ".75", "1"], ".2", ".05", ".4", ".01",
         [".01"] * 4, [".002"] * 4, [atom(1, 4, "one", ".05", "-1")]),
]


class Arithmetic:
    def __init__(self, spec, started):
        self.spec, self.started = spec, started
        self.rho, self.lam, self.beta = (D(spec[k]) for k in ("rho", "lam", "beta"))
        self.bound = (-min(D(a["terminal"]) for a in spec["atoms"]) + D(spec["setup"])
                      + sum(map(D, spec["waiting"] + spec["tail"]), D(0))
                      + max(D(a["fee"]) for a in spec["atoms"]))
        if not self.rho > self.lam >= 0 or not 0 <= self.beta * self.bound <= 1:
            raise ValueError("declared monotone finite-fee domain")
        self.calls = dict(phi=0, inverse=0, h=0, terms=0)
        self.max_residual = D(0)

    def guard(self):
        if time.monotonic() - self.started > 30 or self.calls["inverse"] > 512:
            raise RuntimeError("30-second / 512-inverse diagnostic cap")

    def phi(self, weighted):
        self.calls["phi"] += 1
        self.calls["terms"] += len(weighted)
        if not weighted or any(type(n) is not int or n <= 0 for n, _ in weighted):
            raise ValueError("positive integer conditional masses")
        if any(not -self.bound <= value <= 0 for _, value in weighted):
            raise ValueError("net child value outside declared fee domain")
        total = sum(n for n, _ in weighted)
        mean = sum((n * value for n, value in weighted), D(0)) / total
        variance = sum((n * (value - mean) ** 2 for n, value in weighted), D(0)) / total
        return mean - self.beta * ((1 + variance).sqrt() - 1)

    def h(self, value, delta):
        self.calls["h"] += 1
        logcosh = ((value.exp() + (-value).exp()) / 2).ln() if self.lam else D(0)
        return (1 + self.rho * delta) * value + self.lam * delta * logcosh

    def inverse(self, rhs, delta):
        self.calls["inverse"] += 1
        self.guard()
        if not self.h(-self.bound, delta) <= rhs <= 0:
            raise ValueError("inverse RHS outside declared domain")
        if not self.lam:
            result = rhs / (1 + self.rho * delta)
        else:
            lo, hi = -self.bound, D(0)
            for _ in range(ROOT_STEPS):
                mid = (lo + hi) / 2
                if self.h(mid, delta) < rhs:
                    lo = mid
                else:
                    hi = mid
            result = (lo + hi) / 2
        self.max_residual = max(self.max_residual, abs(self.h(result, delta) - rhs))
        return result

    def backup(self, slot, weighted, parent_fee):
        return self.inverse(self.phi(weighted) - parent_fee, D(self.spec["deltas"][slot]))


def observation(row, clock, horizon):
    if clock < row["duration"]:
        label = ("no_receipt",)
    elif clock == row["duration"]:
        label = ("receipt", row["receipt"], row["fee"])
    else:
        label = ("already_committed", row["receipt"], row["fee"])
    # Future quality is unavailable at early receipts, even to this reference policy.
    return label + (("terminal_score", row["terminal"]),) if clock == horizon else label


def full_observer_tree(spec, arithmetic):
    horizon = len(spec["deltas"])
    hidden_receipt_nodes = 0

    def visit(slot, rows):
        nonlocal hidden_receipt_nodes
        if slot == horizon:
            values = {r["terminal"] for r in rows}
            if len(values) != 1:
                raise ValueError("terminal observation did not identify score")
            return D(next(iter(values)))
        pending = {r["duration"] > slot for r in rows}
        if len(pending) != 1:
            raise ValueError("full observer history was improperly merged")
        fee = D(spec["waiting" if next(iter(pending)) else "tail"][slot])
        fee += D(spec["setup"]) if slot == 0 else D(0)
        groups = defaultdict(list)
        for row in rows:
            groups[observation(row, slot + 1, horizon)].append(row)
        weighted = []
        for group in groups.values():
            charges = {D(r["fee"]) if r["duration"] == slot + 1 else D(0) for r in group}
            if len(charges) != 1:
                raise ValueError("unobserved fee collapsed into a receipt")
            if slot + 1 < horizon and all(r["duration"] == slot + 1 for r in group):
                hidden_receipt_nodes += len({r["terminal"] for r in group}) > 1
            weighted.append((sum(r["count"] for r in group), visit(slot + 1, group) - charges.pop()))
        return arithmetic.backup(slot, weighted, fee)

    return visit(0, spec["atoms"]), hidden_receipt_nodes


def eliminate_pending(spec, arithmetic):
    horizon = len(spec["deltas"])
    groups = defaultdict(list)
    for row in spec["atoms"]:
        key = (row["duration"], row["receipt"], row["fee"])
        if row["duration"] == horizon:
            key += (row["terminal"],)
        groups[key].append(row)
    ready = {}
    for key, rows in groups.items():
        arrival = key[0]
        if arrival == horizon:
            value = D(rows[0]["terminal"])
        else:
            value = arithmetic.backup(horizon - 1,
                [(r["count"], D(r["terminal"])) for r in rows], D(spec["tail"][-1]))
            for slot in range(horizon - 2, arrival - 1, -1):
                value = arithmetic.backup(slot, [(1, value)], D(spec["tail"][slot]))
        ready[key] = (sum(r["count"] for r in rows), value - D(key[2]))
    pending = None
    for age in range(horizon, 0, -1):
        at_age = [value for key, value in ready.items() if key[0] == age]
        surviving_mass = sum(r["count"] for r in spec["atoms"] if r["duration"] > age)
        if surviving_mass:
            if pending is None:
                raise ValueError("missing reachable survival child")
            at_age.append((surviving_mass, pending))
        if not at_age:
            continue  # Unreachable survival event, never a 0/0 posterior or fake zero child.
        fee = D(spec["waiting"][age - 1]) + (D(spec["setup"]) if age == 1 else D(0))
        pending = arithmetic.backup(age - 1, at_age, fee)
    return pending


def risk_neutral_path_sum(spec):
    total, weighted = sum(a["count"] for a in spec["atoms"]), D(0)
    for row in spec["atoms"]:
        discount, cost = D(1), D(0)
        for slot, delta in enumerate(spec["deltas"]):
            discount /= 1 + D(spec["rho"]) * D(delta)
            fee = D(spec["waiting" if row["duration"] > slot else "tail"][slot])
            fee += D(spec["setup"]) if slot == 0 else D(0)
            fee += D(row["fee"]) if row["duration"] == slot + 1 else D(0)
            cost += discount * fee
        weighted += row["count"] * (discount * D(row["terminal"]) - cost)
    return weighted / total


def run():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    started, results = time.monotonic(), []
    with localcontext() as context:
        context.prec = 80
        for spec in CASES:
            tree_math, compressed_math = Arithmetic(spec, started), Arithmetic(spec, started)
            tree, hidden = full_observer_tree(spec, tree_math)
            compressed = eliminate_pending(spec, compressed_math)
            difference = abs(tree - compressed)
            extra = {}
            if spec["name"] == "radical_anchor":
                exact = -D(17).sqrt() / 32
                flat, delayed = (4 - D(65).sqrt()) / 32, -(2 + D(5).sqrt()) / 32
                extra = dict(radical=str(exact), radical_difference=str(abs(tree - exact)),
                             different_objective_flat=str(flat), delayed_information=str(delayed))
                if abs(tree - exact) > TOLERANCE or not delayed < tree < flat:
                    raise ArithmeticError("independent radical anchor or strict ordering")
            if spec["name"] == "risk_neutral_fee_anchor":
                anchor = risk_neutral_path_sum(spec)
                extra = dict(direct_path_sum=str(anchor), direct_difference=str(abs(tree - anchor)))
                if abs(tree - anchor) > TOLERANCE:
                    raise ArithmeticError("independent risk-neutral fee/time path sum")
            residual = max(tree_math.max_residual, compressed_math.max_residual)
            if difference > TOLERANCE or residual > TOLERANCE:
                raise ArithmeticError("fixed numerical equality/residual threshold")
            results.append(dict(name=spec["name"], complete_tree=str(tree), elimination=str(compressed),
                absolute_difference=str(difference), maximum_scalar_residual=str(residual),
                hidden_future_receipt_groups=hidden, tree_work=tree_math.calls,
                elimination_work=compressed_math.calls, anchors=extra, passed=True))
    source = Path(__file__).read_bytes()
    report = dict(schema="hepta.pending-observer-tree-decimal-diagnostic.v1", status="PASSED",
        source_sha256=hashlib.sha256(source).hexdigest(), python=platform.python_version(),
        precision_decimal_digits=80, tolerance=str(TOLERANCE), fixed_cases=CASES, results=results,
        case_count=len(results), elapsed_seconds=time.monotonic() - started,
        neural_calls=0, native_calls=0, owner_operations=0, asynchronous_production_execution=False,
        shared_scalar_arithmetic=True, certified_outward_interval=False,
        scope="Finite observer-tree construction versus exact pending reduction; not a natural conditional-law or asynchronous owner qualification.")
    with Path(args.output).open("x", encoding="utf-8") as stream:
        json.dump(report, stream, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps(dict(status="PASSED", cases=len(results), elapsed_seconds=report["elapsed_seconds"])))


if __name__ == "__main__":
    run()
