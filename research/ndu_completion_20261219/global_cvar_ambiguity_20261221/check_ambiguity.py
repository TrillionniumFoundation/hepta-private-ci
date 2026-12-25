"""SOURCE ONLY: finite ambiguity qualification; never a learned-risk solver."""
import argparse, hashlib, importlib, json, os, re, stat, sys, time, traceback
from pathlib import Path
from fractions import Fraction as F

FILES = ("PROTOCOL.md", "finite_ambiguity.py", "check_ambiguity.py")
PLAN = {"cases": 77, "checks": 464, "groups": {
    "support": [30, 150], "critic_cost": [36, 252], "nominal": [3, 24],
    "adjoint": [3, 15], "adaptive": [1, 4], "omitted_fee": [3, 15], "misspecified": [1, 4]}}
# name, interval, nominal center, TV radius; boundary_zero is intentionally clipped.
INTERVALS = (("point", (F(1, 2), F(1, 2)), F(1, 2), F(0)),
             ("tight", (F(3, 8), F(5, 8)), F(1, 2), F(1, 8)),
             ("wide", (F(0), F(1)), F(1, 2), F(1, 2)),
             ("boundary_zero", (F(0), F(1, 4)), F(0), F(1, 4)),
             ("left_only", (F(1), F(1)), F(1), F(0)),
             ("right_only", (F(0), F(0)), F(0), F(0)))
COSTS = (F(0), F(1, 4), F(1, 2))


def identity(path):
    assert not path.is_symlink() and stat.S_ISREG(path.lstat().st_mode)
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def encode(value):
    if isinstance(value, F):
        return str(value.numerator) + "/" + str(value.denominator)
    if isinstance(value, dict):
        return {str(k): encode(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(v) for v in value]
    return value


def put(path, value):
    with path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(encode(value), sort_keys=True, indent=2) + "\n")
        stream.flush(); os.fsync(stream.fileno())


def verify(root):
    assert sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode and not sys.flags.optimize
    assert not ({"sitecustomize", "usercustomize"} & set(sys.modules))
    assert {p.name for p in root.iterdir()} == set(FILES) | {"SOURCE_FREEZE.json"}
    identities = {n: identity(root / n) for n in (*FILES, "SOURCE_FREEZE.json")}
    freeze = json.loads((root / "SOURCE_FREEZE.json").read_text())
    assert set(freeze) == {"schema", "files", "plan", "python"}
    assert freeze["schema"] == "hepta.global-cvar-ambiguity.freeze.v1" and freeze["plan"] == PLAN
    python = {"implementation": sys.implementation.name, "version": sys.version,
              "executable": identity(Path(sys.executable).resolve())}
    assert freeze["files"] == {n: identities[n] for n in FILES} and freeze["python"] == python
    return {"files": identities, "python": python}


class Records:
    def __init__(self, output):
        self.rows = (output / "records.jsonl").open("x", encoding="utf-8")
        self.checks = (output / "checks.jsonl").open("x", encoding="utf-8")
        self.n = self.k = 0
        self.groups = {}

    def case(self, group, label, tests, facts):
        self.n += 1
        counts = self.groups.setdefault(group, [0, 0]); counts[0] += 1
        self.rows.write(json.dumps(encode({"case": self.n, "group": group, "label": label, "facts": facts}), sort_keys=True) + "\n")
        self.rows.flush()
        for name, passed in tests.items():
            assert type(passed) is bool
            self.k += 1; counts[1] += 1
            self.checks.write(json.dumps({"check": self.k, "case": self.n, "name": name, "passed": passed}, sort_keys=True) + "\n")
            self.checks.flush()
            if not passed:
                raise AssertionError(f"{group}/{label}/{name}")
        for stream in (self.rows, self.checks):
            os.fsync(stream.fileno())

    def close(self):
        for stream in (self.rows, self.checks):
            if not stream.closed:
                stream.flush(); os.fsync(stream.fileno()); stream.close()


