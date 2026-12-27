"""Predeclared constrained/unconstrained closed-form edits on frozen training."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import sys
import time

for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"
import numpy as np

from task_domain import ACTIONS, ALIASES, Q24, canonical, digest, features, reference
from prepare_native import measured, write
from visible_adapter import admit

HERE = Path(__file__).resolve().parent
TEMPLATES = {
    "future": ["The list is ready; calculate its {b}.", "Using these values, supply the {b}.",
               "I am looking for the {b} in these numbers.", "Return a result for their {b}.",
               "Your task is to determine the {b} of this list.", "From these entries, obtain the {b}.",
               "Please give me their {b} as the answer.", "Calculate and report the {b} for this data."],
    "retention": ["For the supplied array, compute {a}.", "Run the operation {a} for these numbers.",
                  "Apply {a} to this input list.", "My requested calculation is {a} on these entries."],
    "next_use": ["Using the attached array, find the {b}.", "Provide its {b} in your response.",
                 "We require the {b} from these measurements.", "This time calculate their {b}."],
}


def fresh_tasks(old):
    seen = {tuple(t["values"]) for t in old}
    rng, tasks = random.Random(271228), []
    for split, templates in TEMPLATES.items():
        for index, action in enumerate(ACTIONS):
            for k, template in enumerate(templates):
                while True:
                    values = [rng.randint(-9, 13) for _ in range(rng.randint(5, 11))]
                    if tuple(values) not in seen:
                        seen.add(tuple(values))
                        break
                instruction = template.format(a=action, b=ALIASES[index])
                if split != "retention":
                    if action == "count_positive":
                        instruction += " Return how many entries meet this condition."
                    elif action == "count_unique":
                        instruction += " Return the number of different values."
                    elif action == "sorted":
                        instruction += " Return the whole list in that order."
                tasks.append({"task_id": f"tool-v2-{split}-{index}-{k}", "split": split,
                              "cluster_id": f"tool-v2-{split}-template-{k}",
                              "instruction": instruction, "values": values, "expected_action": action,
                              "expected_result": reference(action, values), "features_q24": features(instruction)})
    return tasks


def reference_receipts(tasks, output):
    records = {}
    for split in TEMPLATES:
        selected = [t for t in tasks if t["split"] == split]
        requests = [{"task_id": t["task_id"], "action": t["expected_action"], "values": t["values"]}
                    for t in selected]
        raw, event = measured([sys.executable, HERE / "task_tool.py", canonical(requests).decode()])
        results = [json.loads(line.removeprefix("HEPTA_TOOL_RESULT ")) for line in raw.decode().splitlines()]
        if len(results) != len(selected):
            raise ValueError("reference result count differs")
        for task, result in zip(selected, results):
            if result["task_id"] != task["task_id"] or canonical(result["result"]) != canonical(task["expected_result"]):
                raise ValueError("independent reference differs")
            records[task["task_id"]] = {"task_id": task["task_id"], "cluster_id": task["cluster_id"],
                                       "source_event_sha256": digest(event), "outcome_receipt_sha256": digest(result)}
        write(output / f"reference-{split}.event.json", event)
        write(output / f"reference-{split}.results.json", results)
    return records


def q24(values):
    scaled = np.asarray(values) * Q24
    return (np.sign(scaled) * np.floor(np.abs(scaled) + 0.5)).astype(np.int64)


def coefficients(head):
    weights = np.array(head["weights_q24"][:512], dtype=np.float64).reshape(8, 64) / Q24
    return np.vstack([weights.T, np.array(head["bias_q24"][:8], dtype=np.float64) / Q24])


def prepare(args):
    args.output.mkdir(parents=True, exist_ok=False)
    old = json.loads((HERE / "frozen/tasks.oracle.json").read_bytes())
    prior = args.previous
    admission = json.loads((prior / "CHAIN_ADMISSION_SOURCE_BOUND.json").read_bytes())
    parent = admission["parent"]
    tasks = fresh_tasks(old)
    write(args.output / "tasks.oracle.json", tasks)
    freeze = {"profile": "hepta.anchor-edit.freeze.v2", "tasks_sha256": digest(tasks),
              "protocol_sha256": hashlib.sha256((HERE / "ANCHOR_PROTOCOL_V2.md").read_bytes()).hexdigest(),
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "prior_admission_sha256": hashlib.sha256((prior / "CHAIN_ADMISSION_SOURCE_BOUND.json").read_bytes()).hexdigest(),
              "seed": 271228, "lambda": 0.1, "rank_tolerance_relative": 1e-10,
              "numpy_version": np.__version__, "evaluation_previously_scored": False}
    write(args.output / "FREEZE.json", freeze)
    training = json.loads((prior / "ADMISSION_ROWS.json").read_bytes())["admitted"]
    events = [json.loads(line) for line in (HERE / "results/observed-agent-train/visible_events.jsonl").read_bytes().splitlines()]
    replayed = admit(events, old, hashlib.sha256((HERE / "task_tool.py").read_bytes()).hexdigest(), "teacher_train")
    if canonical(training) != canonical(replayed["admitted"]) or len(training) != 64:
        raise ValueError("original observed training lineage differs")
    anchors = np.array([t["features_q24"] for t in old if t["split"] == "parent"], dtype=np.float64) / Q24
    x = np.array([t["features_q24"] for t in training], dtype=np.float64) / Q24
    y = np.array([t["targets_q24"] for t in training], dtype=np.float64) / Q24
    anchors = np.column_stack([anchors, np.ones(len(anchors))])
    x = np.column_stack([x, np.ones(len(x))])
    u0 = coefficients(parent)
    start = time.perf_counter_ns()
    _, singular, vt = np.linalg.svd(anchors, full_matrices=True)
    rank = int(np.sum(singular > singular[0] * 1e-10))
    null = vt[rank:].T
    svd_ns = time.perf_counter_ns() - start
    report = {"anchor_rows": len(anchors), "new_rows": len(x), "rank": rank,
              "nullspace_width": null.shape[1], "svd_nanos": svd_ns,
              "singular_values": singular.tolist(), "candidates": {}}
    sys.path.insert(0, str(args.chain_repo / "scripts"))
    import dev_native_head_evaluation as reader
    heads = {"legacy_pooled": admission["candidate"]}
    residual = y - x @ u0
    for name, basis in (("unconstrained_residual", np.eye(65)), ("anchor_constrained", null)):
        tick = time.perf_counter_ns()
        projected = x @ basis
        matrix = projected.T @ projected + 0.1 * np.eye(basis.shape[1])
        rhs = projected.T @ residual
        solution = np.linalg.solve(matrix, rhs) if basis.shape[1] else np.zeros((0, 8))
        delta = basis @ solution
        candidate = u0 + delta
        fit_ns = time.perf_counter_ns() - tick
        head = dict(parent)
        head["generation"] = 2
        head["weights_q24"] = q24(candidate[:-1].T).reshape(-1).tolist() + parent["weights_q24"][512:]
        head["bias_q24"] = q24(candidate[-1]).tolist() + parent["bias_q24"][8:]
        head["head_digest"] = reader.head_digest(head)
        reader.validate_head(head)
        heads[name] = head
        report["candidates"][name] = {
            "fit_nanos": fit_ns, "matrix_condition_2": float(np.linalg.cond(matrix)) if basis.shape[1] else None,
            "max_normal_equation_residual": float(np.max(np.abs(matrix @ solution - rhs))) if basis.shape[1] else 0,
            "max_anchor_drift_real": float(np.max(np.abs(anchors @ delta))),
            "max_anchor_drift_quantized_real_map": float(np.max(np.abs(anchors @ (coefficients(head) - u0)))),
            "quantization_anchor_score_bound": float(np.max(np.sum(np.abs(anchors), axis=1) / (2 * Q24) + 1 / Q24)),
            "squared_new_residual": float(np.sum((x @ candidate - y) ** 2)),
            "squared_update_norm": float(np.sum(delta ** 2)), "parameters_f64": candidate.T.tolist(),
            "head_digest": head["head_digest"]}
    write(args.output / "FIT_REPORT.json", report)
    for name, head in heads.items():
        write(args.output / (name + ".snapshot.json"), head)
    write(args.output / "FROZEN_MODELS.json", {name: digest(head) for name, head in heads.items()})
    records = reference_receipts(tasks, args.output)
    emit_admissions(args.output, reader, admission, heads, tasks, records)
    print(json.dumps({"rank": rank, "nullspace_width": null.shape[1],
                      "future_tasks": 64, "retention_tasks": 32, "next_use_tasks": 32,
                      "models_frozen": list(heads), "evaluation_scored": False}))


def emit_admissions(output, reader, original, heads, tasks, records):
    evaluation, next_use = [], []
    for task in tasks:
        row = {**records[task["task_id"]], "features_q24": task["features_q24"],
               "feature_digest": reader.feature_digest(task["features_q24"]),
               "expected_action_id": task["expected_action"]}
        if task["split"] == "next_use":
            next_use.append(row)
        else:
            row["partition"] = task["split"]
            evaluation.append(row)
    pins = {}
    for name, head in heads.items():
        admission = {**original, "operation_id": "native-head:tool-v2:" + name,
                     "candidate": head, "evaluation_rows": evaluation, "next_use_rows": next_use}
        reader.validate_admission(admission)
        path = output / (name + ".admission.json")
        write(path, admission)
        pins[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    write(output / "ADMISSION_PINS.json", pins)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("previous", "chain-repo", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    prepare(parser.parse_args())
