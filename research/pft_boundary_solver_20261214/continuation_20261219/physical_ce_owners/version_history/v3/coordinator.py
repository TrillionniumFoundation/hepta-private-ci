"""Issue one adaptive alpha at a time; only two bound remote receipts advance it."""

import argparse
from decimal import Decimal, localcontext
import json
import math
from pathlib import Path
import time

from wire import HERE, canonical, digest, freeze, pin, read_json, regular_bytes, request_value, require, write_new

SUM_FIELDS = ("ce_value_sum", "ce_derivative_sum", "ce_curvature_sum", "protection_half_squared_sum",
              "protection_derivative_sum", "protection_curvature_sum")


def same_or_new(path, raw):
    if path.exists():
        require(regular_bytes(path, max(len(raw), 1048576)) == raw, "existing immutable record differs")
    else:
        write_new(path, raw)


def aggregate(responses, core):
    require(len(responses) == 2 and {r["owner"] for r in responses} == {0, 1}, "two distinct owners required")
    responses = sorted(responses, key=lambda r: r["owner"])
    require(responses[0]["alpha_hex"] == responses[1]["alpha_hex"], "owners evaluated different alphas")
    alpha = float.fromhex(responses[0]["alpha_hex"])
    local = [r["sums"] for r in responses]
    for response in responses:
        owner, values = response["owner"], response["sums"]
        require(values["training_rows"] == len(range(owner, core["training_rows"], 2))
                and values["protection_rows"] == len(range(owner, core["protection_rows"], 2)), "row counts mismatch")
        require(set(values) == set(SUM_FIELDS) | {"training_rows", "protection_rows"}, "scalar sum fields")
        require(all(type(values[k]) in (int, float) and math.isfinite(values[k]) for k in SUM_FIELDS),
                "nonfinite scalar sum")
        require(values["ce_curvature_sum"] >= 0 and values["protection_curvature_sum"] >= 0,
                "negative curvature")
        require(math.isclose(response["invariants"]["direction_squared"], core["direction_squared"],
                             rel_tol=1e-13, abs_tol=0), "direction norm mismatch")
        require(response["invariants"]["protection_direction_squared"] == values["protection_curvature_sum"],
                "protection curvature identity")
    beta, ridge, norm = core["beta"], core["ridge"], core["direction_squared"]
    n, m = core["training_rows"], core["protection_rows"]
    value = (math.fsum(x["ce_value_sum"] for x in local) / n
             + beta * math.fsum(x["protection_half_squared_sum"] for x in local) / m
             + 0.5 * ridge * alpha * alpha * norm)
    derivative = (math.fsum(x["ce_derivative_sum"] for x in local) / n
                  + beta * math.fsum(x["protection_derivative_sum"] for x in local) / m
                  + ridge * alpha * norm)
    lower = ridge * norm + beta * math.fsum(x["protection_curvature_sum"] for x in local) / m
    curvature = math.fsum(x["ce_curvature_sum"] for x in local) / n + lower
    require(all(math.isfinite(x) for x in (value, derivative, lower, curvature)), "nonfinite aggregate")
    require(norm == 0 or lower > 0, "positive ray curvature required")
    return {"alpha_hex": alpha.hex(), "value": value, "derivative": derivative,
            "curvature": curvature, "curvature_lower": lower}


def gap(alpha, derivative, curvature):
    if derivative == 0:
        return 0.0
    distance = alpha if derivative > 0 else 1.0 - alpha
    if distance == 0:
        return 0.0
    require(curvature > 0, "positive gap curvature required")
    with localcontext() as context:
        context.prec = 60
        g, mu = Decimal.from_float(abs(derivative)), Decimal.from_float(curvature)
        step = min(Decimal.from_float(distance), g / mu)
        value = float(g * step - mu * step * step / 2)
    require(math.isfinite(value) and value >= 0, "invalid gap diagnostic")
    return value


