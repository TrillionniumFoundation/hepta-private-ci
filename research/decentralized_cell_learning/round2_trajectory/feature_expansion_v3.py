"""Fit a declared local feature extension from visible training actions only."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import re
import sys
import time

for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"
import numpy as np

from task_domain import ACTIONS, ALIASES, Q24, canonical, digest, features, reference
from prepare_native import measured, write
from visible_adapter import admit
from anchor_edit_v2 import coefficients, q24, reference_receipts
from analyze_anchor_v2 import lexical_control

HERE = Path(__file__).resolve().parent
TEMPLATES = {
    "future": ["For today's calculation, obtain the {b} from the list.",
               "What result do you get for the {b} of the attached values?",
               "Please solve the {b} task for this array.", "The operation requested here is {b}.",
               "Read the numbers and report their {b}.", "Finish by returning their {b}.",
               "A numerical answer for the {b} is needed.", "Determine the {b} using the supplied measurements."],
    "retention": ["Execute {a} on the attached measurements.", "Our operation for the array is {a}.",
                  "Please calculate {a} for the supplied input.", "Give a result from applying {a} to the array."],
    "next_use": ["In this new case, obtain the {b}.", "The next required output is their {b}.",
                 "For the following data I request the {b}.", "Calculate its {b} and return that result."],
}


def grams(text):
    words = re.findall(r"[a-z_]+", text.lower())
    return {" ".join(words[i:i+n]) for n in (1, 2, 3) for i in range(len(words)-n+1)}


def derive_triggers(training, parent):
    old = set().union(*(grams(t["instruction"]) for t in parent))
    table = {}
    for action in ACTIONS:
        positive = [grams(t["instruction"]) for t in training if t["observed_action"] == action]
        other = set().union(*(grams(t["instruction"]) for t in training if t["observed_action"] != action))
        if len(positive) != 8:
            raise ValueError("declared eight visible examples per action required")
        candidates = set.intersection(*positive) - old - other
        if not candidates:
            raise ValueError("training has no exclusive common trigger for action")
        table[action] = sorted(candidates, key=lambda x: (-len(x.split()), -len(x), x))
    return table


def extension(text, table):
    tokens = grams(text)
    matches = [i for i, a in enumerate(ACTIONS) if tokens.intersection(table[a])]
    return [Q24 * int(len(matches) == 1 and i == matches[0]) for i in range(8)]


def new_tasks(previous, table):
    seen, rng, result = {tuple(t["values"]) for t in previous}, random.Random(271229), []
    for split, templates in TEMPLATES.items():
        for i, action in enumerate(ACTIONS):
            for k, template in enumerate(templates):
                while True:
                    values = [rng.randint(-9, 13) for _ in range(rng.randint(5, 11))]
                    if tuple(values) not in seen:
                        seen.add(tuple(values))
                        break
                instruction = template.format(a=action, b=ALIASES[i])
                if split != "retention":
                    if action == "count_positive":
                        instruction += " Return how many entries meet this condition."
                    elif action == "count_unique":
                        instruction += " Return the number of different values."
                    elif action == "sorted":
                        instruction += " Return the whole list in that order."
                result.append({"task_id": f"tool-v3-{split}-{i}-{k}", "cluster_id": f"tool-v3-{split}-template-{k}",
                               "split": split, "instruction": instruction, "values": values,
                               "expected_action": action, "expected_result": reference(action, values),
                               "features_q24": features(instruction) + extension(instruction, table)})
    return result


def lift(head, encoder, reader):
    result = dict(head)
    result["input_width"], result["encoder_digest"] = 72, encoder
    result["weights_q24"] = [v for r in range(10) for v in head["weights_q24"][r*64:(r+1)*64] + [0]*8]
    result["head_digest"] = reader.head_digest(result)
    reader.validate_head(result)
    return result


def native_controls(args, reader, original, admission, tasks):
    outputs = {}
    for name, head, width, pins in (("old_parent", original["parent"], 64, original["semantic_pins"]),
                                    ("lifted_parent", admission["parent"], 72, admission["semantic_pins"]),
                                    ("candidate", admission["candidate"], 72, admission["semantic_pins"])):
        rows = [{"task_id": t["task_id"], "features_q24": t["features_q24"][:width],
                 "feature_digest": reader.feature_digest(t["features_q24"][:width])} for t in tasks]
        request = reader.request_for({"semantic_pins": pins}, head, rows)
        payload = canonical(request) + b"\n"
        raw, event = measured([admission["native_executable"]], payload)
        outputs[name] = reader.verify_native(raw, payload)
        write(args.output / (name + ".control.request.json"), request)
        (args.output / (name + ".control.stdout.json")).write_bytes(raw)
        write(args.output / (name + ".control.execution.json"), event)
    keys = ("action_logits_q24", "value_q24", "uncertainty_q24", "abstain")
    zero, retention_zero = 0, 0
    for t, old, lifted, new in zip(tasks, *(outputs[n]["queries"] for n in ("old_parent", "lifted_parent", "candidate"))):
        if any(old[k] != lifted[k] for k in keys):
            raise ValueError("re-embedding failed native score equivalence")
        if not any(t["features_q24"][64:]):
            zero += 1
            retention_zero += int(t["split"] == "retention")
            if any(lifted[k] != new[k] for k in keys):
                raise ValueError("zero extension changed native scores")
    result = {"reembedded_parent_exact_scores": len(tasks), "zero_extension_exact_scores": zero,
              "retention_zero_extension": retention_zero, "total_retention": 32,
              "production_epoch_transition_authorized": False}
    write(args.output / "NATIVE_CONTROLS.json", result)
    return result


def prepare(args):
    sys.path.insert(0, str(args.chain_repo / "scripts"))
    import dev_native_head_evaluation as reader
    args.output.mkdir(parents=True, exist_ok=False)
    old = json.loads((HERE / "frozen/tasks.oracle.json").read_bytes())
    by_id = {t["task_id"]: t for t in old}
    events = [json.loads(x) for x in (HERE / "results/observed-agent-train/visible_events.jsonl").read_bytes().splitlines()]
    rows = admit(events, old, hashlib.sha256((HERE / "task_tool.py").read_bytes()).hexdigest(), "teacher_train")["admitted"]
    if len(rows) != 64 or canonical(rows) != canonical(json.loads((args.previous / "ADMISSION_ROWS.json").read_bytes())["admitted"]):
        raise ValueError("visible training lineage changed")
    training = [{**r, "instruction": by_id[r["task_id"]]["instruction"]} for r in rows]
    original = json.loads((args.previous / "CHAIN_ADMISSION_SOURCE_BOUND.json").read_bytes())
    table = derive_triggers(training, [t for t in old if t["split"] == "parent"])
    write(args.output / "TRIGGERS.json", table)
    spec = {"profile": "hepta.training-derived-feature-expansion.v3", "old_semantics": original["semantic_pins"],
            "old_encoder": original["parent"]["encoder_digest"], "trigger_table_sha256": digest(table),
            "feature_rule": "old64-plus8-exclusive-literal-ngrams-q24-without-joint-renormalization",
            "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    encoder = digest({"encoder": spec})
    parent = lift(original["parent"], encoder, reader)
    x = np.array([r["features_q24"] + [Q24] for r in rows], dtype=np.float64) / Q24
    y = np.array([r["targets_q24"] for r in rows], dtype=np.float64) / Q24
    h = np.array([extension(t["instruction"], table) for t in training], dtype=np.float64) / Q24
    residual = y - x @ coefficients(original["parent"])
    start = time.perf_counter_ns()
    matrix, rhs = h.T @ h + .1 * np.eye(8), h.T @ residual
    b = np.linalg.solve(matrix, rhs)
    fit_ns = time.perf_counter_ns() - start
    candidate = dict(parent)
    candidate["generation"] = 2
    candidate["weights_q24"] = list(parent["weights_q24"])
    qb = q24(b.T)
    for action in range(8):
        candidate["weights_q24"][action*72+64:(action+1)*72] = qb[action].tolist()
    candidate["head_digest"] = reader.head_digest(candidate)
    reader.validate_head(candidate)
    write(args.output / "FIT_REPORT.json", {"training_rows": 64, "fitted_parameters": 64,
          "unchanged_old_parameters": 650, "lambda": .1, "fit_nanos": fit_ns,
          "matrix_condition_2": float(np.linalg.cond(matrix)), "max_normal_residual": float(np.max(np.abs(matrix @ b-rhs))),
          "extension_matrix_f64": b.tolist(), "squared_training_residual": float(np.sum((h @ b-residual)**2)),
          "training_extension_rows_q24": (h*Q24).astype(np.int64).tolist()})
    write(args.output / "parent.snapshot.json", parent)
    write(args.output / "candidate.snapshot.json", candidate)
    write(args.output / "FROZEN_MODELS.json", {"parent": digest(parent), "candidate": digest(candidate), "feature_spec": spec})
    previous_tasks = old + json.loads((args.v2_preparation / "tasks.oracle.json").read_bytes())
    tasks = new_tasks(previous_tasks, table)
    write(args.output / "tasks.oracle.json", tasks)
    write(args.output / "FREEZE.json", {"seed": 271229, "tasks_sha256": digest(tasks), "feature_spec": spec,
          "protocol_sha256": hashlib.sha256((HERE / "FEATURE_EXPANSION_PROTOCOL_V3.md").read_bytes()).hexdigest(),
          "model_sha256": {"parent": digest(parent), "candidate": digest(candidate)}, "evaluated_before_freeze": False})
    records = reference_receipts(tasks, args.output)
    evaluation, next_use = [], []
    for task in tasks:
        row = {**records[task["task_id"]], "features_q24": task["features_q24"],
               "feature_digest": reader.feature_digest(task["features_q24"]), "expected_action_id": task["expected_action"]}
        if task["split"] == "next_use":
            next_use.append(row)
        else:
            row["partition"] = task["split"]
            evaluation.append(row)
    admission = {**original, "operation_id": "native-head:tool-v3:local-feature-expansion",
                 "parent": parent, "candidate": candidate, "evaluation_rows": evaluation, "next_use_rows": next_use,
                 "semantic_pins": {"feature_schema_digest": digest(spec),
                    "normalization_digest": digest(spec["feature_rule"]),
                    "target_units_digest": original["semantic_pins"]["target_units_digest"]}}
    reader.validate_admission(admission)
    write(args.output / "ADMISSION.json", admission)
    write(args.output / "ADMISSION_PIN.json", {"sha256": hashlib.sha256((args.output / "ADMISSION.json").read_bytes()).hexdigest()})
    controls = native_controls(args, reader, original, admission, tasks)
    lexical = lexical_control(tasks)
    lexical["profile"] = "hepta.predeclared.lexical-control.v3"
    write(args.output / "KEYWORD_BASELINE.json", lexical)
    print(json.dumps({"candidate_head": candidate["head_digest"], "fit_nanos": fit_ns,
                      "controls": controls, "lexical_scores": lexical["scores"]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("previous", "v2-preparation", "chain-repo", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    prepare(parser.parse_args())
