"""One frozen algebraic qualification; no model construction or inference."""

import hashlib
import itertools
import json
from pathlib import Path
import sys

from mixture_effects import effect_intervals, rational

ROOT = Path(__file__).parent


def read(name):
    return json.loads((ROOT / name).read_text())


def identify(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def reference(row, weights, memory):
    total = rational(0)
    for channel, weight in zip(memory, row, strict=True):
        mean = sum(
            (rational(a) * rational(b) for a, b in zip(channel, weights, strict=True)),
            rational(0),
        )
        total += rational(weight) * (2 * mean - 1)
    return total


def serialize(intervals):
    return [
        {key: str(value) if key != "protected" else value for key, value in row.items()}
        for row in intervals
    ]


def main():
    output = Path(sys.argv[1])
    output.mkdir(parents=True, exist_ok=False)
    protocol = read("PROTOCOL.json")
    inputs = read("INPUTS.json")
    sources = {name: identify(ROOT / name) for name in protocol["source_files"]}
    assert sources["INPUTS.json"] == protocol["input_identity"]
    (output / "INPUTS_BEFORE.json").write_text(json.dumps(sources, indent=2) + "\n")
    records = []
    old = protocol["vertex_profiles"]["old"]
    rows = protocol["vertex_rows"]
    checked = 0
    for label, new in protocol["vertex_profiles"]["children"].items():
        intervals = effect_intervals(rows, old, new, lower=0, upper=1)
        ranges = [[] for _ in rows]
        for vertex in itertools.product((0, 1), repeat=8):
            memory = [vertex[2 * i:2 * i + 2] for i in range(4)]
            for i, row in enumerate(rows):
                difference = reference(row, new, memory) - reference(row, old, memory)
                assert intervals[i]["minimum"] <= difference <= intervals[i]["maximum"]
                ranges[i].append(difference)
                checked += 1
        for interval, values in zip(intervals, ranges, strict=True):
            assert min(values) == interval["minimum"] and max(values) == interval["maximum"]
            assert interval["protected"] == all(x == 0 for x in values)
        records.append({"kind": "exhaustive_vertices", "name": label,
                        "vertices": 256, "rows": len(rows), "intervals": serialize(intervals)})
    assert checked == protocol["expected_vertex_row_checks"]
    expected_protected = [i for i in range(28) if not 4 <= i < 8]
    for child in inputs["children"]:
        ideal = effect_intervals(inputs["memory_rows"], inputs["parent_weights"],
                                 child["memory_weights"], lower=0, upper=1)
        runtime = effect_intervals(inputs["memory_rows"], inputs["parent_weights"],
                                   child["memory_weights"], lower=inputs["state_lower_literal"],
                                   upper=inputs["state_upper_literal"])
        protected = [i for i, row in enumerate(runtime) if row["protected"]]
        assert protected == expected_protected
        witness = next(x for x in inputs["existing_witnesses"] if x["name"] == child["name"])
        for i, observed in enumerate(witness["actual_output_difference"]):
            exact = rational(observed)
            assert runtime[i]["minimum"] <= exact <= runtime[i]["maximum"]
            if i in expected_protected:
                assert exact == 0 and runtime[i]["minimum"] == runtime[i]["maximum"] == 0
        bound = protocol["actual_memory_intervals"][child["name"]]
        for i in range(4, 8):
            assert ideal[i]["minimum"] == rational(bound[0])
            assert ideal[i]["maximum"] == rational(bound[1])
            assert rational(witness["actual_output_difference"][i]) == ideal[i]["maximum"]
        records.append({"kind": "actual_stored_model", "name": child["name"],
                        "identity": child["model_identity"], "protected_rows": protected,
                        "unit_box": serialize(ideal), "runtime_box": serialize(runtime)})
    after = {name: identify(ROOT / name) for name in protocol["source_files"]}
    (output / "INPUTS_AFTER.json").write_text(json.dumps(after, indent=2) + "\n")
    assert sources == after
    (output / "TRACE.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records))
    result = {
        "schema": "hepta.mixture-effect-qualification.v1", "passed": True,
        "vertex_profiles": 3, "vertices_per_profile": 256, "rows_per_vertex": 3,
        "exact_vertex_row_checks": checked, "tightness_comparisons": 9,
        "stored_model_children": 2, "outputs_per_child": 28,
        "exact_protected_rows": expected_protected,
        "existing_witness_output_comparisons": 56,
        "existing_witnesses_reused": True, "new_model_forwards": 0,
        "new_model_constructions": 0, "new_numpy_imports": 0,
        "source_before_after_equal": True,
        "scope": "exact coefficient algebra on declared boxes; common state only",
        "floating_point_roundoff_bound": False, "reachable_history_lower_bound": False,
        "model_adopted": False, "closed_loop_task_retention": False,
        "state_box_lower_exact": str(rational(inputs["state_lower_literal"])),
        "state_box_upper_exact": str(rational(inputs["state_upper_literal"])),
    }
    (output / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()