def next_step(history, core):
    """Reconstruct the observed prefix; no alpha solution is accepted as input."""
    def finish(event, reason, converged, lo, hi):
        a = float.fromhex(event["alpha_hex"])
        bound = 0.0 if core["direction_squared"] == 0 else gap(a, event["derivative"], event["curvature_lower"])
        return {"complete": True, "alpha": a, "value": event["value"], "derivative": event["derivative"],
                "gap_upper_diagnostic": bound, "termination": reason, "numerical_converged": converged,
                "bracket": [lo, hi], "evaluations": len(history)}
    if not history:
        return {"complete": False, "alpha": 0.0}
    require(history[0]["alpha_hex"] == float(0).hex(), "first request must be zero")
    if core["direction_squared"] == 0:
        require(len(history) == 1, "records after constant-ray termination")
        return finish(history[0], "constant_ray", True, 0, 1)
    if history[0]["derivative"] >= 0:
        require(len(history) == 1, "records after lower-endpoint termination")
        return finish(history[0], "lower_endpoint_kkt", True, 0, 0)
    if len(history) == 1:
        return {"complete": False, "alpha": 1.0}
    require(history[1]["alpha_hex"] == float(1).hex(), "second request must be one")
    if history[1]["derivative"] <= 0:
        require(len(history) == 2, "records after upper-endpoint termination")
        return finish(history[1], "upper_endpoint_kkt", True, 1, 1)
    lo, hi, low, high = 0.0, 1.0, history[0], history[1]
    for index, event in enumerate(history[2:], 1):
        require(event["alpha_hex"] == (0.5 * lo + 0.5 * hi).hex(), "alpha not derived from prior owner signs")
        alpha = float.fromhex(event["alpha_hex"])
        if gap(alpha, event["derivative"], event["curvature_lower"]) <= core["gap_tolerance"]:
            require(index + 2 == len(history), "records after gap termination")
            return finish(event, "gap_tolerance", True, lo, hi)
        if event["derivative"] < 0:
            lo, low = alpha, event
        else:
            hi, high = alpha, event
    if len(history) - 2 >= core["max_iterations"]:
        return finish(history[-1], "iteration_limit", False, lo, hi)
    midpoint = 0.5 * lo + 0.5 * hi
    if midpoint in (lo, hi):
        return finish(min((low, high), key=lambda x: x["value"]), "floating_point_stagnation", False, lo, hi)
    return {"complete": False, "alpha": midpoint}


def make_request(run, problem, round_index, alpha):
    value = {"schema": "pft.physical-ce.request.v1", "run_id": run["run_id"], "round": round_index,
             "alpha_hex": float(alpha).hex(), "problem_sha256": run["problem_sha256"],
             "context_sha256": problem["context_sha256"],
             "source_freeze_sha256": problem["context"]["source_freeze_sha256"], "packets": problem["packets"]}
    request_value(canonical(value))
    return value


def validate_response(response, request_raw, problem, owner):
    request = request_value(request_raw)
    require(response["schema"] == "pft.physical-ce.response.v1" and response["owner"] == owner, "response identity")
    for key in ("run_id", "round", "alpha_hex", "problem_sha256", "context_sha256"):
        require(response[key] == request[key], "stale or mismatched response: " + key)
    require(response["request_sha256"] == digest(request_raw)
            and response["packet_sha256"] == problem["packets"][str(owner)]["sha256"], "response byte binding")
    require(response["executed_source_sha256"] == problem["context"]["executed_source_sha256"],
            "response source mismatch")
    require(response["final_data_loaded"] is False, "unexpected data scope")
    pin(response["runtime"]["node_identity_sha256"])


