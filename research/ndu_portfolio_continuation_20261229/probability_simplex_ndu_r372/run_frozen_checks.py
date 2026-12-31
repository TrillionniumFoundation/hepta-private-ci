"""One fixed exact-arithmetic menu; preserve every result and any failure."""
import argparse
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback
import types


def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def serial(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {key: serial(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [serial(item) for item in value]
    return value


def write_new(path, value):
    data = (json.dumps(serial(value), indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    if path.read_bytes() != data:
        raise RuntimeError("output full readback")
    return pin(data)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.monotonic_ns()
    args.output.mkdir(mode=0o700)
    record = {"schema": "ndu.r372.probability-simplex-exact-actual.v1",
              "complete": False, "passed": False, "solver_calls": 0,
              "native_calls": 0, "model_calls": 0, "training_calls": 0,
              "provider": "local Python exact rational arithmetic", "python": sys.version,
              "inputs": [], "results": [], "checks": [], "errors": []}
    blobs = {}

    def check(name, condition, **details):
        record["checks"].append({"name": name, "passed": bool(condition), **details})
        if not condition:
            raise AssertionError(name)

    try:
        if not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode and not sys.flags.optimize):
            raise RuntimeError("Python -I -S -B required")
        freeze_raw = args.freeze.read_bytes()
        freeze = json.loads(freeze_raw)
        record["freeze"] = pin(freeze_raw)
        for row in freeze["files"]:
            path = args.freeze.parent / row["filename"]
            data = path.read_bytes()
            check("input-pin:" + row["filename"], pin(data) == {"bytes": row["bytes"], "sha256": row["sha256"]})
            record["inputs"].append({"path": str(path), **pin(data)})
            blobs[row["filename"]] = data
        module = types.ModuleType("frozen_probability_interval")
        exec(compile(blobs["probability_interval.py"], "frozen_probability_interval.py", "exec"), module.__dict__)
        menu = json.loads(blobs["MENU.json"])
        results = {}
        for case in menu["cases"]:
            result = module.solve(case["p"], case["values"], case["beta"], case["delta"],
                                  **menu["solver_parameters"])
            result["id"] = case["id"]
            record["results"].append(result)
            record["solver_calls"] += 1
            results[case["id"]] = result
            lower, upper = result["value"]
            check("value-width:" + case["id"], 0 <= upper - lower <= F(menu["maximum_value_width"]),
                  width=upper-lower)
            check("mean-range:" + case["id"], min(result["values"]) <= lower <= upper <= result["mean"])
            check("feasible-inner:" + case["id"], sum(result["feasible_q"]) == 1
                  and all(qi >= 0 for qi in result["feasible_q"])
                  and result["chi_square"] <= result["beta"] ** 2 * result["delta"])
        check("frozen-menu-count", record["solver_calls"] == menu["expected_solver_calls"])
        for witness in menu["exact_witnesses"]:
            result = results[witness["id"]]
            verified = module.exact_kkt(result["p"], result["values"], result["beta"], result["delta"],
                                        witness["threshold"], witness["q"])
            expected = F(witness["value"])
            check("exact-independent-KKT:" + witness["id"], verified["value"] == expected,
                  witness=verified)
            check("exact-optimum-enclosed:" + witness["id"], result["value"][0] <= expected <= result["value"][1]
                  and all(lo <= qi <= hi for (lo, hi), qi in zip(result["q_bounds"], verified["q"])))
        for name, value in menu["exact_degenerate_values"].items():
            check("degenerate-exact:" + name, results[name]["value"] == (F(value), F(value)))
        check("original-counterexample", results["old_counter_low"]["original_value"][0]
              > results["old_counter_high"]["original_value"][1])
        check("extension-face-equality", results["old_counter_low"]["feasible_q"] == (F(0),F(1))
              == results["old_counter_high"]["feasible_q"]
              and results["old_counter_low"]["value"] == results["old_counter_high"]["value"])
        check("new-target-strictly-different", results["active_face"]["value"][0]
              > results["active_face"]["original_value"][1])
        check("original-equality-flags", results["interior"]["original_optimizer_nonnegative"]
              and results["exact_boundary"]["original_optimizer_nonnegative"]
              and results["globally_monotone"]["original_optimizer_nonnegative"]
              and not results["active_face"]["original_optimizer_nonnegative"])
        check("boundary-not-invented", 0 in results["exact_boundary"]["unresolved_support"]
              or 0 in results["exact_boundary"]["guaranteed_zero"])
        base, translated = results["three_atoms"], results["three_translated"]
        check("translation-exact-enclosures", translated["value"] == tuple(v+1024 for v in base["value"])
              and translated["feasible_q"] == base["feasible_q"])
        permuted = results["three_permuted"]
        check("permutation-exact-enclosures", permuted["value"] == base["value"]
              and permuted["feasible_q"] == tuple(base["feasible_q"][i] for i in (2,0,1)))
        check("strict-monotonic-example", results["three_up"]["value"][0] > base["value"][1])
        check("strict-concavity-example", results["three_mid"]["value"][0]
              > (base["value"][1]+results["three_up"]["value"][1])/2)
        for item in menu["finite_updates"]:
            start, after = results[item["base"]], results[item["id"]]
            d = tuple(F(value) for value in item["d"])
            _, variance = module.moments(start["p"], d)
            exact_q = tuple(F(qi) for qi in item["q"])
            exact_value = F(item["value"])
            lower_gain = sum((qi*di for qi,di in zip(exact_q,d)),F(0))-start["beta"]*variance/2
            check("D5:"+item["id"], after["value"][0] >= exact_value+lower_gain,
                  guaranteed_gain=lower_gain, observed_interval=(after["value"][0]-exact_value,
                                                                after["value"][1]-exact_value))
            error = module.sqrt_interval(2*start["beta"]*start["inner_gap_upper"]*variance,
                                         menu["solver_parameters"]["sqrt_bits"])[1]
            approximate_gain = sum((qi*di for qi,di in zip(start["feasible_q"],d)),F(0)) \
                               -error-start["beta"]*variance/2
            check("D6a:"+item["id"], after["value"][0] >= start["value"][1]+approximate_gain,
                  inner_gap_upper=start["inner_gap_upper"], guaranteed_gain=approximate_gain)
        step = F(menu["probability_step"])
        central_value = F(2,9)
        left_upper = (central_value-results["p_minus"]["value"][0])/step
        right_lower = (results["p_plus"]["value"][0]-central_value)/step
        check("law-credit-16-over-9", left_upper < F(16,9) < right_lower,
              derivative=F(16,9), left_secant_upper=left_upper, right_secant_lower=right_lower)
        check("law-credit-nonzero", results["p_plus"]["value"][0] > central_value)
        check("joint-diversification", results["anti_half"]["value"] == (F(1,2),F(1,2))
              and results["anti_zero"]["value"][1] < F(1,2)
              and results["anti_one"]["value"][1] < F(1,2))
        check("same-marginals-different-joint", results["positive_half"]["value"][1]
              < results["anti_half"]["value"][0]
              and results["positive_zero"]["value"] == results["positive_half"]["value"]
              == results["positive_one"]["value"])
        record.update(complete=True, passed=True)
    except BaseException as error:
        record["errors"].append({"type":type(error).__name__,"message":str(error),
                                 "traceback":traceback.format_exc()})
    for row in record["inputs"]:
        if pin(Path(row["path"]).read_bytes()) != {"bytes":row["bytes"],"sha256":row["sha256"]}:
            record.update(complete=False,passed=False)
            record["errors"].append({"type":"SourceChanged","path":row["path"]})
    record["elapsed_seconds"] = (time.monotonic_ns()-started)/1e9
    receipt = write_new(args.output/"RESULT.json",record)
    print(json.dumps({"complete":record["complete"],"passed":record["passed"],
                      "solver_calls":record["solver_calls"],"checks":len(record["checks"]),
                      "failed_checks":sum(not row["passed"] for row in record["checks"]),
                      "elapsed_seconds":record["elapsed_seconds"],"result":receipt},sort_keys=True))
    if not record["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
