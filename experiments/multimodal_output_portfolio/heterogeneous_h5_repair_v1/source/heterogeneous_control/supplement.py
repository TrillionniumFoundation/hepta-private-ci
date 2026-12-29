"""Only the two failed H5 independent SLSQP comparisons; no AFW or FD entry."""
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import time
from .config import LIMITS as ORIGINAL_LIMITS, SLSQP_STARTS, TOLERANCE
from .evidence import Evidence, pinned_read
from .profile import Profile

PLAN = {**ORIGINAL_LIMITS, "profiles": 1, "seam_cases": 0, "all_cases": 2,
        "candidate_solves": 0, "candidate_auxiliary_evaluations": 0,
        "threshold_brent_attempts": 0, "fd_coordinates": 0,
        "slsqp_attempts": 2, "vertex_support_invocations": 2,
        "entry": "heterogeneous_control.supplement", "historical_result_rewritten": False}
INPUT_NAMES = ("RESULT.original.json", "H5.qualification.original.json",
               "H5.candidate.original.json", "H5.oracle.original.json")


def verify(freeze_path, expected, source_root):
    raw, freeze_observation = pinned_read(freeze_path, 32768)
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("new repair freeze pin mismatch")
    freeze = json.loads(raw)
    if (freeze["schema"] != "ndu.heterogeneous-oracle-repair-freeze.v1"
            or len(freeze["files"]) != 10 or len(freeze["inputs"]) != 4):
        raise ValueError("repair source/input inventory mismatch")
    observations, names, data = [], set(), {}
    for kind in ("files", "inputs"):
        for row in freeze[kind]:
            path = Path(row["path"])
            if path.is_absolute() or ".." in path.parts or str(path) in names:
                raise ValueError("invalid or duplicate fixed input path")
            names.add(str(path))
            root = source_root if kind == "files" else source_root.parent
            content, info = pinned_read(root/path, 131072)
            if len(content) != row["bytes"] or info["sha256"] != row["sha256"]:
                raise ValueError("fixed input pin mismatch: "+str(path))
            observations.append({"kind": kind, **info})
            if kind == "inputs":
                data[path.name] = json.loads(content)
    if set(data) != set(INPUT_NAMES):
        raise ValueError("fixed saved-data input names mismatch")
    return {"freeze": freeze_observation, "observations": observations}, data


def saved_binding(data):
    original = data["RESULT.original.json"]
    qualification = data["H5.qualification.original.json"]
    candidate = data["H5.candidate.original.json"]
    historical_oracle = data["H5.oracle.original.json"]
    if (original["complete"] is not True or original["passed"] is not False
            or original["cleanup_errors"] != [] or len(original["cases"]) != 9):
        raise ValueError("original failed qualification identity/shape mismatch")
    checks = [check for case in original["cases"] for check in case["checks"]]
    failed = [row["name"] for row in checks if not row["pass"]]
    if len(checks) != 242 or failed != ["slsqp_complete_0", "slsqp_complete_1"]:
        raise ValueError("original 240-pass/two-failure prefix mismatch")
    if (candidate["complete"] is not True or candidate["status"] != "ObservedGapAccepted"
            or not candidate["final_gate"]["accepted"]):
        raise ValueError("saved AFW acceptance missing; no fresh solve permitted")
    saved_profile = candidate["profile"]
    profile = Profile(tuple(saved_profile["alpha"]), tuple(saved_profile["price"]),
                      tuple(saved_profile["event_weights"]), saved_profile["dt"],
                      saved_profile["discount"], saved_profile["utility_curvature"],
                      saved_profile["risk_weight"])
    if json.loads(json.dumps(profile.binding())) != saved_profile:
        raise ValueError("saved H5 profile binding mismatch")
    if qualification["case"]["name"] != "H5_seams":
        raise ValueError("only original H5 is admitted")
    old_attempts = qualification["observations"]["slsqp"]
    if len(old_attempts) != 2:
        raise ValueError("two original H5 SLSQP attempts required")
    for i, attempt in enumerate(old_attempts):
        if (attempt["name"] != "slsqp_"+str(i) or attempt["complete"] is not False
                or attempt["first_error"]["message"] != "f(a) and f(b) must have different signs"
                or attempt["maximum_attempts"] != 384):
            raise ValueError("original Brent failure identity mismatch")
    for i, start in enumerate(SLSQP_STARTS):
        row = next((r for r in historical_oracle["rows"] if r["label"] == "slsqp_"+str(i)+":1"), None)
        if row is None or row["policy"] != start:
            raise ValueError("original first-evaluation policy differs from frozen start")
    baseline = next((r for r in historical_oracle["rows"] if r["label"] == "candidate_final"), None)
    if baseline is None or baseline["policy"] != candidate["final"]["policy"]:
        raise ValueError("saved candidate/reference final policy mismatch")
    return profile, candidate, {"original_complete": True, "original_passed": False,
        "original_checks": 242, "original_passes": 240, "original_failed_checks": failed,
        "old_attempts": old_attempts, "saved_candidate": candidate["final"],
        "saved_original_oracle_candidate": baseline,
        "saved_oracle_counts": historical_oracle["counts"], "starts": SLSQP_STARTS}