def validate_transport(receipt, evidence, request_raw, response_raw, origin, owner):
    require(receipt["schema"] == "pft.physical-ce.transport.v1" and receipt["owner"] == owner
            and receipt["origin"] == origin, "transport origin mismatch")
    require(receipt["execution_state"] == "succeeded" and receipt["unknown_replayed"] is False,
            "transport has no successful original execution")
    require(isinstance(receipt["execution_id"], str) and bool(receipt["execution_id"]), "execution ID absent")
    require(receipt["request_sha256"] == digest(request_raw)
            and receipt["response_sha256"] == digest(response_raw), "transport content mismatch")
    require(set(evidence) == {"request_call", "status_result", "read_result"}
            and all(isinstance(x, dict) and bool(x) for x in evidence.values()), "raw tool evidence absent")
    require(receipt["evidence_sha256"] == digest(canonical(evidence)), "transport evidence changed")
    require(receipt["application_input_bytes"] == len(canonical(evidence["request_call"]))
            and receipt["application_response_bytes"] == len(response_raw), "application-byte count mismatch")
    require(type(receipt["roundtrip_wall_seconds"]) in (int, float)
            and math.isfinite(receipt["roundtrip_wall_seconds"]) and receipt["roundtrip_wall_seconds"] >= 0,
            "invalid observed roundtrip")


