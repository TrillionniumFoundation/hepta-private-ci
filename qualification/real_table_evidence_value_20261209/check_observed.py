"""Independent postprocessing audit of the actual read and next-token records."""
import csv
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESULT, SCORES = map(Path, sys.argv[1:])
read = lambda name: json.loads(name.read_text())
tasks = read(ROOT / "tasks.json")
cases = {row["id"]: row for row in read(SCORES / "per_case.json")}
observed = [json.loads(line) for line in (RESULT / "observations.jsonl").read_text().splitlines()]
events = [json.loads(line) for line in (RESULT / "operations.jsonl").read_text().splitlines()]
assert [(entry["id"],entry["stage"]) for entry in events if entry.get("event") == "begin"] == [(entry["id"],entry["stage"]) for entry in events if entry.get("event") == "done"]
assert len([entry for entry in events if entry.get("event") == "done"]) == 240
with (ROOT / "source/penguins.csv").open() as stream:
    table = dict(enumerate(csv.DictReader(stream), 1))
token_ids = {k: v[0] for k,v in read(RESULT / "environment.json")["allowed_token_ids"].items()}
summary = read(SCORES / "summary.json")["test"]
correct_counts = Counter()
decisions = {}
tie_cases = []
for task, observation in zip(tasks, observed, strict=True):
    assert task["id"] == observation["id"]
    options, field = task["options"], task["field"]
    values = {i:float(table[i][field]) for i in options}
    optimum = (max if task["direction"] == "largest" else min)(values.values())
    winners = [i for i, value in values.items() if value == optimum]
    correct = "ABCD"[options.index(min(winners))]
    row = cases[task["id"]]
    assert correct == row["truth"]
    for key, expected_fields, ids in [
        ("initial_tool", ["bill_length_mm","bill_depth_mm","flipper_length_mm","body_mass_g"], task["visible"]),
        ("optional_tool", [field], task["rows"]),
    ]:
        expected = [[i, *[float(table[i][f]) for f in expected_fields]] for i in sorted(ids)]
        assert expected == observation[key]["rows"]
    if task["split"] != "test":
        continue
    if len(winners) > 1:
        tie_cases.append(task["id"])
    for key in ("initial","gate","after"):
        stage = observation[key]
        assert hashlib.sha256(stage["prompt"].encode()).hexdigest() == stage["context_sha256"]
        scores = stage["scores"]
        chosen = max(range(len(scores)), key=lambda i: scores[i])
        assert stage["allowed"][chosen] == stage["choice"]
        top_matches = int(stage["unrestricted_top_token"] == token_ids[stage["choice"]])
        mass = stage["allowed_probability_mass"]
        assert math.isfinite(mass) and 0 <= mass <= 1.000001
        decisions.setdefault(key, []).append((top_matches, mass))
    for policy, use in row["selections"].items():
        correct_counts[policy] += (observation["after" if use else "initial"]["choice"] == correct)
assert dict(correct_counts) == {k: p["correct"] for k,p in summary["policies"].items()}
result = {"cases": len(tasks), "actual_records":len(observed),"heldout_cases":32,
          "heldout_tied_truths":tie_cases,"confirmed_policy_correct_counts":dict(correct_counts),
          "heldout_constrained_tokens":{}}
for stage, rows in decisions.items():
    masses = sorted(x[1] for x in rows)
    result["heldout_constrained_tokens"][stage] = {
        "unrestricted_argmax_equals_selected_label": sum(x[0] for x in rows),
        "restricted_set_mean_probability_mass": sum(masses)/len(masses),
        "restricted_set_median_probability_mass": (masses[15]+masses[16])/2}
(SCORES / "independent_output_audit.json").write_text(json.dumps(result, indent=2,sort_keys=True)+"\n")
print(json.dumps(result, sort_keys=True))
