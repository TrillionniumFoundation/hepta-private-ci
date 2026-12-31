"""Frozen finite-law endpoint experiment, with explicit work and failure records."""
import argparse
from fractions import Fraction as Q
import hashlib
import json
import os
from pathlib import Path
import sys
import time

sys.dont_write_bytecode = True


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encode(value):
    if isinstance(value, Q):
        return str(value)
    if isinstance(value, dict):
        return {key: encode(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [encode(item) for item in value]
    return value


def error_record(phase, error):
    return {"phase": phase, "type": type(error).__name__, "message": str(error)[:4096]}


def save(path, value, cap):
    raw = (json.dumps(encode(value), ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    if len(raw) > cap:
        raise ValueError("artifact capacity exceeded before write")
    with path.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    if path.read_bytes() != raw:
        raise OSError("complete artifact readback mismatch")
    return pin(raw)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--saved-result", required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    output = Path(args.output).absolute()
    checks, rows, endpoints, errors, tracked = [], [], [], [], {}
    work = {"started": 0, "completed": 0, "current_case": None}
    began = time.monotonic()
    output_ready = False
    science_complete = False

    def check(name, condition):
        checks.append({"name": name, "passed": bool(condition)})
        if not condition:
            raise AssertionError(name)

    def read(path, expected):
        raw = path.read_bytes()
        check("pin:" + path.name, pin(raw) == expected)
        tracked[str(path)] = expected
        return raw

    try:
        output.mkdir(mode=0o700, exist_ok=False)
        output_ready = True
        freeze_path = root / "SOURCE_FREEZE.json"
        raw = freeze_path.read_bytes()
        check("external-freeze", pin(raw)["sha256"] == args.freeze_sha256)
        tracked[str(freeze_path)] = pin(raw)
        for name, expected in json.loads(raw)["files"].items():
            check("flat-source:" + name, Path(name).name == name and name not in (".", ".."))
            read(root / name, expected)
        menu = json.loads((root / "MENU.json").read_bytes())
        saved = json.loads(read(Path(args.saved_result), menu["saved_result"]))
        check("old-successful-original", saved["complete"] and saved["passed"] and not saved["errors"])
        check("old-case-identities", [r["id"] for r in saved["results"]] == [c["id"] for c in menu["original_cases"]])
        from probability_interval_v2 import solve, sqrt_interval, moments
        from simplex_differential import exact_state, vjp_enclosure, scale
        parameters = menu["solver_parameters"]
        max_width = Q(menu["maximum_value_width"])
        lookup = {}

        def execute(case, group):
            key = case["id"]
            work["started"] += 1
            work["current_case"] = key
            answer = solve(case["p"], case["values"], case["beta"], case["delta"], **parameters)
            work["completed"] += 1
            rows.append({"id": key, "group": group, **answer})
            lookup[key] = answer
            check(key + ":ordered-small-value-interval", 0 <= answer["value"][1] - answer["value"][0] <= max_width)
            check(key + ":no-bracket-expansion", answer["bracket_expansions"] == 0)
            check(key + ":used-primal-gap", answer["inner_gap_upper"] == answer["primal_value"][1] - answer["value"][0] >= 0)
            check(key + ":feasible-probability", sum(answer["feasible_q"]) == 1 and min(answer["feasible_q"]) >= 0)
            if answer["beta"] > 0 and answer["variance"] > 0:
                lo, hi = answer["root"]
                a, b = answer["root_initial_bracket"]
                check(key + ":preserved-analytic-bracket", a <= lo <= hi <= b)
                check(key + ":root-precision", hi - lo <= Q(1, 1 << parameters["root_bits"]))
                if answer["original_optimizer_nonnegative"]:
                    check(key + ":feasible-shortcut", answer["iterations"] == 0)
            work["current_case"] = None
            return answer

        comparisons = []
        for case, old in zip(menu["original_cases"], saved["results"]):
            key = case["id"]
            check(key + ":identical-old-input", all(case[k] == old[k] for k in ("p", "values", "beta", "delta")))
            new = execute(case, "original-input-v2")
            old_value = tuple(map(Q, old["value"]))
            check(key + ":value-interval-overlap", max(new["value"][0], old_value[0]) <= min(new["value"][1], old_value[1]))
            check(key + ":same-feasibility-decision", new["original_optimizer_nonnegative"] == old["original_optimizer_nonnegative"])
            if new["root"] is not None:
                old_root = tuple(map(Q, old["root"]))
                check(key + ":root-interval-overlap", max(new["root"][0], old_root[0]) <= min(new["root"][1], old_root[1]))
            comparisons.append({"id": key, "old_iterations": old["iterations"], "new_iterations": new["iterations"],
                                "old_expansions": old["bracket_expansions"], "new_expansions": new["bracket_expansions"]})

        states, law_intervals = {}, {}
        for witness in menu["base_witnesses"]:
            key = witness["id"]
            base = lookup[key]
            state = exact_state(base["p"], base["values"], base["beta"], base["delta"], witness["threshold"])
            check(key + ":exact-old-value", state["value"] == Q(witness["value"]))
            check(key + ":exact-old-q", state["q"] == tuple(map(Q, witness["q"])))
            interval = vjp_enclosure(base["p"], base["values"], base["beta"], base["delta"], base["root"])
            check(key + ":law-gradient-enclosed", all(lo <= val <= hi for (lo, hi), val in zip(interval["gradient_p_tangent"], state["gradient_p_tangent"])))
            states[key], law_intervals[key] = state, interval["gradient_p_tangent"]

        middle_meta = {}
        for case in menu["middle_cases"]:
            answer = execute(case, "new-law-old-values")
            state = states[case["base"]]
            dp = tuple(pi - old for pi, old in zip(answer["p"], state["p"]))
            check(case["id"] + ":actual-law-step", dp == tuple(map(Q, case["dp"])) and sum(dp) == 0)
            law_bound = sum(scale(step, interval)[0] for step, interval in zip(dp, law_intervals[case["base"]]))
            check(case["id"] + ":global-law-support-bound", answer["value"][0] - state["value"] >= law_bound)
            middle_meta[case["id"]] = {"base": case["base"], "dp": dp, "law_bound_lower": law_bound}

        for case in menu["endpoint_cases"]:
            answer = execute(case, "new-law-new-values")
            middle = lookup[case["middle"]]
            meta = middle_meta[case["middle"]]
            old = states[meta["base"]]
            d = tuple(y - z for y, z in zip(answer["values"], old["y"]))
            check(case["id"] + ":actual-endpoint-changes", answer["p"] == middle["p"] and d == tuple(map(Q, case["d"])))
            _, variance = moments(answer["p"], d)
            gap = middle["inner_gap_upper"]
            root_error = sqrt_interval(2 * answer["beta"] * gap * variance, parameters["sqrt_bits"])
            linear = sum(q * dy for q, dy in zip(middle["feasible_q"], d))
            cost_change = Q(case["cost_change"])
            lower = meta["law_bound_lower"] + linear - root_error[1] - answer["beta"] * variance / 2 - cost_change
            actual = tuple(value - old["value"] - cost_change for value in answer["value"])
            check(case["id"] + ":finite-endpoint-bound", actual[0] >= lower)
            decision = "strict-improvement-accepted" if lower > 0 else "no-positive-bound"
            observed_sign = "positive" if actual[0] > 0 else "negative" if actual[1] < 0 else "unresolved"
            endpoints.append({"id": case["id"], "base": meta["base"], "middle": case["middle"],
                              "dp": meta["dp"], "d": d, "cost_change": cost_change,
                              "law_bound_lower": meta["law_bound_lower"], "qhat": middle["feasible_q"],
                              "qhat_true_gap_upper": gap, "inner_error_sqrt": root_error,
                              "linear_value_term": linear, "variance": variance,
                              "improvement_bound_lower": lower, "actual_improvement_interval": actual,
                              "decision": decision, "observed_sign": observed_sign})
        check("expected-started-solves", work["started"] == menu["expected_solver_calls"])
        check("expected-completed-solves", work["completed"] == menu["expected_solver_calls"])
        check("expected-endpoint-cases", len(endpoints) == menu["expected_endpoint_cases"])
        science_complete = True
    except BaseException as error:
        errors.append(error_record("primary", error))
    finally:
        for path, expected in tracked.items():
            try:
                checks.append({"name": "final-pin:" + path, "passed": pin(Path(path).read_bytes()) == expected})
            except BaseException as error:
                errors.append(error_record("final_identity:" + path, error))

    passed = science_complete and not errors and all(item["passed"] for item in checks)
    result = {"schema": "ndu.r372.endpoint-law-actual.v1", "passed": passed, "complete": passed,
              "science_complete": science_complete, "work": work, "checks": checks, "errors": errors,
              "rows": rows, "endpoint_rows": endpoints, "source_inputs": tracked,
              "iterations_comparison": locals().get("comparisons", []),
              "elapsed_seconds": time.monotonic() - began, "new_native_calls": 0,
              "new_model_training_calls": 0, "normal_provider_qualification": False,
              "scope": "authored finite-law endpoint changes, not actual neural parameter updates"}
    result_pin = None
    try:
        if not output_ready:
            raise OSError("output directory unavailable")
        result_pin = save(output / "RESULT.json", result, 4194304)
    except BaseException as error:
        errors.append(error_record("final_result_write_or_readback", error))
        passed = False
        result.update({"passed": False, "complete": False, "errors": errors})
        if output_ready:
            try:
                save(output / "FINAL_FAILURE.json", result, 4194304)
            except BaseException as fallback:
                errors.append(error_record("fallback_artifact", fallback))
    summary = {"passed": passed, "work": work, "checks": len(checks), "errors": errors,
               "endpoint_rows": len(endpoints), "result": result_pin}
    try:
        print(json.dumps(encode(summary), ensure_ascii=False, sort_keys=True), flush=True)
    except BaseException:
        return 1
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