def run_start(index, oracle, candidate, evidence, reference):
    name = "H5_slsqp_repair_"+str(index)
    case = {"name": name, "complete": False, "checks": []}
    evidence.state["cases"].append(case)
    evidence.state["current_case"] = name
    item = {"case": case, "original_start_name": "slsqp_"+str(index),
            "initial_policy": copy.deepcopy(SLSQP_STARTS[index]), "attempt": None,
            "support": None, "saved_candidate_value": candidate["final"]["value"]}
    primary = None
    try:
        evidence.state["slsqp_attempts"] += 1
        answer = reference.slsqp(oracle, copy.deepcopy(SLSQP_STARTS[index]), name)
        item["attempt"] = answer
        evidence.check(case, "slsqp_complete_"+str(index), answer["complete"], answer["first_error"])
        if answer["complete"]:
            point = answer["final"]
            support = reference.vertex_support(point["gradient"])
            item["support"] = support
            gap = support["support"]-sum(a*b for grow, qrow in zip(point["gradient"], point["policy"])
                                         for a, b in zip(grow, qrow))
            difference = candidate["final"]["value"]-point["value"]
            item["independent_full_gap"], item["candidate_value_difference"] = gap, difference
            evidence.check(case, "slsqp_status_"+str(index), answer["optimizer_success"], answer["message"])
            evidence.check(case, "slsqp_feasible_"+str(index),
                           min(answer["minimum_slack"], answer["minimum_coordinate"])
                           >= -TOLERANCE["slsqp_feasibility"],
                           [answer["minimum_slack"], answer["minimum_coordinate"]])
            evidence.check(case, "slsqp_full_gap_"+str(index),
                           -TOLERANCE["slsqp_feasibility"] <= gap <= TOLERANCE["slsqp_gap"], gap)
            evidence.check(case, "slsqp_value_"+str(index), abs(difference) <= TOLERANCE["slsqp_value"], difference)
        case["complete"] = True
    except BaseException as error:
        primary = error
        evidence.error(error, name)
        raise
    finally:
        case["oracle_counts_after"] = dict(oracle.counts)
        try:
            evidence.write("H5.slsqp"+str(index)+".json", item)
        except BaseException as error:
            evidence.error(error, "save:"+name, cleanup=primary is not None)
            if primary is None:
                raise


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--source-freeze", required=True)
    parser.add_argument("--freeze-sha256", required=True)
    arguments = parser.parse_args()
    started = time.monotonic()
    deadline = started+PLAN["scientific_seconds"]
    evidence = Evidence(arguments.output, PLAN)
    evidence.state.update(schema="ndu.heterogeneous-H5-oracle-repair.actual.v1", slsqp_attempts=0,
                          candidate_solves=0, finite_difference_coordinates=0, threshold_solves=0,
                          original_qualification_passed=False, original_result_unchanged=True)
    source_root = Path(__file__).resolve().parents[1]
    oracle = None
    try:
        evidence.write("INTENT.json", {"plan": PLAN, "tolerances": TOLERANCE,
                                       "arguments": vars(arguments), "fresh_entry": True})
        evidence.state["source_before"], data = verify(Path(arguments.source_freeze),
                                                       arguments.freeze_sha256, source_root)
        profile, candidate, binding = saved_binding(data)
        evidence.write("BINDING.json", binding)
        from . import reference
        import scipy
        import numpy
        evidence.state["dependencies"] = {"numpy": numpy.__version__, "scipy": scipy.__version__}
        oracle = reference.Oracle(profile, PLAN["oracle_evaluations_per_profile"], deadline)
        for i in range(2):
            run_start(i, oracle, candidate, evidence, reference)
        evidence.state["current_case"] = None
        evidence.state["complete"] = (len(evidence.state["cases"]) == 2
                                       and all(c["complete"] for c in evidence.state["cases"]))
    except BaseException as error:
        evidence.error(error, "entry")
    finally:
        if oracle is not None:
            evidence.state["oracle_counts"] = dict(oracle.counts)
            try:
                evidence.write("H5.oracle.json", {"counts": oracle.counts, "rows": oracle.rows,
                                                   "unfinished_query": oracle.current})
            except BaseException as error:
                evidence.error(error, "save:oracle", cleanup=evidence.state["first_error"] is not None)
        try:
            evidence.state["source_after"], _ = verify(Path(arguments.source_freeze),
                                                       arguments.freeze_sha256, source_root)
            if evidence.state.get("source_before") != evidence.state["source_after"]:
                raise ValueError("source/input physical identity changed across supplement")
        except BaseException as error:
            evidence.error(error, "source_after", cleanup=evidence.state["first_error"] is not None)
        evidence.state["wall_seconds"] = time.monotonic()-started
        evidence.state["all_checks_pass"] = all(c["pass"] for case in evidence.state["cases"] for c in case["checks"])
        evidence.state["passed"] = (evidence.state["complete"] and evidence.state["all_checks_pass"]
                                     and evidence.state["first_error"] is None and not evidence.state["cleanup_errors"])
        evidence.state["artifacts"] = list(evidence.files)
        evidence.state["output_io_before_result"] = {"requested_bytes": evidence.bytes_requested,
                                                     "actual_written_bytes": evidence.bytes_written}
        try:
            info = evidence.write("RESULT.json", evidence.state, final=True)
            print(json.dumps({"complete": evidence.state["complete"], "passed": evidence.state["passed"],
                              "result": info}, separators=(",", ":")), flush=True)
        except BaseException as error:
            evidence.state["passed"] = False
            evidence.error(error, "final_output", cleanup=True)
            print(json.dumps({"complete": False, "first_error": evidence.state["first_error"],
                              "cleanup_errors": evidence.state["cleanup_errors"]}, separators=(",", ":")), flush=True)
    return 0 if evidence.state["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
