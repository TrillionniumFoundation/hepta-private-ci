"""Construct direct cancellation weights and a frozen ridge comparator."""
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
from feature_expansion_v3 import derive_triggers, extension
from anchor_edit_v2 import coefficients, q24, reference_receipts
from analyze_anchor_v2 import lexical_control

HERE = Path(__file__).resolve().parent
TEMPLATES = {
    "future": ["In this example, find the {b} of these numbers.", "In that situation I need their {b}.",
               "Use the supplied array to calculate that {b}.", "The answer required in this case is the {b}.",
               "Please report the {b} that follows from these values.", "In the current task, obtain their {b}.",
               "Compute that {b} for the provided measurements.", "I request the {b} in this calculation."],
    "retention": ["In this example the requested operation is {a}.", "In that case run {a} on the array.",
                  "The calculation that I need here is {a}.", "Please execute {a} in the current task."],
    "next_use": ["Find that {b} in this list.", "In this next task, please return the {b}.",
                 "Give the {b} that results from these entries.", "In the following case, I require their {b}."],
}


def subphrase(short, long):
    one, two = short.split(), long.split()
    return len(one) < len(two) and any(two[i:i+len(one)] == one for i in range(len(two)-len(one)+1))


def antichain(table):
    return {action: [p for p in phrases if not any(subphrase(p, q) for q in phrases)]
            for action, phrases in table.items()}


def expanded(text, table):
    phi, h = features(text), extension(text, table)
    g = int(any(h))
    return phi + [g*x for x in phi] + h + [g*Q24]


def new_tasks(previous, table):
    seen, rng, result = {tuple(t["values"]) for t in previous}, random.Random(271230), []
    for split, templates in TEMPLATES.items():
        for i, action in enumerate(ACTIONS):
            for k, template in enumerate(templates):
                while True:
                    values = [rng.randint(-9, 13) for _ in range(rng.randint(5, 11))]
                    if tuple(values) not in seen:
                        seen.add(tuple(values))
                        break
                text = template.format(a=action, b=ALIASES[i])
                if split != "retention":
                    if action == "count_positive":
                        text += " Return how many entries meet this condition."
                    elif action == "count_unique":
                        text += " Return the number of different values."
                    elif action == "sorted":
                        text += " Return the whole list in that order."
                result.append({"task_id": f"tool-v4-{split}-{i}-{k}", "cluster_id": f"tool-v4-{split}-template-{k}",
                               "split": split, "instruction": text, "values": values,
                               "expected_action": action, "expected_result": reference(action, values),
                               "features_q24": expanded(text, table)})
    return result


def make_heads(old, encoder, qb, reader):
    heads, construction = {}, {}
    for name in ("parent", "ridge_extension", "direct_patch"):
        start = time.perf_counter_ns()
        head = dict(old)
        head.update(input_width=137, encoder_digest=encoder, generation=1 if name == "parent" else 2)
        weights = []
        for r in range(10):
            row = old["weights_q24"][r*64:(r+1)*64]
            if name == "direct_patch":
                weights += row + [-v for v in row] + [Q24*int(a == r) for a in range(8)] + [-old["bias_q24"][r]]
            elif name == "ridge_extension" and r < 8:
                weights += row + [0]*64 + qb[r].tolist() + [0]
            else:
                weights += row + [0]*73
        head["weights_q24"] = weights
        head["head_digest"] = reader.head_digest(head)
        reader.validate_head(head)
        heads[name], construction[name] = head, time.perf_counter_ns()-start
    return heads, construction


def controls(output, reader, original, admissions, heads, tasks):
    results = {}
    for name, head in {"old_parent": original["parent"], **heads}.items():
        width, pins = ((64, original["semantic_pins"]) if name == "old_parent" else
                       (137, admissions["direct_patch"]["semantic_pins"]))
        rows = [{"task_id": t["task_id"], "features_q24": t["features_q24"][:width],
                 "feature_digest": reader.feature_digest(t["features_q24"][:width])} for t in tasks]
        request = reader.request_for({"semantic_pins": pins}, head, rows)
        payload = canonical(request) + b"\n"
        raw, event = measured([original["native_executable"]], payload)
        results[name] = reader.verify_native(raw, payload)
        write(output / (name + ".control.request.json"), request)
        (output / (name + ".control.stdout.json")).write_bytes(raw)
        write(output / (name + ".control.execution.json"), event)
    keys = ("action_logits_q24", "value_q24", "uncertainty_q24", "abstain")
    counts = {"old_parent_equivalent": 0, "zero_gate_exact": 0, "one_gate_exact": 0, "retention_zero_gate": 0}
    for i, task in enumerate(tasks):
        old, parent, direct = (results[n]["queries"][i] for n in ("old_parent", "parent", "direct_patch"))
        if any(old[k] != parent[k] for k in keys):
            raise ValueError("parent lifting changed scores")
        counts["old_parent_equivalent"] += 1
        if task["features_q24"][-1] == 0:
            for name in ("direct_patch", "ridge_extension"):
                if any(results[name]["queries"][i][k] != parent[k] for k in keys):
                    raise ValueError("zero gate changed outputs")
            counts["zero_gate_exact"] += 1
            counts["retention_zero_gate"] += int(task["split"] == "retention")
        else:
            if (direct["action_logits_q24"] != task["features_q24"][128:136]
                    or direct["value_q24"] != 0 or direct["uncertainty_q24"] != 0 or direct["abstain"]):
                raise ValueError("direct patch failed exact native cancellation")
            counts["one_gate_exact"] += 1
    write(output / "NATIVE_CONTROLS.json", counts)
    return counts


