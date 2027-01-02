"""Reproducible stages; each scientific consumer is a new Python process."""
import argparse
from pathlib import Path
import subprocess
import sys
import time

from io_common import digest, read_json, write_new

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT/"source/hepta-private-ci"
WORKER = ROOT/"phase_worker.py"


def invoke(run, name, command):
    logs = run/"process_logs"
    started = time.perf_counter()
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=False)
    logs.mkdir(parents=True, exist_ok=True)
    write_new(logs/(name+".stdout"), result.stdout)
    write_new(logs/(name+".stderr"), result.stderr)
    write_new(logs/(name+".json"), {
        "command": [str(x) for x in command], "returncode": result.returncode,
        "elapsed_seconds": time.perf_counter()-started,
        "stdout_sha256": digest(result.stdout), "stderr_sha256": digest(result.stderr),
    })
    if result.returncode:
        raise RuntimeError(name+" failed: "+result.stderr.decode(errors="replace"))


def worker(run, name, kind, receipt, **kwargs):
    command = [sys.executable, str(WORKER), kind, "--source-root", str(SOURCE),
               "--receipt", str(receipt)]
    for key, value in kwargs.items():
        option = "--"+key.replace("_", "-")
        if value is True:
            command.append(option)
        elif value is not None and value is not False:
            command.extend([option, str(value)])
    invoke(run, name, command)


def require_frozen(run):
    protocol = read_json(run/"PROTOCOL.json")
    for name, wanted in protocol["programs"].items():
        if digest((ROOT/name).read_bytes()) != wanted:
            raise ValueError("scientific source changed after freezing: "+name)
    module_root = SOURCE/"tools/hcsn/phase_type_stem_20270101"
    for name, wanted in protocol["upstream"].items():
        if digest((module_root/name).read_bytes()) != wanted:
            raise ValueError("upstream source changed after freezing: "+name)
    return protocol


def reconstruct(run, protocol, paths):
    shards = [read_json(path) for path in paths]
    if {x["node"] for x in shards} != {"A", "B"}:
        raise ValueError("one actual A shard and one actual B shard required")
    for key in ("teacher_model_id", "source_commit", "model_blob", "runtime_id", "protocol_sha256"):
        if len({x[key] for x in shards}) != 1:
            raise ValueError("query shard identity mismatch: "+key)
    if shards[0]["protocol_sha256"] != digest((run/"PROTOCOL.json").read_bytes()):
        raise ValueError("query shards use another frozen protocol")
    for shard in shards:
        if any(shard[key] != protocol[key] for key in ("source_commit", "model_blob")):
            raise ValueError("query shard is not from the frozen source")
        plan = protocol["observation_contract"]["node_queries"][shard["node"]]
        expected_rows = {(qid, sensor, elapsed, role) for qid, sensor, elapsed, role in plan}
        actual_rows = {(r["query_id"], r["sensor"], r["forecast_elapsed"], r["role"])
                       for r in shard["observations"]}
        if actual_rows != expected_rows or len(shard["observations"]) != len(plan):
            raise ValueError("query shard does not match its frozen node assignment")
    observations = [row for shard in shards for row in shard["observations"]]
    expected = {x[0] for rows in protocol["observation_contract"]["node_queries"].values() for x in rows}
    if len(observations) != len(expected) or {x["query_id"] for x in observations} != expected:
        raise ValueError("missing or duplicated observation identities")
    merged = {"teacher_model_id": shards[0]["teacher_model_id"], "observations": observations}
    write_new(run/"merged_boundaries.json", merged)
    inputs = {"schema": "hepta.phase4.five-forecast-observations.v1",
              "source_commit": protocol["source_commit"], "model_blob": protocol["model_blob"],
              "teacher_model_id": shards[0]["teacher_model_id"],
              "probability_error_budget": protocol["observation_contract"]["absolute_probability_error_budget"],
              "parameter_boxes": protocol["parameter_boxes"], "tau": protocol["observation_contract"]["tau"],
              "functional_tolerance": protocol["observation_contract"]["functional_tolerance"],
              "observations": [x for x in observations if x["role"] == "fit"]}
    write_new(run/"solver_inputs.json", inputs)
    invoke(run, "solve", [sys.executable, str(ROOT/"boundary_solver.py"),
                          "--observations", str(run/"solver_inputs.json"),
                          "--output", str(run/"solution.json")])
    worker(run, "materialize", "materialize", run/"materialization.json",
           solution=run/"solution.json", parent=run/"parent.json", output=run/"candidate.json")
    worker(run, "cold_boundary_verify_B", "verify", run/"cold_boundary_verification_B.json",
           protocol=run/"PROTOCOL.json", model=run/"candidate.json", parent=run/"parent.json",
           inputs=run/"merged_boundaries.json")
    require_boundary_gate(run, "B")


def require_boundary_gate(run, node):
    result = read_json(run/("cold_boundary_verification_"+node+".json"))
    required = ("weights_identity_matches_observed_teacher", "artifact_roundtrip_exact",
                "parent_bytes_unchanged", "candidate_bytes_unchanged",
                "old_parent_state_rejected", "boundary_gate")
    failed = [key for key in required if result[key] is not True]
    if failed:
        write_new(run/("NoUpdate_"+node+".json"), {"status": "NoUpdate", "failed_gates": failed})
        raise ValueError("cold boundary gate failed: "+", ".join(failed))


