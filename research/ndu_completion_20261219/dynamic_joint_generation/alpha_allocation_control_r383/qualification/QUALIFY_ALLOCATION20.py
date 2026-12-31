"""One fixed qualification of the declared exact allocation law and cover."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
from fractions import Fraction as Q

ROOT = Path(__file__).resolve().parent
PINS = {
    "allocation_control.py": {"bytes": 12003, "sha256": "a459bc2531565e78e766784dd411d394f81e1e879226e3dcb28439ced4c44373"},
    "FIXED_MENU.json": {"bytes": 67488, "sha256": "ec0bf6703f7aafea44f29a44611d0cf86cf7c30a0049b4382c6fa6b167586df2"},
    "INDEPENDENT_ORACLE.py": {"bytes": 3240, "sha256": "1469f5e47847b66c1d6a935bcf375425205c2ddfe1b377b90faf9a1bc514239f"},
}
REPORT = {"schema": "hepta.r383.allocation.fixed20.actual.v1", "status": "STARTED",
          "rows": [], "checks": 0, "first_error": None, "candidate_calls": 0,
          "candidate_imports": 0, "reference_imports": 0, "direct_product_calls": 0,
          "risk_calls": 0, "H_calls": 0, "model_calls": 0, "provider_calls": 0,
          "parameter_writes": 0, "production_numeric_bridge_established": False}
BEGUN = time.monotonic()

def check(value, message):
    REPORT["checks"] += 1
    if not value:
        raise AssertionError(message)

def encode(value):
    if type(value) is Q:
        return {"n": str(value.numerator), "d": str(value.denominator)}
    if type(value) in (tuple, list):
        return [encode(v) for v in value]
    if type(value) is dict:
        return {k: encode(v) for k, v in value.items()}
    return value

def decode(value):
    if type(value) is dict:
        if set(value) == {"n", "d"}:
            return Q(int(value["n"]), int(value["d"]))
        return {k: decode(v) for k, v in value.items()}
    if type(value) is list:
        return tuple(decode(v) for v in value)
    return value

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def source_snapshot():
    result = {}
    for name, expected in PINS.items():
        path = ROOT / name
        check(path.is_file() and not path.is_symlink(), "regular source " + name)
        raw = path.read_bytes()
        check(pin(raw) == expected, "complete source pin " + name)
        result[name] = pin(raw)
    return result

def load_module(name, filename):
    spec = importlib.util.spec_from_file_location(name, ROOT / filename)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module

def expected_projection(result, journal, expected):
    special = {"journal_status", "note", "leaf_radii", "leaf_uppers", "leaf_resolved"}
    for key, value in expected.items():
        if key not in special:
            check(encode(result[key]) == value, "exact expected result " + key)
    check(journal["status"] == expected["journal_status"], "expected journal status")
    for key, field in (("leaf_radii", "radius"), ("leaf_uppers", "upper"),
                       ("leaf_resolved", "resolved_at_tolerance")):
        if key in expected:
            check(encode([r[field] for r in result["leaves"]]) == expected[key],
                  "exact leaf projection " + key)

def normal_relations(case, args, result, journal, oracle):
    check(result["binding"] == args["target_binding"], "complete binding retained")
    if "result" in journal:
        check(result == journal["result"], "caller result retained")
    if case["function"] == "mask_law":
        check(result["state"] == args["state"], "exact state retained")
        if result["status"] == "DIRECT_STOP_REQUIRED":
            check(result["continue_evaluations"] == 0
                  and "probabilities" not in result and "value" not in result,
                  "forced STOP does not fabricate a law or value")
            return
        check(result["allocation"] == (args["x"], 1-args["x"])
              and result["fixed_full_mask_index"] == ((0,0),(1,0),(0,1),(1,1))
              and result["coefficient_order"] == ("constant","linear","quadratic"),
              "original allocation and mask/coefficient order")
        REPORT["direct_product_calls"] += 1
        direct = oracle.direct_mask_product(args["weights"], args["rates"], args["state"], args["x"])
        for result_key, direct_key in (("raw_probabilities","raw"), ("normalizer","normalizer"),
                                       ("legal_masks","masks"), ("probabilities","probabilities")):
            check(result[result_key] == direct[direct_key], "independent product " + result_key)
        check(sum(result["raw_probabilities"]) == sum(result["probabilities"]) == 1
              and min(result["raw_probabilities"]) >= 0, "exact positive unit mass")
    else:
        check(result["witness_scope"] == args["witness_scope"], "witness scope")
        check(len(result["leaves"]) == len(args["leaves"]), "complete leaf count")
        for actual, original in zip(result["leaves"], args["leaves"]):
            check({k: actual[k] for k in ("id","left","right","anchor_id")} == original,
                  "full original leaf retained")
        short = case["id"].split("_")[0]
        for anchor in args["samples"]:
            truth = oracle.declared_cover_value(short, anchor["x"])
            check(anchor["band"][0] <= truth <= anchor["band"][1], "external anchor truth")
        full_sup = max(oracle.declared_cover_value(short, Q(0)),
                       oracle.declared_cover_value(short, Q(1)))
        if args["stop_band"] is not None:
            stop = oracle.declared_stop_value(short)
            check(args["stop_band"][0] <= stop <= args["stop_band"][1], "external STOP truth")
            full_sup = max(full_sup, stop)
        check(result["upper"] >= full_sup, "full known function supremum covered")
        if result["lower"] is not None:
            if result["chosen_kind"] == "STOP":
                chosen_truth = oracle.declared_stop_value(short)
            else:
                ident = result["chosen_anchor_id"]
                check(ident in args["eligible_ids"], "eligible lower witness")
                anchor = next(r for r in args["samples"] if r["id"] == ident)
                chosen_truth = oracle.declared_cover_value(short, anchor["x"])
            check(result["lower"] <= chosen_truth, "selected witness lower valid")
        else:
            check(not args["eligible_ids"] and args["stop_band"] is None
                  and result["gap"] is None, "unknown lower stays unknown")

def refusal_relations(journal, expected, error):
    check(type(error).__name__ == expected["error_type"]
          and str(error) == expected["error_message"], "exact expected refusal")
    check(journal["first_error"] == {"type": type(error).__name__, "message": str(error)}
          and journal["status"] == expected["journal_status"], "first failure retained")
    if "retained_anchor_ids" in expected:
        check(list(journal.get("anchors", {})) == expected["retained_anchor_ids"],
              "completed anchor prefix")
    if "retained_leaf_ids" in expected:
        check([r["id"] for r in journal.get("leaves", [])] == expected["retained_leaf_ids"],
              "completed leaf prefix")
    for key in ("anchors_completed", "current_anchor_index"):
        if key in expected:
            check(journal[key] == expected[key], "exact failed anchor position " + key)

def budget_signal(signum, frame):
    raise TimeoutError("fixed qualification resource signal " + str(signum))

def main():
    if len(sys.argv) != 3:
        raise RuntimeError("exact qualifier source hash and bytes required")
    if pin(Path(__file__).read_bytes()) != {"bytes": int(sys.argv[2]), "sha256": sys.argv[1]}:
        raise RuntimeError("qualifier source changed")
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU, (25, 30))
    resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1048576, 1048576))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    signal.signal(signal.SIGALRM, budget_signal)
    signal.signal(signal.SIGXCPU, budget_signal)
    signal.alarm(40)
    try:
        REPORT["source_before"] = source_snapshot()
        menu = json.loads((ROOT / "FIXED_MENU.json").read_text())
        check(menu["counts"] == {"mask_normal":7,"cover_normal":5,"refusals":8,"total":20},
              "unchanged fixed20 menu")
        REPORT["candidate_imports"] += 1
        candidate = load_module("qualified_allocation_control", "allocation_control.py")
        REPORT["reference_imports"] += 1
        oracle = load_module("independent_allocation_reference", "INDEPENDENT_ORACLE.py")
        for kind, cases in (("normal", menu["positive_cases"]), ("refusal", menu["refusal_cases"])):
            for case in cases:
                args = decode(case["arguments"])
                row = {"id":case["id"], "function":case["function"], "kind":kind,
                       "arguments":case["arguments"], "expected":case["expected"],
                       "status":"STARTED", "journal":{}}
                REPORT["rows"].append(row)
                check(encode(args) == case["arguments"], "input decoding preserves exact types and values")
                REPORT["candidate_calls"] += 1
                if kind == "normal":
                    result = getattr(candidate, case["function"])(**args, journal=row["journal"])
                    row["result"] = result
                    expected_projection(result, row["journal"], case["expected"])
                    normal_relations(case, args, result, row["journal"], oracle)
                else:
                    try:
                        row["unexpected_result"] = getattr(candidate, case["function"])(**args, journal=row["journal"])
                    except candidate.AllocationRefusal as error:
                        row["error"] = {"type":type(error).__name__, "message":str(error)}
                        refusal_relations(row["journal"], case["expected"], error)
                    else:
                        raise AssertionError("declared refusal unexpectedly accepted")
                check(encode(args) == case["arguments"], "all input objects unchanged")
                check(all(row["journal"][k] == v for k,v in menu["mandatory_each_case"].items()),
                      "no hidden risk H model provider or parameter work")
                row["status"] = "PASS"
        check(REPORT["candidate_calls"] == len(REPORT["rows"]) == 20
              and REPORT["direct_product_calls"] == 5, "complete fixed menu accounting")
        relation = menu["independent_reference_contract"]
        hole = decode(relation["hole_counterexample"])
        hole_value = oracle.declared_cover_value("N3", hole["missing_x"])
        check(hole_value == hole["missing_value"] > hole["bad_upper"], "hole is a genuine underbound")
        removed = decode(relation["removed_ineligible_leaf_counterexample"])
        removed_value = oracle.declared_cover_value("C1", removed["possible_legal_x"])
        check(removed_value == removed["value"] > removed["bad_upper"],
              "removing unknown upper leaf gives a genuine underbound")
        REPORT["counterexamples"] = {"hole":hole, "removed_ineligible_leaf":removed}
        REPORT["status"] = "PASS_DECLARED_REAL_TARGET_ONLY"
    except BaseException as error:
        REPORT["status"] = "FAILED"
        REPORT["first_error"] = {"type":type(error).__name__, "message":str(error)}
    finally:
        signal.alarm(0)
        try:
            REPORT["source_after"] = source_snapshot()
            check(REPORT.get("source_before") == REPORT["source_after"], "unchanged source bytes")
        except BaseException as error:
            REPORT["status"] = "FAILED"
            REPORT["source_error"] = {"type":type(error).__name__, "message":str(error)}
        REPORT["wall_seconds"] = time.monotonic()-BEGUN
        REPORT["resources"] = {"cpu_soft_seconds":25,"cpu_hard_seconds":30,
              "address_space_bytes":268435456,"per_file_bytes":1048576,"nofile":64,
              "allowed_cpu":sorted(os.sched_getaffinity(0)),"alarm_seconds":40}
        print(json.dumps(encode(REPORT), sort_keys=True, separators=(",",":"), allow_nan=False))
    return 0 if REPORT["status"] == "PASS_DECLARED_REAL_TARGET_ONLY" else 1

if __name__ == "__main__":
    raise SystemExit(main())
