"""SOURCE ONLY candidate: exact saved-case qualification, never a model solver."""
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import time
import traceback
from fractions import Fraction as F

FILES = ("THEORY_ZH.md", "PROTOCOL.md", "finite_model.py", "check_budget.py")
PLAN = {
    "cases": 91, "checks": 485,
    "groups": {
        "cvar": [24, 72], "replanning": [3, 27], "allocation": [9, 54],
        "lp": [42, 294], "law_mixture": [3, 9], "nonlinear": [3, 9],
        "nonmonotone": [1, 2], "hidden_loss": [3, 9], "planning_fee": [3, 9],
    },
}
COSTS = (F(0), F(1, 8), F(1, 2))


def identity(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def encode(value):
    if isinstance(value, F):
        return f"{value.numerator}/{value.denominator}"
    if isinstance(value, dict):
        return {str(key): encode(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [encode(item) for item in value]
    return value


def write_json(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(encode(value), ensure_ascii=False, sort_keys=True, indent=2) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def verify_sources(root):
    assert sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode
    assert not ({"sitecustomize", "usercustomize"} & set(sys.modules))
    expected_names = set(FILES) | {"SOURCE_FREEZE.json"}
    assert {path.name for path in root.iterdir()} == expected_names, "source closure"
    for name in expected_names:
        path = root / name
        assert not path.is_symlink() and stat.S_ISREG(path.lstat().st_mode), name
    freeze = json.loads((root / "SOURCE_FREEZE.json").read_text())
    assert set(freeze) == {"schema", "files", "plan", "python"}
    assert freeze["schema"] == "hepta.global-cvar-budget.freeze.v1"
    assert set(freeze["files"]) == set(FILES) and freeze["plan"] == PLAN
    files = {name: identity(root / name) for name in FILES}
    assert files == freeze["files"], "source identities"
    python = {"implementation": sys.implementation.name, "version": sys.version,
              "executable": identity(Path(sys.executable).resolve())}
    assert python == freeze["python"], "runtime identity"
    return {"files": files, "freeze": identity(root / "SOURCE_FREEZE.json"), "python": python}


class Records:
    def __init__(self, output):
        self.records = (output / "records.jsonl").open("x", encoding="utf-8")
        self.checks = (output / "checks.jsonl").open("x", encoding="utf-8")
        self.case_count = 0
        self.check_count = 0
        self.groups = {}

    def case(self, group, label, tests, facts):
        self.case_count += 1
        counts = self.groups.setdefault(group, [0, 0])
        counts[0] += 1
        self.records.write(json.dumps(encode({"case": self.case_count, "group": group,
                                             "label": label, "facts": facts}),
                                      sort_keys=True) + "\n")
        self.records.flush()
        for name, passed in tests.items():
            assert type(passed) is bool
            self.check_count += 1
            counts[1] += 1
            self.checks.write(json.dumps({"check": self.check_count, "case": self.case_count,
                                          "name": name, "passed": passed}, sort_keys=True) + "\n")
            self.checks.flush()
            if not passed:
                os.fsync(self.records.fileno())
                os.fsync(self.checks.fileno())
                raise AssertionError(f"{group}/{label}/{name}")
        os.fsync(self.records.fileno())
        os.fsync(self.checks.fileno())

    def close(self):
        for stream in (self.records, self.checks):
            if not stream.closed:
                stream.flush()
                os.fsync(stream.fileno())
                stream.close()


def run(records, m):
    base_laws = [
        [(1, 0)], [(1, 1)], [(F(1, 2), -1), (F(1, 2), 1)],
        [(F(3, 4), 0), (F(1, 4), 2)],
        [(F(3, 8), 0), (F(1, 2), 1), (F(1, 8), 2)],
        [(F(1, 3), 0), (F(1, 3), 1), (F(1, 3), 2)],
        [(F(1, 4), -2), (F(1, 2), 0), (F(1, 4), 3)],
        [(F(1, 4), 1), (F(1, 4), 1), (F(1, 2), 2)],
    ]
    for index, original in enumerate(base_laws):
        rows = m.law(original)
        for alpha in (F(1, 4), F(1, 2), F(3, 4)):
            threshold, eta = m.threshold_cvar(rows, alpha)
            tail = m.upper_tail_cvar(rows, alpha)
            records.case("cvar", f"{index}/{alpha}", {
                "threshold_tail_equal": threshold == tail,
                "quantile_witness": m.witness_quantile(rows, alpha, eta),
                "tail_not_below_mean": tail >= m.mean(rows),
            }, {"law": rows, "alpha": alpha, "eta": eta, "threshold": threshold, "tail": tail})

    for cost in COSTS:
        e = m.replanning_example(cost)
        cap, eta, root_budget = cost + 1, cost + 1, F(0)
        old = m.upper_tail_cvar(e["committed"], F(1, 2))
        new = m.upper_tail_cvar(e["replanned"], F(1, 2))
        safe = m.upper_tail_cvar(e["safe"], F(1, 2))
        risky = m.upper_tail_cvar(e["risky"], F(1, 2))
        old_risk, new_risk = m.hinge(e["committed"], eta), m.hinge(e["replanned"], eta)
        child_risk = m.hinge(e["risky"], eta)
        records.case("replanning", str(cost), {
            "committed_global": old == cap,
            "conditional_values": (safe, risky) == (cost + F(3, 4), cap),
            "naive_local_admission": safe <= cap and risky <= cap,
            "mean_improves": m.mean(e["committed"]) - m.mean(e["replanned"]) == F(1, 8),
            "global_violation": new == cost + F(5, 4) and new > cap,
            "committed_hinge": old_risk == root_budget,
            "deviating_hinge": new_risk == F(1, 8) and new_risk > root_budget,
            "inherited_budget_rejects": child_risk == F(1, 4) and child_risk > 0,
            "full_planning_and_stop_fees": sum(e["fees"].values(), F(0)) == cost,
        }, {"cost": cost, "cap": cap, "eta": eta, "root_budget": root_budget,
            "child_budgets": [F(0), F(0)], "model": e, "old_cvar": old, "new_cvar": new,
            "old_hinge": old_risk, "new_hinge": new_risk, "risky_child_hinge": child_risk})

    for cost in COSTS:
        for probability in (F(1, 8), F(1, 4), F(3, 8)):
            rows = m.law([(1 - probability, cost), (probability, cost + 2)])
            eta, root_budget, bad_budget = cost, 2 * probability, F(2)
            cap = cost + 4 * probability
            records.case("allocation", f"{cost}/{probability}", {
                "root_cvar": m.upper_tail_cvar(rows, F(1, 2)) == cap,
                "budget_can_increase": bad_budget > root_budget,
                "physical_weighted_budget": probability * bad_budget == root_budget,
                "conditional_cap_overrestricts": cost + 2 > cap,
                "terminal_hinge": m.hinge(rows, eta) == root_budget,
                "paid_cost_translation": m.mean(rows) - 2 * probability == sum(m.paid_parts(cost).values(), F(0)),
            }, {"law": rows, "cost": cost, "probability": probability, "eta": eta,
                "root_budget": root_budget, "child_budgets": [F(0), bad_budget], "cap": cap})

    budgets = tuple(F(k, 8) for k in range(13)) + (F(7, 4),)
    for cost in COSTS:
        points = m.deterministic_points(cost)
        for budget in budgets:
            lp = m.policy_lp(points, budget)
            dual, slope = m.policy_dual(points, budget)
            dp = m.budget_bellman(cost, budget)
            atoms = m.terminal_atoms(cost, dp["left_probability"], dp["right_probability"])
            mixed = m.lottery_atoms(points, lp["weights"])
            allocated = (dp["z_left"] + dp["z_right"]) / 2
            records.case("lp", f"{cost}/{budget}", {
                "primal_bellman_closed": lp["value"] == dp["value"] == m.closed_value(cost, budget),
                "dual_equality": dual == lp["value"] and slope >= 0,
                "allocated_budget": allocated <= budget and 0 <= dp["z_left"] <= 2
                    and 0 <= dp["z_right"] <= 1 and 2 * dp["left_probability"] == dp["z_left"]
                    and dp["right_probability"] == dp["z_right"],
                "behavioral_replay_value": m.atom_mean(atoms, "utility") == dp["value"],
                "behavioral_replay_hinge": m.atom_hinge(atoms, cost) == allocated <= budget,
                "root_mixture_replay": m.atom_mean(mixed, "utility") == lp["value"]
                    and m.atom_hinge(mixed, cost) <= budget and sum(lp["weights"], F(0)) == 1
                    and all(weight >= 0 for weight in lp["weights"])
                    and sum(weight > 0 for weight in lp["weights"]) <= 2,
                "paid_cost_ledger": all(row["paid"] == cost == sum(row["fees"].values(), F(0))
                                        for row in atoms + mixed),
            }, {"cost": cost, "eta": cost, "budget": budget, "points": points,
                "lp": lp, "dual": dual, "dual_slope": slope, "bellman": dp,
                "behavioral_atoms": atoms, "root_lottery_atoms": mixed})

    for cost in COSTS:
        first = m.shifted(m.law([(1, 1)]), cost)
        second = m.shifted(m.law([(F(3, 4), 0), (F(1, 4), 2)]), cost)
        mixed = m.mixture(first, second, F(1, 2))
        cap = cost + 1
        first_value, first_eta = m.threshold_cvar(first, F(1, 2))
        second_value, second_eta = m.threshold_cvar(second, F(1, 2))
        records.case("law_mixture", str(cost), {
            "endpoints_feasible": first_value == second_value == cap,
            "mixed_infeasible": m.upper_tail_cvar(mixed, F(1, 2)) == cost + F(5, 4) > cap,
            "threshold_witness_not_pastable": first_eta == cost + 1 and second_eta == cost
                and first_eta + 2 * m.hinge(second, first_eta) > cap,
        }, {"cost": cost, "first": first, "second": second, "mixed": mixed,
            "first_eta": first_eta, "second_eta": second_eta, "cap": cap})

    for weight in (F(1, 4), F(1, 2), F(3, 4)):
        values, weights = (F(1), F(3)), (weight, 1 - weight)
        combined = m.harmonic(values, weights)
        linear = sum((p * v for p, v in zip(weights, values, strict=True)), F(0))
        partials = tuple(combined ** 2 * p / v ** 2
                         for p, v in zip(weights, values, strict=True))
        records.case("nonlinear", str(weight), {
            "exact_harmonic": combined == F(3) / (1 + 2 * weight),
            "not_linear_root_mixture": combined < linear,
            "monotone_child_partials": all(partial > 0 for partial in partials),
        }, {"weights": weights, "child_values": values, "harmonic": combined,
            "linear_prediction": linear, "partials": partials})

    child_values = (F(1), F(2))
    greedy_parent = -max(child_values)
    actual_parent = max(-value for value in child_values)
    records.case("nonmonotone", "negative_parent", {
        "child_maximum_loses_parent_optimum": greedy_parent == -2 and actual_parent == -1,
        "coordinate_monotonicity_fails": -child_values[0] > -child_values[1],
    }, {"child_values": child_values, "greedy_parent": greedy_parent, "true_parent": actual_parent})

    for cost in COSTS:
        rows = m.law([(F(1, 2), cost), (F(1, 2), cost + 2)])
        eta, budget = cost + 1, F(0)
        actual = m.hinge(rows, eta)
        collapsed = max(m.mean(rows) - eta, F(0))
        records.case("hidden_loss", str(cost), {
            "integrate_actual_hinge": actual == F(1, 2),
            "mean_proxy_drops_tail": collapsed == 0,
            "proxy_falsely_accepts_zero_budget": collapsed <= budget < actual,
        }, {"terminal_belief_law": rows, "eta": eta, "budget": budget,
            "actual_hinge": actual, "hinge_of_mean": collapsed})

    for fee in (F(1, 8), F(1, 4), F(1, 2)):
        base = m.law([(1, 1)])
        paid = m.shifted(base, fee)
        records.case("planning_fee", str(fee), {
            "uncharged_base_feasible": m.hinge(base, F(1)) == 0
                and m.upper_tail_cvar(base, F(1, 2)) == 1,
            "planning_fee_consumes_hinge": m.hinge(paid, F(1)) == fee > 0,
            "paid_loss_violates_old_cap": m.upper_tail_cvar(paid, F(1, 2)) == 1 + fee > 1,
        }, {"base_law": base, "actual_paid_law": paid, "extra_planning_fee": fee,
            "fixed_eta": F(1), "old_risk_budget": F(0), "old_cvar_cap": F(1)})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--publication", required=True)
    args = parser.parse_args()
    assert re.fullmatch("[0-9a-f]{40}", args.publication), "publication format, not Git proof"
    root = Path(__file__).resolve().parent
    before = verify_sources(root)
    output = args.output.resolve()
    assert not output.is_relative_to(root) and not root.is_relative_to(output)
    output.mkdir(exist_ok=False)
    records = None
    start = time.perf_counter()
    try:
        sys.path.insert(0, str(root))
        model = importlib.import_module("finite_model")
        assert Path(model.__file__).resolve() == root / "finite_model.py"
        records = Records(output)
        run(records, model)
        records.close()
        assert records.case_count == PLAN["cases"] and records.check_count == PLAN["checks"]
        assert records.groups == PLAN["groups"]
        after = verify_sources(root)
        assert before == after
        write_json(output / "SOURCE_IDENTITIES.json", {"before": before, "after": after})
        write_json(output / "RESULT.json", {
            "passed": True, "publication": args.publication, "plan": PLAN,
            "actual_cases": records.case_count, "actual_checks": records.check_count,
            "groups": records.groups, "elapsed_seconds": time.perf_counter() - start,
            "scope": "finite synthetic Fraction cases only; no model, data, or training",
        })
        files = {path.name: identity(path) for path in sorted(output.iterdir()) if path.is_file()}
        assert set(files) == {"records.jsonl", "checks.jsonl", "SOURCE_IDENTITIES.json", "RESULT.json"}
        write_json(output / "MANIFEST.json", {"exclude_self": True, "files": files})
        print(json.dumps({"passed": True, "cases": records.case_count, "checks": records.check_count}))
        return 0
    except BaseException as error:
        if records is not None:
            try:
                records.close()
            except BaseException:
                traceback.print_exc()
        write_json(output / "FAILED.json", {
            "passed": False, "error_type": type(error).__name__, "error": str(error),
            "cases_started": records.case_count if records else 0,
            "checks_started": records.check_count if records else 0,
            "source_identity_before": before,
        })
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