def evaluate(run, node):
    folder = run/("node_"+node)
    folder.mkdir(exist_ok=False)
    common = {"protocol": run/"PROTOCOL.json", "node": node,
              "teacher": run/"teacher.json", "parent": run/"parent.json"}
    worker(run, "data_"+node, "data", folder/"DATA_RECEIPT.json",
           output=folder/"data", **common)
    inputs, labels = folder/"data/inputs.jsonl.gz", folder/"data/labels.jsonl.gz"
    worker(run, "candidate_"+node, "consume", folder/"CANDIDATE_RECEIPT.json",
           model=run/"candidate.json", inputs=inputs,
           output=folder/"candidate_predictions.jsonl.gz", controls=True, **common)
    worker(run, "parent_"+node, "consume", folder/"PARENT_RECEIPT.json",
           model=run/"parent.json", inputs=inputs,
           output=folder/"parent_predictions.jsonl.gz", **common)
    worker(run, "score_"+node, "score", folder/"SCORES.json",
           inputs=folder/"candidate_predictions.jsonl.gz",
           parent_predictions=folder/"parent_predictions.jsonl.gz", labels=labels, node=node,
           protocol=run/"PROTOCOL.json")
    result = read_json(folder/"CANDIDATE_RECEIPT.json")
    return {"node": node, "own_numerical_gate": result["own_parameter_numerical_gate"],
            "law_oracle_agreement_diagnostic": result["law_oracle_agreement_diagnostic"],
            "actual_model_calls": result["actual_model_calls"],
            "global_adoption": "Awaiting both node panels"}


def finalize(run, protocol):
    policy = protocol["task_quality_policy"]
    target = read_json(run/"node_B/SCORES.json")
    retention = read_json(run/"node_A/SCORES.json")
    checks, details = {}, {}
    def delta(cell, metric):
        m = cell["metrics"]
        return m["reconstructed_phase_model"][metric]-m["original_authored_parent"][metric]
    gain = -delta(target["pooled"]["target"], "log_loss")
    checks["target_pooled_mean_nll_gain"] = gain > policy["target_pooled_mean_nll_gain_must_exceed"]
    details["target_pooled_mean_nll_gain"] = gain
    for group, cell in target["groups"].items():
        value = delta(cell, "log_loss")
        checks[group+"/mean_nll"] = value <= policy["target_each_group_mean_nll_regression_max"]
        details[group+"/mean_nll_regression"] = value
    for group, cell in retention["groups"].items():
        for metric, threshold in (("log_loss", "retention_each_group_mean_nll_regression_max"),
                                  ("tail_nll_mean", "retention_each_group_tail_nll_regression_max")):
            value = delta(cell, metric)
            checks[group+"/"+metric] = value <= policy[threshold]
            details[group+"/"+metric+"_regression"] = value
    for node in ("A", "B"):
        require_boundary_gate(run, node)
        for method in ("CANDIDATE", "PARENT"):
            receipt = read_json(run/("node_"+node)/(method+"_RECEIPT.json"))
            checks[node+"/"+method+"/own_parameter_numerical_gate"] = receipt["own_parameter_numerical_gate"]
    result = {"schema": "hepta.phase4.offline-adoption.v1",
              "status": "OfflineCandidateAccepted" if all(checks.values()) else "NoUpdate",
              "checks": checks, "measured_task_differences": details,
              "failed_gates": [key for key, value in checks.items() if not value],
              "law_oracle_mismatch_used_as_quality_gate": False,
              "production_model_modified": False, "task_quality_policy": policy,
              "protocol_sha256": digest((run/"PROTOCOL.json").read_bytes()),
              "candidate_artifact_sha256": digest((run/"candidate.json").read_bytes())}
    write_new(run/"ADOPTION_RESULT.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["prepare", "query-a", "cloud-b", "evaluate-a", "finalize"])
    parser.add_argument("--run-root", required=True)
    args = parser.parse_args()
    run = Path(args.run_root).resolve()
    if args.stage == "prepare":
        original = SOURCE/"research/hcsn/20270101_phase_type_stem/evidence/authored_weights.json"
        worker(run, "prepare", "prepare", run/"TEACHER_CREATION.json",
               protocol=ROOT/"PROTOCOL_SPEC.json", output=run, parent=original)
    else:
        protocol = require_frozen(run)
        if args.stage == "query-a":
            worker(run, "query_A", "query", run/"observations_A.json",
                   protocol=run/"PROTOCOL.json", model=run/"teacher.json", node="A")
        elif args.stage == "cloud-b":
            worker(run, "query_B", "query", run/"observations_B.json",
                   protocol=run/"PROTOCOL.json", model=run/"teacher.json", node="B")
            reconstruct(run, protocol, [run/"observations_A.json", run/"observations_B.json"])
            write_new(run/"B_STAGE_RESULT.json", evaluate(run, "B"))
        elif args.stage == "evaluate-a":
            worker(run, "cold_boundary_verify_A", "verify", run/"cold_boundary_verification_A.json",
                   protocol=run/"PROTOCOL.json", model=run/"candidate.json", parent=run/"parent.json",
                   inputs=run/"merged_boundaries.json")
            require_boundary_gate(run, "A")
            write_new(run/"A_STAGE_RESULT.json", evaluate(run, "A"))
        elif args.stage == "finalize":
            finalize(run, protocol)
    print(str(run))


if __name__ == "__main__":
    main()
