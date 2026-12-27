"""Synthetic shared-feature task streams; held-out records never enter fit_stream."""
import random
import time

from memory_math import feature_numerators
from t7_contract import CONTEXT_QUARTERS, ORDER, TASKS, append, file_identity, save, sync

POPULATION = [(u, v) for u in range(-4, 5) for v in range(-4, 5) if u or v]
WEIGHT_CHOICES = [-4, -3, -2, 2, 3, 4]


def _rows(seed, task, context, points, split, weights, noise_seed):
    noise = random.Random(noise_seed)
    result = []
    for index, (u, v) in enumerate(points):
        x32 = feature_numerators(u, v, context)
        clean512 = sum(w * x for w, x in zip(weights, x32))
        sign = -1 if noise.getrandbits(1) == 0 else 1
        result.append({"id": f"{seed}:{task}:{split}:{index}", "task": task, "split": split,
                       "u8": u, "v8": v, "context_quarter": context, "x32": x32,
                       "y512": clean512 + 16 * sign})
    return result


def make_family(seed, protocol):
    """Called only after freeze; data generation necessarily knows the target."""
    root_rng = random.Random(seed)
    weights = [root_rng.choice(WEIGHT_CHOICES) for _ in range(4)]
    train, select, evaluation = {}, {}, {}
    rng = protocol["rng"]
    for index, (task, context) in enumerate(zip(TASKS, CONTEXT_QUARTERS)):
        derived = seed * rng["task_seed_stride"] + index
        points = list(POPULATION)
        random.Random(rng["feature_seed_offset"] + derived).shuffle(points)
        train[task] = _rows(seed, task, context, points[:32], "Train", weights,
                            rng["train_noise_seed_offset"] + derived)
        select[task] = _rows(seed, task, context, points[32:40], "Select", weights,
                             rng["select_noise_seed_offset"] + derived)
        evaluation[task] = _rows(seed, task, context, points[40:72], "Evaluation", weights,
                                 rng["evaluation_noise_seed_offset"] + derived)
        queries = [tuple(row["x32"]) for row in train[task] + select[task] + evaluation[task]]
        if len(queries) != 72 or len(set(queries)) != 72:
            raise AssertionError("Split queries overlap")
    visits = {task: 0 for task in TASKS}
    blocks = []
    for number, task in enumerate(ORDER):
        visit = visits[task]
        blocks.append({"block": number, "task": task, "visit": visit + 1,
                       "train": train[task][16 * visit:16 * (visit + 1)],
                       "new_select": select[task] if visit == 0 else []})
        visits[task] += 1
    return ({"seed": seed, "blocks": blocks}, {"seed": seed, "tasks": evaluation},
            {"seed": seed, "true_weights_numerator": weights, "true_weights_denominator": 16,
             "conditional_target": "dot(w, (u, v, c*u, c*v)); observation noise independent +/-1/32",
             "queries_per_task": 80, "unused_queries_per_task": 8})


def validate_training_family(family):
    if set(family) != {"seed", "blocks"} or len(family["blocks"]) != 8:
        raise ValueError("Expected only training stream fields")
    seen_ids, visits = set(), {}
    for number, block in enumerate(family["blocks"]):
        task = ORDER[number]
        visits[task] = visits.get(task, 0) + 1
        if (block["block"] != number or block["task"] != task or block["visit"] != visits[task]
                or len(block["train"]) != 16 or len(block["new_select"]) != (8 if visits[task] == 1 else 0)):
            raise ValueError("Task order, presentation budget or Select arrival differs")
        for split, rows in (("Train", block["train"]), ("Select", block["new_select"])):
            for row in rows:
                if (row["task"] != task or row["split"] != split or row["id"] in seen_ids
                        or row["x32"] != feature_numerators(row["u8"], row["v8"], row["context_quarter"])
                        or row["context_quarter"] != CONTEXT_QUARTERS[TASKS.index(task)]
                        or type(row["y512"]) is not int or abs(row["y512"]) > 240):
                    raise ValueError("Malformed or repeated stream example")
                seen_ids.add(row["id"])
    return family


def replay_batch(block_number, step, current, buffers, current_task):
    """Same bounded query schedule for every arm; no outcome-dependent sampling."""
    if step not in (0, 1) or len(current) != 16:
        raise ValueError("Frozen consolidation batch differs")
    current_part = current[4 * step:4 * (step + 1)]
    other_tasks = [task for task in TASKS if task != current_task and task in buffers]
    if not other_tasks:
        return current_part + current[8 + 4 * step:12 + 4 * step], [True] * 8
    if any(len(buffers[task]) != 4 for task in other_tasks):
        raise ValueError("Prior-task replay buffer differs")
    pool = [buffers[task][index] for index in range(4) for task in other_tasks]
    offset = 8 * block_number + 4 * step
    old_part = [pool[(offset + j) % len(pool)] for j in range(4)]
    return current_part + old_part, [True] * 4 + [False] * 4


def write_data(output, protocol):
    cpu, wall = time.process_time(), time.perf_counter()
    paths = [output / name for name in ("TRAIN_SELECT.jsonl", "EVALUATION.jsonl", "GENERATOR_PROVENANCE.jsonl")]
    with paths[0].open("xb") as training, paths[1].open("xb") as evaluation, paths[2].open("xb") as provenance:
        for seed in protocol["replicate_seeds"]:
            fit_rows, eval_rows, truth = make_family(seed, protocol)
            validate_training_family(fit_rows)
            append(training, fit_rows)
            append(evaluation, eval_rows)
            append(provenance, truth)
        for stream in (training, evaluation, provenance):
            sync(stream)
    receipt = {"schema": "hepta.cell.T7.data.v1", "families": 24, "tasks_per_family": 4,
               "unique_train_rows": 3072, "select_rows": 768, "evaluation_rows": 3072,
               "files": {path.name: file_identity(path) for path in paths},
               "cpu_seconds": time.process_time() - cpu, "wall_seconds": time.perf_counter() - wall,
               "independent_data_custodian": False, "learning_has_run": False,
               "scope": "Generator writes all splits; fit_stream receives only successive Train/Select blocks"}
    save(output / "DATA_RECEIPT.json", receipt)
    return receipt