def prepare(args):
    sys.path.insert(0, str(args.chain_repo / "scripts"))
    import dev_native_head_evaluation as reader
    args.output.mkdir(parents=True, exist_ok=False)
    old = json.loads((HERE / "frozen/tasks.oracle.json").read_bytes())
    by_id = {t["task_id"]: t for t in old}
    events = [json.loads(x) for x in (HERE / "results/observed-agent-train/visible_events.jsonl").read_bytes().splitlines()]
    rows = admit(events, old, hashlib.sha256((HERE / "task_tool.py").read_bytes()).hexdigest(), "teacher_train")["admitted"]
    if len(rows) != 64 or canonical(rows) != canonical(json.loads((args.previous / "ADMISSION_ROWS.json").read_bytes())["admitted"]):
        raise ValueError("observed training changed")
    training = [{**r, "instruction": by_id[r["task_id"]]["instruction"]} for r in rows]
    original = json.loads((args.previous / "CHAIN_ADMISSION_SOURCE_BOUND.json").read_bytes())
    table0 = derive_triggers(training, [t for t in old if t["split"] == "parent"])
    table = antichain(table0)
    write(args.output / "TRIGGERS.json", table)
    write(args.output / "TRIGGER_REMOVAL.json", {a: [p for p in table0[a] if p not in table[a]] for a in ACTIONS})
    sources = {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest() for name in (
        "exact_patch_v4.py", "feature_expansion_v3.py", "task_domain.py", "visible_adapter.py", "anchor_edit_v2.py")}
    spec = {"profile": "hepta.exact-local-feature-patch.v4", "old_semantics": original["semantic_pins"],
            "old_encoder": original["parent"]["encoder_digest"], "trigger_table_sha256": digest(table),
            "feature_rule": "phi64-gphi64-exclusive-h8-g1-q24", "source_sha256": sources}
    x = np.array([r["features_q24"] + [Q24] for r in rows], dtype=np.float64)/Q24
    y = np.array([r["targets_q24"] for r in rows], dtype=np.float64)/Q24
    h = np.array([extension(t["instruction"], table) for t in training], dtype=np.float64)/Q24
    residual = y-x @ coefficients(original["parent"])
    start = time.perf_counter_ns()
    matrix, rhs = h.T @ h + .1*np.eye(8), h.T @ residual
    b = np.linalg.solve(matrix, rhs)
    fit_ns = time.perf_counter_ns()-start
    heads, construction = make_heads(original["parent"], digest({"encoder": spec}), q24(b.T), reader)
    write(args.output / "FIT_REPORT.json", {"ridge_fit_nanos": fit_ns, "ridge_parameters_f64": b.tolist(),
          "max_normal_residual": float(np.max(np.abs(matrix @ b-rhs))), "condition_2": float(np.linalg.cond(matrix)),
          "construction_including_native_shape_and_digest_validation_nanos": construction,
          "direct_patch_optimizer_used": False, "independent_speedup_established": False})
    for name, head in heads.items():
        write(args.output / (name + ".snapshot.json"), head)
    write(args.output / "FROZEN_MODELS.json", {"feature_spec": spec, "models": {n: digest(hd) for n,hd in heads.items()}})
    previous = list(old)
    for prior in ("anchor-v2-preparation", "feature-v3-preparation"):
        previous += json.loads((HERE / "results" / prior / "tasks.oracle.json").read_bytes())
    tasks = new_tasks(previous, table)
    write(args.output / "tasks.oracle.json", tasks)
    write(args.output / "FREEZE.json", {"seed": 271230, "tasks_sha256": digest(tasks), "feature_spec": spec,
          "protocol_sha256": hashlib.sha256((HERE / "EXACT_PATCH_PROTOCOL_V4.md").read_bytes()).hexdigest(),
          "models": {n: digest(hd) for n,hd in heads.items()}, "evaluated_before_freeze": False})
    finish(args, reader, original, spec, heads, tasks)


def finish(args, reader, original, spec, heads, tasks):
    records, evaluation, next_use = reference_receipts(tasks, args.output), [], []
    for task in tasks:
        row = {**records[task["task_id"]], "features_q24": task["features_q24"],
               "feature_digest": reader.feature_digest(task["features_q24"]), "expected_action_id": task["expected_action"]}
        if task["split"] == "next_use":
            next_use.append(row)
        else:
            row["partition"] = task["split"]
            evaluation.append(row)
    admissions, pins = {}, {}
    for name in ("ridge_extension", "direct_patch"):
        a = {**original, "operation_id": "native-head:tool-v4:" + name, "parent": heads["parent"], "candidate": heads[name],
             "evaluation_rows": evaluation, "next_use_rows": next_use, "semantic_pins": {
                 "feature_schema_digest": digest(spec), "normalization_digest": digest(spec["feature_rule"]),
                 "target_units_digest": original["semantic_pins"]["target_units_digest"]}}
        reader.validate_admission(a)
        path = args.output / (name + ".admission.json")
        write(path, a)
        admissions[name], pins[name] = a, hashlib.sha256(path.read_bytes()).hexdigest()
    write(args.output / "ADMISSION_PINS.json", pins)
    control = controls(args.output, reader, original, admissions, heads, tasks)
    lexical = lexical_control(tasks)
    lexical["profile"] = "hepta.predeclared.lexical-control.v4"
    write(args.output / "KEYWORD_BASELINE.json", lexical)
    print(json.dumps({"controls": control, "lexical_scores": lexical["scores"], "admission_pins": pins}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("previous", "chain-repo", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    prepare(parser.parse_args())