def advance(root, run, problem):
    core, history, receipts, costs = problem["context"], [], [], []
    runtimes, invariants = {}, {}
    for index in range(core["max_iterations"] + 3):
        decision = next_step(history, core)
        if decision["complete"]:
            require(len({v["node_identity_sha256"] for v in runtimes.values()}) == 2, "two distinct observed nodes required")
            result = {"schema": "pft.physical-ce.result.v1", "run": run, "problem": problem,
                "solution": decision, "aggregates": history, "transports": receipts,
                "worker_runtimes": runtimes, "no_known_alpha_input": True,
                "controller_prefix_reconstruction_is_not_new_owner_work": True,
                "fresh_holdout_claim": False, "preservation_claim": False, "model_installation": False,
                "distributed_speedup_claim": False, "global_gap_claim": False,
                "transport_authority": "operator must independently verify retained runtime/vendor receipt semantics",
                "cost": {"elapsed_wall_seconds": time.time() - run["started_unix_seconds"],
                         "application_request_bytes": sum(r["application_input_bytes"] for r in receipts),
                         "application_response_bytes": sum(r["application_response_bytes"] for r in receipts),
                         "submitted_colab_source_bytes": sum(r["submitted_source_bytes"] for r in receipts
                                                             if r["origin"].startswith("colab:")),
                         "sum_worker_wall_seconds": sum(c["wall_seconds"] for c in costs),
                         "sum_worker_cpu_seconds": sum(c["cpu_seconds"] for c in costs),
                         "owner_evaluations": len(costs),
                         "scope": "observed round traffic; preparation and initial staging are separate receipts; not TCP bytes"}}
            same_or_new(root / "RESULT.json", canonical(result))
            return result
        request_raw = canonical(make_request(run, problem, index, decision["alpha"]))
        same_or_new(root / ("round_%03d_request.json" % index), request_raw)
        replies = []
        for owner in (0, 1):
            prefix = root / ("round_%03d_owner_%d" % (index, owner))
            response_path = Path(str(prefix) + "_response.json")
            if not response_path.exists():
                return {"complete": False, "round": index, "alpha_hex": decision["alpha"].hex(),
                        "request_sha256": digest(request_raw), "waiting_owner": owner}
            response_raw = regular_bytes(response_path, 16384)
            response = json.loads(response_raw)
            validate_response(response, request_raw, problem, owner)
            receipt = read_json(Path(str(prefix) + "_transport.json"))
            evidence = read_json(Path(str(prefix) + "_evidence.json"), 4194304)
            validate_transport(receipt, evidence, request_raw, response_raw, run["owners"][str(owner)], owner)
            require(receipt["submitted_source_sha256"] == response["launch_source_sha256"]
                    and receipt["submitted_source_bytes"] == response["launch_source_bytes"], "launch source mismatch")
            if owner in runtimes:
                require(runtimes[owner] == response["runtime"] and invariants[owner] == response["invariants"],
                        "owner environment or fixed data invariants changed")
            runtimes[owner], invariants[owner] = response["runtime"], response["invariants"]
            replies.append(response)
            receipts.append(receipt)
            costs.append(response["cost"])
        history.append(aggregate(replies, core))
    raise ValueError("internal round bound inconsistent")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("init", "step", "ingest"))
    for name in ("root", "source-freeze-sha256"):
        parser.add_argument("--" + name, required=True)
    for name in ("problem", "problem-sha256", "run-id", "owner0", "owner1", "response", "transport", "evidence"):
        parser.add_argument("--" + name)
    parser.add_argument("--round", type=int)
    parser.add_argument("--owner", type=int, choices=(0, 1))
    args = parser.parse_args()
    source = freeze(args.source_freeze_sha256)
    root = Path(args.root)
    require(root.is_absolute(), "absolute run directory required")
    if args.action == "init":
        raw = regular_bytes(args.problem, 1048576)
        require(digest(raw) == pin(args.problem_sha256), "problem identity mismatch")
        problem = json.loads(raw)
        require(problem["schema"] == "pft.physical-ce.problem.v1"
                and digest(canonical(problem["context"])) == problem["context_sha256"], "problem context identity")
        protocol = read_json(HERE / "PROTOCOL.json")
        core = problem["context"]
        profile = next(p for p in protocol["problems"].values() if p["id"] == core["profile"])
        require(all(core[k] == profile[k] for k in ("training_rows", "protection_rows", "classes")),
                "unregistered problem dimensions")
        require(core["features"] == protocol["training"]["dimensions"]["features"]
                and core["vocabulary"] == protocol["training"]["dimensions"]["vocabulary"]
                and all(core[k] == protocol[k] for k in ("beta", "rho", "gap_tolerance", "max_iterations", "alpha_domain")),
                "unregistered objective or solver")
        require(core["calibration_loaded"] is False and core["final_data_loaded"] is False,
                "unregistered data scope")
        require(core["source_freeze_sha256"] == args.source_freeze_sha256
                and core["executed_source_sha256"] == {k: source["files"][k] for k in ("wire.py", "owner_worker.py")},
                "problem source identity")
        require(core["source_training_sha256"] == protocol["training"]["sha256"], "problem TRAIN identity")
        require({args.owner0, args.owner1} in [set(pair) for pair in protocol["owner_pairs"]], "unregistered owner pair")
        root.mkdir(parents=True, exist_ok=False)
        run = {"run_id": args.run_id, "problem_sha256": digest(raw), "started_unix_seconds": time.time(),
               "owners": {"0": args.owner0, "1": args.owner1}}
        write_new(root / "RUN.json", canonical(run))
        write_new(root / "PROBLEM.json", raw)
    run, problem = read_json(root / "RUN.json"), read_json(root / "PROBLEM.json")
    require(digest(regular_bytes(root / "PROBLEM.json", 1048576)) == run["problem_sha256"]
            and problem["context"]["source_freeze_sha256"] == args.source_freeze_sha256, "run source/problem changed")
    if args.action == "ingest":
        request_raw = regular_bytes(root / ("round_%03d_request.json" % args.round), 32768)
        response_raw = regular_bytes(args.response, 16384)
        response, receipt, evidence = json.loads(response_raw), read_json(args.transport), read_json(args.evidence, 4194304)
        validate_response(response, request_raw, problem, args.owner)
        validate_transport(receipt, evidence, request_raw, response_raw, run["owners"][str(args.owner)], args.owner)
        require(receipt["submitted_source_sha256"] == response["launch_source_sha256"]
                and receipt["submitted_source_bytes"] == response["launch_source_bytes"], "launch source mismatch")
        prefix = root / ("round_%03d_owner_%d" % (args.round, args.owner))
        for suffix, raw in (("_evidence.json", canonical(evidence)), ("_transport.json", canonical(receipt)),
                            ("_response.json", response_raw)):
            same_or_new(Path(str(prefix) + suffix), raw)
    if (root / "RESULT.json").exists():
        result = read_json(root / "RESULT.json", 4194304)
    else:
        result = advance(root, run, problem)
    print(json.dumps({"complete": "solution" in result, "next": result if "solution" not in result else result["solution"]},
                     sort_keys=True))


if __name__ == "__main__":
    main()
