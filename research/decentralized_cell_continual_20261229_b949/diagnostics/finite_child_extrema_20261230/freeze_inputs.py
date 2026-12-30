"""Construct the preregistered rational controls without importing a candidate."""
import argparse
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument("--prior-input", type=Path, default=HERE.parent / "finite_child_moment_gate_20261230/CONTROLS_INPUT.json")
old = parser.parse_args().prior_input
raw = old.read_bytes()
assert hashlib.sha256(raw).hexdigest() == "85e9193c0429e0156ad002271ae1689ea8763ef4123d69be244108c8893b5c6c"
cases = json.loads(raw)["gate_cases"]
for row in cases:
    row["fee"] = ["0", "0"]
cases += [
    {"id": "S01", "support": ["-4", "0"], "box": ["-2", "-2", "4", "8"], "fee": ["0", "0"], "compatible": True},
    {"id": "S02", "support": ["-3", "-1"], "box": ["-2", "-2", "4", "9"], "fee": ["0", "1/32"], "compatible": True},
    {"id": "S03", "support": ["-4", "-2", "0"], "box": ["-3", "-3", "9", "12"], "fee": ["1/96", "1/96"], "compatible": True},
    {"id": "S04", "support": ["-4", "0"], "box": ["-4", "0", "4", "4"], "fee": ["0", "0"], "compatible": True},
    {"id": "S05", "support": ["-4", "-1"], "box": ["-4", "0", "0", "2"], "fee": ["0", "0"], "compatible": True},
    {"id": "S06", "support": ["-4", "-1"], "box": ["-4", "0", "2", "10"], "fee": ["0", "1/32"], "compatible": True},
    {"id": "S07", "support": ["-1/2", "-4", "-3", "-2", "-1", "-7/2", "-5/2", "-3/2"], "box": ["-4", "0", "0", "16"], "fee": ["0", "0"], "compatible": True},
    {"id": "S08", "support": ["-1/8", "-1/8"], "box": ["-4", "0", "0", "16"], "fee": ["0", "0"], "compatible": True},
    {"id": "S09", "support": ["-1/" + str(2**255 - 1)], "box": ["-1", "0", "0", "1"], "fee": ["0", "0"], "compatible": True},
    {"id": "S10", "support": [str(-(2**255 - 1)) + "/" + str(2**254 + 1), "-1/" + str(2**255 - 1), "0"], "box": ["-4", "0", "1/3", "7/3"], "fee": ["0", "1/32"], "compatible": True},
]


def leaf(value, payoff=None):
    return {"critic": value, "terminal": payoff or [value, value], "actions": []}


def action(name, children, probabilities, box, fee=None):
    return {"name": name, "children": children, "probabilities": probabilities,
            "box": box, "fee": fee or ["0", "0"]}


def internal(value, actions):
    return {"critic": value, "terminal": None, "actions": actions}


choice = {"id": "T02", "maximum_depth": 1, "policy": None,
    "nodes": [internal("-3/2", [action("finite-law", [1, 2], ["1/4", "3/4"], ["-4", "0", "4", "4"]),
                               action("deterministic", [3], ["1"], ["-3/2", "-3/2", "9/4", "9/4"])]),
              leaf("-4"), leaf("0"), leaf("-3/2")],
    "expected_original_policy": [1, None, None, None],
    "expected_finite_policy": [0, None, None, None]}
supplied = json.loads(json.dumps(choice))
supplied.update(id="T03", policy=[1, None, None, None],
                expected_finite_policy=[1, None, None, None])
trees = [
    {"id": "T01", "maximum_depth": 1, "policy": None,
     "nodes": [internal("-2", [action("two", [1, 2], ["1/2", "1/2"], ["-2", "-2", "4", "8"])]), leaf("-4"), leaf("0")],
     "expected_original_policy": [0, None, None], "expected_finite_policy": [0, None, None]},
    choice, supplied,
    {"id": "T04", "maximum_depth": 2, "policy": None,
     "nodes": [internal("-1/2", [action("mixed", [1, 3], ["1/2", "1/2"], ["-1/2", "0", "0", "1/4"])]),
               leaf("0"), leaf("-1"), internal("-1/2", [action("deep", [2], ["1"], ["-4", "0", "1", "1"])])],
     "expected_original_policy": [0, None, None, 0], "expected_finite_policy": [0, None, None, 0]},
    {"id": "T05", "maximum_depth": 1, "policy": None,
     "nodes": [internal("-1/2", [action("tie-first", [1], ["1"], ["-1", "-1", "1", "1"]),
                                  action("tie-second", [2], ["1"], ["-1", "-1", "1", "1"])]), leaf("-1"), leaf("-1")],
     "expected_original_policy": [0, None, None], "expected_finite_policy": [0, None, None]},
]
data = {"schema": "hepta.finite-child-extrema-inputs.v1", "direct_cases": cases, "trees": trees,
        "retained_call_controls": ["unknown_moment", "stale_critic", "unselected_incompatible", "late_deadline", "finite_segment_work_cap"],
        "comparison": "same supplied box and actual children; continuum baseline ignores finite child support",
        "reference_decimal_digits": 110, "containment_tolerance": "1e-70", "directed_slack": "1e-45",
        "strict_width_threshold": "1e-30", "native_runs": 0, "model_forwards": 0, "training_runs": 0}
with (HERE / "INPUTS.json").open("x") as stream:
    json.dump(data, stream, sort_keys=True, indent=2)
    stream.write("\n")
print(json.dumps({"direct_cases": len(cases), "compatible": sum(x["compatible"] for x in cases),
                  "tree_cases": len(trees), "input_sha256": hashlib.sha256((HERE / "INPUTS.json").read_bytes()).hexdigest()}))
