"""Fit native heads from admitted observations; export a frozen Chain admission.

Absent teacher demonstrations are refused, never filled with oracle labels.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import resource
import subprocess
import sys
import time

from task_domain import ACTIONS, Q24, WIDTH, canonical, digest, reference
from visible_adapter import admit

HERE = Path(__file__).resolve().parent


def measured(argv, payload=None):
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.perf_counter_ns()
    child = subprocess.run([str(a) for a in argv], input=payload,
                           capture_output=True, timeout=60)
    elapsed = time.perf_counter_ns() - start
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    event = {"profile": "hepta.controlled-child.observation.v1", "argv": [str(a) for a in argv],
             "returncode": child.returncode, "stdout_sha256": hashlib.sha256(child.stdout).hexdigest(),
             "stderr_sha256": hashlib.sha256(child.stderr).hexdigest(), "wall_nanos": elapsed,
             "child_user_seconds": after.ru_utime - before.ru_utime,
             "child_system_seconds": after.ru_stime - before.ru_stime,
             "stdin_sha256": hashlib.sha256(payload or b"").hexdigest()}
    if child.returncode != 0:
        raise RuntimeError(json.dumps({"failed_process": event, "stderr": child.stderr.decode()[:2000]}))
    return child.stdout, event


def write(path, value):
    path.write_bytes(canonical(value) + b"\n")


def reference_receipts(tasks, destination):
    records = {}
    for split in ("parent", "future", "retention", "next_use"):
        selected = [t for t in tasks if t["split"] == split]
        requests = [{"task_id": t["task_id"], "action": t["expected_action"], "values": t["values"]}
                    for t in selected]
        output, event = measured([sys.executable, HERE / "task_tool.py", canonical(requests).decode()])
        results = [json.loads(line.removeprefix("HEPTA_TOOL_RESULT "))
                   for line in output.decode().splitlines()]
        if len(results) != len(selected):
            raise ValueError("reference tool result count mismatch")
        for task, result in zip(selected, results):
            if (result["task_id"] != task["task_id"] or result["action"] != task["expected_action"]
                    or result["values"] != task["values"]
                    or canonical(result["result"]) != canonical(reference(task["expected_action"], task["values"]))):
                raise ValueError("independent reference outcome mismatch")
            records[task["task_id"]] = {"task_id": task["task_id"], "cluster_id": task["cluster_id"],
                                       "source_event_sha256": digest(event),
                                       "outcome_receipt_sha256": digest(result)}
        write(destination / f"reference-{split}.event.json", event)
        write(destination / f"reference-{split}.results.json", results)
    return records


def fit_heads(args, tasks, teacher_rows, semantics, encoder):
    base_rows = [{"sample_id": digest(["initial-reference-v1", t["task_id"]]),
                  "features_q24": t["features_q24"],
                  "targets_q24": [Q24 * int(a == t["expected_action"]) for a in ACTIONS]}
                 for t in tasks if t["split"] == "parent"]
    new_rows = [{k: row[k] for k in ("sample_id", "features_q24", "targets_q24")}
                for row in teacher_rows]
    heads = {}
    for name, generation, shards in (("parent", 1, [base_rows]),
                                      ("candidate", 2, [base_rows, new_rows])):
        request = {**semantics, "encoder_digest": encoder, "generation": generation,
                   "feature_width": WIDTH, "action_ids": list(ACTIONS), "lambda": 0.1,
                   "prior_parameters": [0.0] * (len(ACTIONS) * (WIDTH + 1)),
                   "cell_id": "cell:visible-tool-v1", "template_weights_q24": [0] * ((len(ACTIONS) + 2) * WIDTH),
                   "template_bias_q24": [0] * (len(ACTIONS) + 2), "abstain_threshold_q24": 0,
                   "shards": shards, "query_features_q24": []}
        raw = canonical(request)
        (args.output / f"{name}.fit.request.json").write_bytes(raw)
        output, event = measured([args.fitter], raw)
        (args.output / f"{name}.fit.response.json").write_bytes(output)
        write(args.output / f"{name}.fit.execution.json", event)
        fitted = json.loads(output)
        heads[name] = {"cell_id": request["cell_id"], "generation": generation,
                       "encoder_digest": encoder, "head_digest": fitted["head_digest"],
                       "input_width": WIDTH, "action_width": len(ACTIONS), "action_ids": list(ACTIONS),
                       "weights_q24": fitted["weights_q24"], "bias_q24": fitted["bias_q24"],
                       "abstain_threshold_q24": 0}
        write(args.output / f"{name}.snapshot.json", heads[name])
    return heads


def prepare(args):
    args.output.mkdir(parents=True, exist_ok=False)
    tasks = json.loads((HERE / "frozen/tasks.oracle.json").read_bytes())
    freeze = json.loads((HERE / "frozen/FREEZE.json").read_bytes())
    if digest(tasks) != freeze["tasks_sha256"]:
        raise ValueError("frozen task identity differs")
    for name, expected in freeze["source_files"].items():
        if hashlib.sha256((HERE / name).read_bytes()).hexdigest() != expected:
            raise ValueError("frozen scientific source differs")
    events = [json.loads(line) for line in args.observations.read_bytes().splitlines()]
    rows = admit(events, tasks, freeze["source_files"]["task_tool.py"], "teacher_train")
    write(args.output / "ADMISSION_ROWS.json", rows)
    if not rows["admitted"]:
        raise ValueError("no independently admitted teacher demonstration")
    records = reference_receipts(tasks, args.output)
    semantics = {
        "feature_schema_digest": digest(["instruction-only signed word+bigram hash", WIDTH]),
        "normalization_digest": digest("L2 normalization; Python round nearest-even to Q24"),
        "target_units_digest": digest(["one-hot action utility", ACTIONS]),
    }
    encoder = digest(["task_domain.py features v1", freeze["source_files"]["task_domain.py"]])
    heads = fit_heads(args, tasks, rows["admitted"], semantics, encoder)
    sys.path.insert(0, str(args.chain_repo / "scripts"))
    spec = importlib.util.spec_from_file_location("native_chain_reader", args.chain_repo / "scripts/dev_native_head_evaluation.py")
    reader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reader)
    build_raw = args.native_build.read_bytes()
    build = json.loads(build_raw)
    chain_commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=args.chain_repo, text=True).strip()
    chain_tree = subprocess.check_output(["git", "rev-parse", "HEAD^{tree}"], cwd=args.chain_repo, text=True).strip()
    data_rows = {}
    for split in ("future", "retention", "next_use"):
        data_rows[split] = []
        for task in tasks:
            if task["split"] != split:
                continue
            row = {**records[task["task_id"]], "features_q24": task["features_q24"],
                   "feature_digest": reader.feature_digest(task["features_q24"]),
                   "expected_action_id": task["expected_action"]}
            if split != "next_use":
                row["partition"] = split
            data_rows[split].append(row)
    training = [records[t["task_id"]] for t in tasks if t["split"] == "parent"]
    training += [{k: row[k] for k in ("task_id", "cluster_id", "source_event_sha256", "outcome_receipt_sha256")}
                 for row in rows["admitted"]]
    export_admission(args, reader, heads, semantics, training, data_rows, build, build_raw, chain_commit, chain_tree)


def export_admission(args, reader, heads, semantics, training, data_rows, build, build_raw, chain_commit, chain_tree):
    admission = {
        "schema": reader.ADMISSION, "operation_id": "native-head:visible-tool-v1", "scope": reader.SCOPE,
        "source_pair": {"hepta": build["git_anchor"], "chain": {"commit": chain_commit, "tree": chain_tree}},
        "native_executable": str(args.native_eval.resolve()),
        "native_executable_sha256": hashlib.sha256(args.native_eval.read_bytes()).hexdigest(),
        "native_build_manifest_sha256": hashlib.sha256(build_raw).hexdigest(),
        "semantic_pins": semantics, **heads, "training_rows": training,
        "evaluation_rows": data_rows["future"] + data_rows["retention"], "next_use_rows": data_rows["next_use"],
        "execution_limits": {"cleanup_grace_ms": 3000, "cpu_limit_ns": 5000000000,
                             "max_log_bytes": 1048576, "max_processes": 64, "wall_limit_ns": 10000000000},
        "selection_rule": {"candidate_max_cpu_over_parent_ns": 1000000000,
                           "candidate_max_wall_over_parent_ns": 1000000000,
                           "maximum_retention_regressions": 0, "minimum_future_correct_gain": 1}}
    reader.validate_admission(admission)
    reader.validate_build(build_raw, admission)
    write(args.output / "CHAIN_ADMISSION.json", admission)
    (args.output / "NATIVE_BUILD.json").write_bytes(build_raw)
    print(json.dumps({"admission_sha256": hashlib.sha256((args.output / "CHAIN_ADMISSION.json").read_bytes()).hexdigest(),
                      "training_rows": len(training), "initial_rows": 32,
                      "native_fitter_sha256": hashlib.sha256(args.fitter.read_bytes()).hexdigest(),
                      "evaluation_scored": False, "next_use_scored": False}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("observations", "fitter", "native-eval", "native-build", "chain-repo", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    prepare(parser.parse_args())
