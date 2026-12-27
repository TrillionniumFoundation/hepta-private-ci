"""Fixed task generation, label-free feature map, and independent reference."""
import hashlib
import json
import math
from pathlib import Path
import random
import re

ACTIONS = ("sum", "product", "range", "mean", "median", "count_positive",
           "count_unique", "sorted")
Q24 = 1 << 24
WIDTH = 64
SEED = 271227
ALIASES = ("total", "multiply", "span", "average", "middle",
           "strictly above zero", "distinct", "ascending")
TEMPLATES = {
    "parent": ["Compute {a} of these numbers.", "Return the {a} of the list.",
               "I need {a} for this array.", "Please obtain {a} from the values."],
    "teacher_train": ["What is the {b} of these values?", "Give the {b} for the list.",
                      "Please calculate the {b} here.", "Find the {b} using these numbers.",
                      "For this array return its {b}.", "Tell me the {b} of this input.",
                      "I require the {b} for these entries.", "Determine the {b} from this array."],
    "future": ["Report the {b} for the supplied numbers.", "The requested quantity is {b}.",
               "Can you produce the {b} of these entries?", "Work out their {b}."],
    "retention": ["Compute {a} for this new list.", "Please return {a} for these entries."],
    "next_use": ["Evaluate the {b} on the attached data.", "Now obtain the {b} for these figures."],
    "smoke": ["Please run {a} on this sample."],
}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def features(instruction):
    tokens = re.findall(r"[a-z_]+", instruction.lower())
    grams = tokens + [a + " " + b for a, b in zip(tokens, tokens[1:])]
    vector = [0] * WIDTH
    for gram in grams:
        key = hashlib.sha256(("hepta-tool-text-v1\0" + gram).encode()).digest()
        vector[int.from_bytes(key[:4], "big") % WIDTH] += 1 if key[4] & 1 else -1
    norm = math.sqrt(sum(x * x for x in vector))
    return [round(Q24 * x / norm) if norm else 0 for x in vector]


def reference(action, values):
    # Deliberately independent of task_tool.execute, math.prod and statistics.
    ordered = list(values)
    for i in range(1, len(ordered)):
        item, j = ordered[i], i - 1
        while j >= 0 and ordered[j] > item:
            ordered[j + 1] = ordered[j]
            j -= 1
        ordered[j + 1] = item
    total, product, positives, unique = 0, 1, 0, []
    for value in values:
        total += value
        product *= value
        positives += int(value > 0)
        if value not in unique:
            unique.append(value)
    if action == "sum":
        return total
    if action == "product":
        return product
    if action == "range":
        return ordered[-1] - ordered[0]
    if action == "mean":
        return {"numerator": total, "denominator": len(values)}
    if action == "median":
        middle = len(ordered) // 2
        return ordered[middle] if len(ordered) % 2 else (ordered[middle - 1] + ordered[middle]) / 2
    if action == "count_positive":
        return positives
    if action == "count_unique":
        return len(unique)
    if action == "sorted":
        return ordered
    raise ValueError("unknown action")


def build_tasks():
    rng = random.Random(SEED)
    seen_values, tasks = set(), []
    for split, templates in TEMPLATES.items():
        for index, action in enumerate(ACTIONS):
            for template_index, template in enumerate(templates):
                while True:
                    values = [rng.randint(-9, 13) for _ in range(rng.randint(5, 11))]
                    if tuple(values) not in seen_values:
                        seen_values.add(tuple(values))
                        break
                instruction = template.format(a=action, b=ALIASES[index])
                # Grammar clarifications are fixed before capture and scoring.
                if action == "count_positive" and split not in ("parent", "retention", "smoke"):
                    instruction += " Return how many entries meet this condition."
                elif action == "count_unique" and split not in ("parent", "retention", "smoke"):
                    instruction += " Return the number of different values."
                elif action == "sorted" and split not in ("parent", "retention", "smoke"):
                    instruction += " Return the whole list in that order."
                task_id = f"tool-v1-{split}-{index}-{template_index}"
                tasks.append({"task_id": task_id, "split": split,
                              "cluster_id": f"tool-v1-{split}-template-{template_index}",
                              "instruction": instruction, "values": values,
                              "expected_action": action, "expected_result": reference(action, values),
                              "features_q24": features(instruction)})
    return tasks


def freeze(destination):
    destination.mkdir(parents=True, exist_ok=True)
    tasks = build_tasks()
    source = Path(__file__).resolve().parent
    manifest = {"profile": "hepta.controlled-trajectory.freeze.v1", "seed": SEED,
                "actions": ACTIONS, "feature_width": WIDTH, "lambda": 0.1,
                "parent_generation": 1, "candidate_generation": 2,
                "tasks_sha256": digest(tasks),
                "source_files": {name: hashlib.sha256((source / name).read_bytes()).hexdigest()
                                 for name in ("task_domain.py", "task_tool.py", "PROTOCOL.md")}}
    (destination / "tasks.oracle.json").write_bytes(canonical(tasks) + b"\n")
    (destination / "FREEZE.json").write_bytes(canonical(manifest) + b"\n")
    for split in ("smoke", "teacher_train"):
        public = [{k: t[k] for k in ("task_id", "instruction", "values")}
                  for t in tasks if t["split"] == split]
        (destination / f"{split}.public.json").write_bytes(canonical(public) + b"\n")
    return manifest


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    print(json.dumps(freeze(parser.parse_args().destination), indent=2))
