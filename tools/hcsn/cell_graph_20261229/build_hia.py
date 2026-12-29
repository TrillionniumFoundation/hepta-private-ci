"""Build a bounded HIA affine error-propagation primitive and frozen cases."""

import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import random


STATE_MAX = (1 << 32) - 1
NOISE_MAX = (1 << 30) - 1
WEIGHT_SCALE = 1 << 16
GAIN_MAX = 3 * WEIGHT_SCALE // 4


def reference(arguments):
    """Independent exact rational specification, including observable traps."""
    if len(arguments) != 5 or any(type(x) is not int for x in arguments):
        raise ValueError("five integer words required")
    x, y, a, b, noise = arguments
    if (any(x < 0 or x >= 1 << 64 for x in arguments)
            or x > STATE_MAX or y > STATE_MAX or a + b > GAIN_MAX
            or noise > NOISE_MAX):
        return {"status": "trapped"}
    exact = Fraction(a, WEIGHT_SCALE) * x + Fraction(b, WEIGHT_SCALE) * y
    rounded = -(-exact.numerator // exact.denominator)
    return {"status": "returned", "values": [rounded + noise]}


def core_program():
    params = [{"name": name, "type": "u64"} for name in ("x", "y", "a", "b", "noise")]
    operations = []
    for name, value in (("state_limit", STATE_MAX), ("gain_limit", GAIN_MAX),
                        ("noise_limit", NOISE_MAX), ("round_up", WEIGHT_SCALE - 1),
                        ("shift", 16)):
        operations.append({"op": "const", "args": [],
                           "out": [{"name": name, "type": "u64"}],
                           "attrs": {"value": value}})
    for opcode, args, output in (
        ("sub", ["state_limit", "x"], "check_x"),
        ("sub", ["state_limit", "y"], "check_y"),
        ("sub", ["noise_limit", "noise"], "check_noise"),
        ("add", ["a", "b"], "weight_sum"),
        ("sub", ["gain_limit", "weight_sum"], "check_gain"),
        ("mul", ["a", "x"], "left"),
        ("mul", ["b", "y"], "right"),
        ("add", ["left", "right"], "weighted_sum"),
        ("add", ["weighted_sum", "round_up"], "rounded_numerator"),
        ("shr", ["rounded_numerator", "shift"], "contracted"),
        ("add", ["contracted", "noise"], "answer"),
    ):
        operations.append({"op": f"int.{opcode}.checked", "args": args,
                           "out": [{"name": output, "type": "u64"}], "attrs": {}})
    return {"schema": "hepta.hia.program.v8", "module": "cell_graph_gain_v1",
            "functions": [{"name": "cell_gain_step", "params": params,
                           "returns": ["u64"], "effects": ["trap"], "entry": "entry",
                           "blocks": [{"id": "entry", "params": params,
                                       "ops": operations,
                                       "term": {"op": "ret", "values": ["answer"]}}]}]}


def workload():
    """512 fixed cases: boundary products, ceil edges, random and invalid words."""
    rows = []
    for x in (0, 1, 65535, 65536, STATE_MAX):
        for y in (0, 1, STATE_MAX):
            for a, b in ((0, 0), (GAIN_MAX, 0), (0, GAIN_MAX), (32768, 16384)):
                for noise in (0, NOISE_MAX):
                    rows.append([x, y, a, b, noise])
    rows.extend([
        [STATE_MAX + 1, 0, 1, 0, 0], [0, STATE_MAX + 1, 0, 1, 0],
        [0, 0, GAIN_MAX + 1, 0, 0], [0, 0, 0, GAIN_MAX + 1, 0],
        [0, 0, 32768, 16385, 0], [0, 0, 0, 0, NOISE_MAX + 1],
        [(1 << 64) - 1, 0, 0, 0, 0], [0, (1 << 64) - 1, 0, 0, 0],
        [0, 0, (1 << 64) - 1, 1, 0], [0, 0, 1, (1 << 64) - 1, 0],
        [0, 0, 0, 0, (1 << 64) - 1],
        [1, 0, 1, 0, 0], [65535, 0, 1, 0, 0], [65536, 0, 1, 0, 0],
    ])
    rng = random.Random(2026122907)
    while len(rows) < 512:
        a = rng.randrange(GAIN_MAX + 1)
        b = rng.randrange(GAIN_MAX - a + 1)
        rows.append([rng.randrange(STATE_MAX + 1), rng.randrange(STATE_MAX + 1),
                     a, b, rng.randrange(NOISE_MAX + 1)])
    return {"schema": "hepta.hia.agent.workload.v1", "warmup_iterations": 0,
            "repetitions": 1,
            "cases": [{"function": "cell_gain_step", "arguments": row,
                       "expected": reference(row)} for row in rows]}


def build(output):
    output.mkdir(parents=True, exist_ok=False)
    documents = {
        "gain_step.core.json": core_program(), "workload.json": workload(),
        "objective.json": {
            "schema": "hepta.hia.agent.objective.v1", "allow_unchanged": True,
            "metric": "artifact_bytes", "min_improvement_ratio": 0,
            "required_claims": ["core_admission", "behavior_equivalence",
                                "encoding_check", "lowering_refinement"]},
        "cost_policy.json": {
            "schema": "hepta.hia.agent.cost-policy.v1", "expected_invocations": "0",
            "external_costs": {"discovery_wall_ns": None, "model_tokens": None,
                               "model_wall_ns": None}, "external_costs_complete": False},
    }
    identity = {}
    for name, document in documents.items():
        data = (json.dumps(document, sort_keys=True, separators=(",", ":"),
                           allow_nan=False) + "\n").encode()
        (output / name).write_bytes(data)
        identity[name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    (output / "SOURCE_MANIFEST.json").write_text(
        json.dumps({"schema": "hepta.cell.gain-hia-inputs.v1", "files": identity,
                    "builder_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    "scope": "primitive correctness; no latency or RSI improvement claim"},
                   indent=2) + "\n")
    return identity


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(build(args.output), indent=2))