def run(r, m):
    children_set = ((F(0), F(0)), (F(1), F(1)), (F(2), F(0)),
                    (F(0), F(2)), (F(1, 4), F(3, 4)))
    for name, interval, nominal, radius in INTERVALS:
        for children in children_set:
            center = m.support_center(interval, children)
            endpoints = m.endpoint_table(interval, children)
            witness, maximum = max(endpoints, key=lambda item: item[1])
            interior = m.endpoint_table(m.probes(interval), children)
            nominal_value = nominal * children[0] + (1 - nominal) * children[1]
            tv = nominal_value + radius * abs(children[0] - children[1])
            strict = name == "boundary_zero" and children[0] < children[1]
            r.case("support", f"{name}/{children}", {
                "center_equals_endpoint_maximum": center == maximum,
                "endpoint_witness": witness in interval and witness * children[0] + (1 - witness) * children[1] == maximum,
                "five_physical_probes_bounded": all(value <= center for _, value in interior),
                "nominal_is_not_worst_case": nominal_value <= center,
                "clipped_tv_bound_and_strict_gap": tv >= center and (tv > center) == strict,
            }, {"interval": interval, "children": children, "nominal_p": nominal, "tv_radius": radius,
                "endpoints": endpoints, "probes": interior, "support": center, "witness": witness,
                "tv_upper": tv, "strict_tv_conservatism": strict})

    for cost in COSTS:
        left, right = m.terminal_laws(cost)
        truth = (m.hinge(left, F(1)), m.hinge(right, F(1)))
        for name, interval, nominal, radius in INTERVALS[:4]:
            for bias in (-1, 0, 1):
                estimates, errors, ranges = m.critic_box(truth, bias)
                budgets = tuple(pair[1] for pair in ranges)
                bound = m.support_center(interval, budgets)
                vertices = m.box_table(interval, ranges[0], ranges[1])
                true_bound = max(value for _, value in m.endpoint_table(interval, truth))
                root_budget = (true_bound + bound) / 2
                accepted = bound <= root_budget
                replay = [(p, m.hinge(m.mixture(p, left, right), F(1))) for p in m.probes(interval)]
                r.case("critic_cost", f"{cost}/{name}/{bias}", {
                    "conditional_hinge_closed_form": truth == ((1 + cost) / 4, cost),
                    "known_synthetic_critic_error": all(abs(v - h) <= e for v, h, e in zip(truth, estimates, errors, strict=True)),
                    "nonnegative_child_upper_bounds": all(0 <= v <= z for v, z in zip(truth, budgets, strict=True)),
                    "support_endpoint_agreement": bound == max(value for _, value in m.endpoint_table(interval, budgets)),
                    "independent_full_box_vertices": bound == max(row[3] for row in vertices),
                    "conservative_rejections_preserved": true_bound <= root_budget <= bound and accepted == (bias == -1),
                    "actual_latent_replay_and_all_fees": all(value <= root_budget for _, value in replay)
                        and sum(m.ledger(cost).values(), F(0)) == cost,
                }, {"cost": cost, "fees": m.ledger(cost), "eta": F(1), "left_law": left, "right_law": right,
                    "interval": interval, "nominal_p": nominal, "true_child_hinges": truth, "critic_estimates": estimates,
                    "critic_error_bounds": errors, "child_intervals": ranges, "child_budgets": budgets,
                    "eight_box_vertices": vertices, "true_worst_hinge": true_bound, "robust_upper": bound,
                    "root_budget": root_budget, "robust_accepted": accepted, "actual_replay": replay})

    interval, nominal = (F(1, 8), F(1, 4)), F(3, 16)
    for cost in COSTS:
        left, right = [(F(1), cost + 2)], [(F(1), cost)]
        nominal_hinge, robust = 2 * nominal, m.support_center(interval, (F(2), F(0)))
        naive_budget = (nominal_hinge + robust) / 2
        worst = m.mixture(interval[1], left, right)
        actual_cvar = m.upper_tail(worst, F(1, 2))
        naive_cap, safe_cap = cost + 2 * naive_budget, cost + 2 * robust
        r.case("nominal", str(cost), {
            "exact_declared_budgets": (nominal_hinge, naive_budget, robust) == (F(3, 8), F(7, 16), F(1, 2)),
            "nominal_accept_robust_reject": nominal_hinge <= naive_budget < robust,
            "physical_witness_violates_hinge": m.hinge(worst, cost) == robust > naive_budget,
            "global_cvar_violation": actual_cvar == cost + 1 > naive_cap == cost + F(7, 8),
            "robust_global_promise": actual_cvar == safe_cap,
            "branch_budget_can_increase": F(2) > robust and m.support_center(interval, (F(2), F(0))) == robust,
            "all_declared_probes_feasible": all(m.hinge(m.mixture(p, left, right), cost) <= robust for p in m.probes(interval)),
            "full_planning_dispatch_stop_cost": sum(m.ledger(cost).values(), F(0)) == cost,
        }, {"cost": cost, "fees": m.ledger(cost), "fixed_eta": cost, "interval": interval,
            "nominal_p": nominal, "child_budgets": [F(2), F(0)], "naive_root_budget": naive_budget,
            "robust_root_budget": robust, "worst_law": worst, "actual_cvar": actual_cvar,
            "naive_cap": naive_cap, "robust_cap": safe_cap, "naive_violation": actual_cvar - naive_cap})

    for p in (F(1, 8), F(1, 4), F(3, 8)):
        value = 1 / (p / 2 + 1 - p)  # harmonic NDU with child values (2,1)
        sensitivity = (value ** 2 * p / 4, value ** 2 * (1 - p))
        tilted = sensitivity[0] / sum(sensitivity, F(0))
        wrong, physical = 2 * tilted, 2 * p
        budget = (wrong + physical) / 2
        r.case("adjoint", str(p), {
            "actual_monotone_harmonic_sensitivities": min(sensitivity) > 0 and tilted == p / (4 - 3 * p),
            "normalized_lambda_not_physical_p": 0 < tilted < p < 1,
            "wrong_admission": wrong <= budget,
            "physical_budget_violation": physical > budget,
            "physical_support_reference": m.support_center((p, p), (F(2), F(0))) == physical,
        }, {"physical_p": p, "ndu_values": [F(2), F(1)], "ndu_harmonic": value,
            "sensitivities": sensitivity, "normalized_sensitivity_left": tilted,
            "child_risk_budgets": [F(2), F(0)], "root_budget": budget,
            "wrong_weighted_risk": wrong, "true_physical_risk": physical})

    # Each fixed report covers half of fitting outcomes; the selected report never covers.
    reports = ((F(0), F(1)), (F(1), F(0)))
    coverage = tuple(sum((F(1, 2) for bound in row if 1 <= bound), F(0)) for row in reports)
    selected = (reports[0][0], reports[1][1])
    adaptive_coverage = sum((F(1, 2) for bound in selected if 1 <= bound), F(0))
    r.case("adaptive", "two_pointwise_reports", {
        "each_fixed_candidate_covers_half": coverage == (F(1, 2), F(1, 2)),
        "selection_uses_observed_fitting_outcome": selected == (F(0), F(0)),
        "adaptive_coverage_is_zero": adaptive_coverage == 0 < min(coverage),
        "selected_zero_budget_is_unsafe": all(bound <= 0 < 1 for bound in selected),
    }, {"outcome_probabilities": [F(1, 2), F(1, 2)], "reports": reports,
        "true_conditional_hinge_for_both_candidates": F(1), "fixed_coverages": coverage,
        "selected_bounds": selected, "adaptive_coverage": adaptive_coverage})

    for fee in (F(1, 8), F(1, 4), F(1, 2)):
        old_budget, old_cap = F(1, 2), F(1)
        paid = m.mixture(F(1, 4), [(F(1), 2 + fee)], [(F(1), fee)])
        r.case("omitted_fee", str(fee), {
            "uncharged_robust_gate_accepts": m.support_center(interval, (F(2), F(0))) <= old_budget,
            "new_fee_increases_worst_hinge": m.hinge(paid, F(0)) == old_budget + fee > old_budget,
            "true_global_cvar_violates_old_cap": m.upper_tail(paid, F(1, 2)) == old_cap + fee > old_cap,
            "paid_support_agrees": m.support_center(interval, (2 + fee, fee)) == old_budget + fee,
            "all_actual_synthetic_fee_parts": sum(m.ledger(fee).values(), F(0)) == fee,
        }, {"fixed_eta": F(0), "interval": interval, "extra_fee": fee, "fee_parts": m.ledger(fee),
            "old_budget": old_budget, "old_cap": old_cap, "paid_worst_law": paid})

    actual_p, declared_budget = F(3, 4), F(1, 2)
    outside = m.mixture(actual_p, [(F(1), F(2))], [(F(1), F(0))])
    r.case("misspecified", "true_p_outside_declared_interval", {
        "true_model_not_in_set": actual_p > interval[1],
        "declared_robust_gate_accepts": m.support_center(interval, (F(2), F(0))) == declared_budget,
        "true_hinge_violates_budget": m.hinge(outside, F(0)) == F(3, 2) > declared_budget,
        "true_cvar_violates_cap": m.upper_tail(outside, F(1, 2)) == 2 > 2 * declared_budget,
    }, {"declared_interval": interval, "actual_p": actual_p, "child_budgets": [F(2), F(0)],
        "root_budget": declared_budget, "actual_law": outside, "coverage_assumption_fails": True})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--publication", required=True)
    args = parser.parse_args()
    assert re.fullmatch("[0-9a-f]{40}", args.publication), "identity string, not publication proof"
    root = Path(__file__).resolve().parent
    before = verify(root)
    output = args.output.resolve()
    assert not output.is_relative_to(root) and not root.is_relative_to(output)
    output.mkdir(exist_ok=False)
    records, start = None, time.perf_counter()
    try:
        sys.path.insert(0, str(root))
        model = importlib.import_module("finite_ambiguity")
        assert Path(model.__file__).resolve() == root / "finite_ambiguity.py"
        records = Records(output)
        run(records, model)
        records.close()
        assert (records.n, records.k, records.groups) == (PLAN["cases"], PLAN["checks"], PLAN["groups"])
        after = verify(root)
        assert before == after
        put(output / "SOURCE_IDENTITIES.json", {"before": before, "after": after})
        put(output / "RESULT.json", {"passed": True, "publication": args.publication, "plan": PLAN,
            "actual_cases": records.n, "actual_checks": records.k, "groups": records.groups,
            "elapsed_seconds": time.perf_counter() - start,
            "scope": "finite synthetic known intervals; no model/data/training or statistical coverage claim"})
        files = {p.name: identity(p) for p in output.iterdir()}
        assert set(files) == {"records.jsonl", "checks.jsonl", "SOURCE_IDENTITIES.json", "RESULT.json"}
        put(output / "MANIFEST.json", {"exclude_self": True, "files": files})
        print(json.dumps({"passed": True, "cases": records.n, "checks": records.k}))
        return 0
    except BaseException as error:
        if records is not None:
            try:
                records.close()
            except BaseException:
                traceback.print_exc()
        put(output / "FAILED.json", {"passed": False, "type": type(error).__name__, "detail": str(error),
            "cases_started": records.n if records else 0, "checks_started": records.k if records else 0})
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
