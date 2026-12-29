"""First, frozen, public synthetic qualification; never loads existing models/data."""
from __future__ import annotations

import argparse
import csv
from decimal import Decimal, localcontext
from fractions import Fraction
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import platform
import sys
import time
import traceback

import bellman
import independent_decimal as ind
import reference_model as model

ROOT = Path(__file__).resolve().parent


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def clean(value):
    if isinstance(value, (Decimal, Fraction)):
        return str(value)
    if isinstance(value, model.State):
        return {"x": value.x, "preference": value.preference,
                "beta": str(value.beta), "budget_units": str(value.budget_units)}
    if isinstance(value, dict):
        return {str(k): clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    return value


def write_json(path: Path, value) -> None:
    path.write_text(json.dumps(clean(value), ensure_ascii=False, sort_keys=True, indent=2,
                               allow_nan=False) + "\n", encoding="utf-8")


def write_csv(path: Path, rows: list) -> None:
    with path.open("wb") as raw:
        with gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as zipped:
            with io.TextIOWrapper(zipped, encoding="utf-8", newline="") as stream:
                writer = csv.writer(stream, lineterminator="\n")
                writer.writerow(["case", "rank", "visible_policy", "recursive_B_value"])
                writer.writerows(rows)


def verify_sources() -> dict:
    manifest = json.loads((ROOT / "SOURCE_MANIFEST.json").read_text())
    for row in manifest["files"]:
        path = ROOT / row["path"]
        if not path.is_file() or path.stat().st_size != row["bytes"] or digest(path) != row["sha256"]:
            raise RuntimeError(f"frozen source mismatch: {row['path']}")
    admitted = {r["path"] for r in manifest["files"] if r["path"].endswith(".py")}
    if admitted != {p.name for p in ROOT.glob("*.py")}:
        raise RuntimeError("undeclared executable source")
    return {"manifest_sha256": digest(ROOT / "SOURCE_MANIFEST.json"), "files": manifest["files"]}


def residual_probe(tree: dict, solved: dict) -> dict:
    n = tree["steps"]
    w = {key: solved["values"][key] + (-1 if key.count("p") % 2 else 1)
         * (node["steps_left"] + 1) / 10000.0 for key, node in tree["nodes"].items()}
    eps, errors, choices, residuals = [0.0] * (n + 1), [0.0] * (n + 1), {}, {}
    order = sorted(tree["nodes"], key=lambda key: (tree["nodes"][key]["steps_left"], key))
    for key in order:
        node = tree["nodes"][key]
        depth = n - node["steps_left"]
        candidates = [(node["terminal"], None)]
        candidates.extend((bellman.action_value(tree, node, a, w)["value"], a) for a in sorted(node["actions"]))
        best = max(range(len(candidates)), key=lambda i: (candidates[i][0], -i))
        choices[key] = candidates[best][1]
        residuals[key] = abs(w[key] - candidates[best][0])
        eps[depth] = max(eps[depth], residuals[key])
        errors[depth] = max(errors[depth], abs(w[key] - solved["values"][key]))
    actual = {}
    for key in order:
        node, a = tree["nodes"][key], choices[key]
        actual[key] = node["terminal"] if a is None else bellman.action_value(tree, node, a, actual)["value"]
    bounds = [sum(eps[i:]) for i in range(n + 1)]
    return {"perturbed_values": w, "node_residuals": residuals, "residual_sup_by_depth": eps,
            "actual_error_sup_by_depth": errors, "sum_residual_bound_by_depth": bounds,
            "greedy_choices": choices, "greedy_actual_values": actual,
            "root_greedy_regret": solved["values"]["root"] - actual["root"],
            "root_regret_upper_bound": 2 * bounds[0]}


def primary_case(initial: dict, budget: Fraction, h: Fraction, steps: int) -> dict:
    state = model.State(float(Fraction(initial["x"])), 0.2, Fraction(initial["beta"]), budget)
    tree = bellman.make_tree(state, h, steps)
    solved = bellman.solve(tree)
    return {"tree": tree, "solved": solved, "residual_probe": residual_probe(tree, solved)}


def admission_probes() -> dict:
    base = (0.2, 0.6, 0.5, 1.0 / 16, 0.1, 0.04, 0.1, -0.01)
    valid = model.State(0.0, 0.2, Fraction(1, 2), Fraction(3))
    h = Fraction(1, 16)

    def change(index, value):
        args = list(base)
        args[index] = value
        return lambda: bellman.implicit(*args)

    tests = {
        "zero_h": change(3, 0.0), "p_zero": change(2, 0.0), "p_one": change(2, 1.0),
        "negative_r": change(4, -0.1), "negative_kappa": change(5, -0.1),
        "negative_amplitude": change(6, -0.1), "nonfinite_child": change(0, math.nan),
        "monotonicity_violation": change(6, 10.0),
        "negative_prior": lambda: model.State(0.0, 0.2, Fraction(-1, 10), Fraction(3)).validate(),
        "prior_above_one": lambda: model.State(0.0, 0.2, Fraction(11, 10), Fraction(3)).validate(),
        "unknown_action": lambda: model.transition(valid, 2, -1, h),
        "invalid_observation": lambda: model.transition(valid, 0, 0, h),
        "budget_overdraw": lambda: model.transition(model.State(0.0, 0.2, Fraction(1, 2), Fraction(1)), 1, -1, h),
        "negative_budget": lambda: model.State(0.0, 0.2, Fraction(1, 2), Fraction(-1)).validate(),
    }
    results = {}
    for name, call in tests.items():
        try:
            call()
            results[name] = {"rejected": False}
        except ValueError as exc:
            results[name] = {"rejected": True, "type": type(exc).__name__, "message": str(exc)}
        except Exception as exc:
            results[name] = {"rejected": False, "unexpected_error": repr(exc)}
    partial = model.State(0.0, 0.2, Fraction(1, 2), Fraction(1, 2))
    tree = bellman.make_tree(partial, h, 3)
    result = bellman.solve(tree)
    return {"rejections": results, "partial_budget": {"node_count": len(tree["nodes"]),
        "root_policy": result["policies"]["root"], "root_value": result["values"]["root"],
        "terminal_value": model.terminal(partial), "root_actions": tree["nodes"]["root"]["actions"]}}


def run(out: Path) -> dict:
    source = verify_sources()
    protocol = json.loads((ROOT / "PROTOCOL.json").read_text())
    if protocol["profile"] != model.PROFILE or protocol["parameters"]["h"] != "1/16" or protocol["parameters"]["steps"] != 3:
        raise RuntimeError("unsupported frozen experiment identity")
    out.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    q = {"schema": "hepta.controlled-bsde-b.result.v1", "profile": model.PROFILE,
         "identity": "first_v1", "source": source, "protocol_sha256": digest(ROOT / "PROTOCOL.json"),
         "environment": {"python": sys.version, "platform": platform.platform(), "dependencies": "stdlib only"},
         "checks": [], "exceptions": [], "scope": protocol["upstream_separation"]}
    primary, decimals, rows_by_precision, locals_by_precision = {}, {}, {}, {}
    completed = False
    pending_interrupt = None
    q["completed"] = False
    q["interrupted"] = False

    def check(name: str, passed: bool, evidence=None):
        q["checks"].append({"name": name, "passed": bool(passed), "evidence": clean(evidence)})

    try:
        h, steps = Fraction(1, 16), 3
        cases = [(f"{ic['id']}_b{b}", ic, Fraction(b))
                 for ic in protocol["parameters"]["initial_conditions"] for b in protocol["parameters"]["budget_units"]]
        check("fixed_hypotheses", h * model.H_BOUND ** 2 <= Fraction(1, 4)
              and 12 * Fraction(3, 25) ** 2 * h < 1,
              {"observation_h_H2": h * model.H_BOUND ** 2,
               "monotonicity_12_Amax2_h": 12 * Fraction(3, 25) ** 2 * h})
        for case_id, initial, budget in cases:
            result = primary_case(initial, budget, h, steps)
            primary[case_id] = result
            tree, solved = result["tree"], result["solved"]
            exact_bayes, budget_ok, bounded = True, True, True
            slopes, sums, residuals = [], [], []
            for key, node in tree["nodes"].items():
                joint, state = node["joint_target_history"], node["state"]
                exact_bayes &= state.beta == joint[1] / sum(joint)
                bounded &= abs(solved["values"][key]) <= float(Fraction(1001, 1000) + Fraction(1, 50) * h * node["steps_left"]) + 1e-12
                for a, edge in node["actions"].items():
                    for child, meta in zip(edge["children"], edge["metadata"]):
                        child_node = tree["nodes"][child]
                        exact_bayes &= meta["mass"] == sum(child_node["joint_target_history"]) / sum(joint)
                        budget_ok &= child_node["state"].budget_units == state.budget_units - (a + 1)
                    k = solved["details"][key]["kernels"][str(a)]
                    slopes.extend((k["dminus"], k["dplus"]))
                    sums.append(k["derivative_sum"])
                    residuals.append(abs(k["residual"]))
            check(case_id + ":exact_Bayes_budget_bound", exact_bayes and budget_ok and bounded)
            check(case_id + ":primary_implicit_monotonicity", min(slopes) >= 0 and max(sums) <= 1
                  and max(residuals) <= 1e-12,
                  {"min_partial": min(slopes), "max_partial_sum": max(sums), "max_F64_residual": max(residuals)})
            probe = result["residual_probe"]
            check(case_id + ":global_residual_and_greedy_bounds",
                  all(e <= b + 1e-12 for e, b in zip(probe["actual_error_sup_by_depth"], probe["sum_residual_bound_by_depth"]))
                  and -1e-12 <= probe["root_greedy_regret"] <= probe["root_regret_upper_bound"] + 1e-12,
                  {"regret": probe["root_greedy_regret"], "bound": probe["root_regret_upper_bound"]})

        for precision in protocol["finite_control"]["decimal_precisions"]:
            decimals[precision], rows_by_precision[precision] = {}, []
            with localcontext() as context:
                context.prec = precision
                for case_id, initial, budget in cases:
                    def retain_root(rank, word, value, case_id=case_id, precision=precision):
                        rows_by_precision[precision].append([case_id, rank, word, str(value)])
                    result = ind.enumerate_case(initial, budget, h, steps, progress=retain_root)
                    decimals[precision][case_id] = result
                    expected = protocol["finite_control"]["policy_count_by_budget"][str(budget)]
                    stats = result["statistics"]
                    check(f"{case_id}:Decimal{precision}:complete_enumeration",
                          len(result["policies"]) == expected and stats["min_child_derivative"] >= 0
                          and stats["max_derivative_sum"] <= 1 and stats["max_root_residual"] <= Decimal("1e-80"), stats)
                local_rows = [ind.local_probe(a, Fraction(1, 4 ** j))
                              for j in protocol["local_consistency"]["h_powers_of_four"] for a in (0, 1)]
                negative = ind.negative_controls()
                locals_by_precision[precision] = {"rows": local_rows, "negative_controls": negative}
                max_local = max(abs(r["local_error_over_h2"]) for r in local_rows)
                max_mean = max(abs(r["mean_error_over_h2"]) for r in local_rows)
                max_z = max(abs(r["z_error_over_h"]) for r in local_rows)
                max_moment = max(abs(e) for r in local_rows for e in r["moment_errors"].values())
                check(f"Decimal{precision}:smooth_local_consistency",
                      len(local_rows) == 18 and max(max_local, max_mean, max_z) <= 10,
                      {"local_h2": max_local, "mean_h2": max_mean, "Z_h": max_z})
                check(f"Decimal{precision}:exact_observation_and_diffusion_moments",
                      all(r["exact_bayes_martingale_error"] == 0 for r in local_rows) and max_moment <= Decimal("1e-90"), max_moment)
                check(f"Decimal{precision}:negative_controls",
                      negative["missing_Z_normalization"]["absolute_generator_gap"] > Decimal("1e-3")
                      and negative["frozen_prior_after_signal"]["gap"] > Fraction(1, 5)
                      and negative["double_running_charge"]["extra_charge"] > Decimal("1e-4"), negative)

        with localcontext() as context:
            context.prec = 160
            p0, p1 = protocol["finite_control"]["decimal_precisions"]
            max_policy_difference, max_node_difference, max_local_difference = Decimal(0), Decimal(0), Decimal(0)
            comparisons, continuation_cases = [], []
            for case_id, initial, budget in cases:
                low, high = decimals[p0][case_id], decimals[p1][case_id]
                if len(low["policies"]) != len(high["policies"]):
                    raise RuntimeError("independent precision policy counts disagree")
                for a, b in zip(low["policies"], high["policies"]):
                    if a["word"] != b["word"]:
                        raise RuntimeError("independent precision policy identities disagree")
                    max_policy_difference = max(max_policy_difference, abs(a["value"] - b["value"]))
                lo_root, hi_root = low["nodes"]["root"], high["nodes"]["root"]
                check(case_id + ":two_precision_best_policy", lo_root["best_policy"] == hi_root["best_policy"],
                      {"Decimal100": lo_root["best_policy"], "Decimal140": hi_root["best_policy"],
                       "top_gap_140": hi_root["first_second_gap"]})
                if hi_root["best_policy"] != "E":
                    continuation_cases.append(case_id)
                if set(high["nodes"]) != set(primary[case_id]["tree"]["nodes"]):
                    raise RuntimeError("physical visible-history tree keys disagree")
                max_physical = Decimal(0)
                exact_histories = True
                for key, hn in high["nodes"].items():
                    ln, pn = low["nodes"][key], primary[case_id]["tree"]["nodes"][key]
                    for field in ("x", "preference", "terminal", "best_value"):
                        max_node_difference = max(max_node_difference, abs(ln[field] - hn[field]))
                    state = pn["state"]
                    exact_histories &= state.beta == hn["beta"] and state.budget_units == hn["budget_units"]
                    exact_histories &= pn["joint_target_history"] == hn["joint_target_history"]
                    max_physical = max(max_physical, abs(Decimal.from_float(state.x) - hn["x"]),
                                       abs(Decimal.from_float(state.preference) - hn["preference"]),
                                       abs(Decimal.from_float(pn["terminal"]) - hn["terminal"]))
                primary_root = primary[case_id]["solved"]["values"]["root"]
                primary_word = primary[case_id]["solved"]["policies"]["root"]
                by_word = {item["word"]: item["value"] for item in high["policies"]}
                error = abs(Decimal.from_float(primary_root) - hi_root["best_value"])
                regret = hi_root["best_value"] - by_word[primary_word]
                row = {"case": case_id, "policy_count": len(high["policies"]),
                       "F64_root": primary_root, "Decimal140_root": hi_root["best_value"],
                       "F64_root_error": error, "F64_selected_regret": regret,
                       "F64_policy": primary_word, "Decimal140_policy": hi_root["best_policy"],
                       "max_physical_and_terminal_error": max_physical}
                comparisons.append(row)
                check(case_id + ":independent_full_policy_and_physics_check",
                      exact_histories and max_physical <= Decimal("1e-12") and error <= Decimal("1e-12")
                      and 0 <= regret <= Decimal("1e-12"), row)
            for a, b in zip(locals_by_precision[p0]["rows"], locals_by_precision[p1]["rows"]):
                if (a["action"], a["h"]) != (b["action"], b["h"]):
                    raise RuntimeError("local probe identity mismatch")
                for field in ("phi", "mean", "z_h", "z_limit", "generator_phi", "driver_limit", "implicit_value",
                              "local_error_over_h2", "mean_error_over_h2", "z_error_over_h"):
                    max_local_difference = max(max_local_difference, abs(a[field] - b[field]))
                for field in a["moment_errors"]:
                    max_local_difference = max(max_local_difference, abs(a["moment_errors"][field] - b["moment_errors"][field]))
            check("independent_precision_agreement", max(max_policy_difference, max_node_difference, max_local_difference) <= Decimal("1e-75"),
                  {"all_policies": max_policy_difference, "all_visible_nodes": max_node_difference, "local_probes": max_local_difference})
            check("complete_candidate_counts", len(cases) == 6 and
                  all(len(rows_by_precision[p]) == 2292 for p in (p0, p1)),
                  {str(p): len(rows_by_precision[p]) for p in (p0, p1)})
            check("nontrivial_continuation_exercised", len(continuation_cases) > 0, continuation_cases)
            q["root_comparisons"] = comparisons
            q["cross_precision_maxima"] = {"policies": max_policy_difference, "nodes": max_node_difference, "local": max_local_difference}

        probes = admission_probes()
        check("all_declared_rejections", set(probes["rejections"]) == set(protocol["rejection_cases"])
              and len(probes["rejections"]) == 14 and all(r["rejected"] for r in probes["rejections"].values()), probes["rejections"])
        partial = probes["partial_budget"]
        check("last_partial_budget_forces_Emit", partial["node_count"] == 1 and partial["root_policy"] == "E"
              and partial["root_value"] == partial["terminal_value"] and partial["root_actions"] == {}, partial)
        q["admission_probes"] = probes
        completed = True
    except Exception as exc:
        completed = False
        q["exceptions"].append({"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()})
    except BaseException as exc:
        completed = False
        q["interrupted"] = True
        q["exceptions"].append({"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()})
        pending_interrupt = exc
    finally:
        try:
            after = verify_sources()
            check("source_unchanged", after == source)
        except BaseException as exc:
            completed = False
            q["exceptions"].append({"phase": "source_after", "type": type(exc).__name__,
                                    "message": str(exc), "traceback": traceback.format_exc()})
            if not isinstance(exc, Exception):
                q["interrupted"] = True
                pending_interrupt = exc
            check("source_unchanged", False, repr(exc))
        q["completed"] = completed
        q["passed"] = completed and not q["exceptions"] and bool(q["checks"]) and all(c["passed"] for c in q["checks"])
        q["elapsed_seconds"] = time.perf_counter() - started
        q["retained_candidate_counts"] = {str(k): len(v) for k, v in rows_by_precision.items()}
        try:
            write_json(out / "PRIMARY_BELLMAN.json", primary)
            for precision in protocol["finite_control"]["decimal_precisions"]:
                compact = {case: {key: value for key, value in result.items() if key != "policies"}
                           for case, result in decimals.get(precision, {}).items()}
                write_json(out / f"DECIMAL_{precision}.json", compact)
                write_csv(out / f"ALL_POLICIES_{precision}.csv.gz", rows_by_precision.get(precision, []))
                write_json(out / f"LOCAL_{precision}.json", locals_by_precision.get(precision, {}))
            write_json(out / "QUALIFICATION.json", q)
            files = [{"path": p.name, "bytes": p.stat().st_size, "sha256": digest(p)}
                     for p in sorted(out.iterdir()) if p.is_file()]
            write_json(out / "RESULT_MANIFEST.json", {"schema": "hepta.result.files.v1", "files": files})
        except BaseException as exc:
            q["completed"], q["passed"] = False, False
            q["interrupted"] = q["interrupted"] or not isinstance(exc, Exception)
            q["exceptions"].append({"phase": "result_serialization", "type": type(exc).__name__,
                                    "message": str(exc), "traceback": traceback.format_exc()})
            try:
                write_json(out / "QUALIFICATION.json", q)
            except BaseException:
                pass  # Storage failure or a second interrupt cannot be promised durable.
            raise
    if pending_interrupt is not None:
        raise pending_interrupt
    return q


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.out.resolve())
    print(json.dumps(clean({"passed": result["passed"], "out": str(args.out.resolve()),
                           "source_manifest_sha256": result["source"]["manifest_sha256"],
                           "checks": len(result["checks"]), "failed": [c["name"] for c in result["checks"] if not c["passed"]],
                           "exceptions": result["exceptions"], "elapsed_seconds": result["elapsed_seconds"],
                           "retained_candidate_counts": result["retained_candidate_counts"]}), ensure_ascii=False))
    raise SystemExit(0 if result["passed"] else 1)
