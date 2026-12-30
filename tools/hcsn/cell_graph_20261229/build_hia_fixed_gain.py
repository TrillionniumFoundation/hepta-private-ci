"""Build a fixed-gain HIA primitive with independently checked quotient witnesses.

This is a new six-word ABI, not a repair of the general affine candidate. The
caller supplies qx and qy; the primitive verifies their uniqueness before use.
"""

import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import random


STATE_MAX = (1 << 32) - 1
QUOTIENT_MAX = STATE_MAX // 8
NOISE_MAX = (1 << 30) - 1
WORD_MAX = (1 << 64) - 1
PARAMETERS = ("x", "y", "qx", "qy", "mode", "noise")
FUNCTION = "cell_fixed_gain_step"


def reference(arguments):
    """Exact rational oracle; division checks witnesses without using the Core."""
    if len(arguments) != 6 or any(type(word) is not int for word in arguments):
        raise ValueError("six integer words required")
    x, y, qx, qy, mode, noise = arguments
    if (any(word < 0 or word > WORD_MAX for word in arguments)
            or x > STATE_MAX or y > STATE_MAX or noise > NOISE_MAX
            or mode not in (0, 1) or qx != x // 8 or qy != y // 8):
        return {"status": "trapped"}
    coefficients = ((Fraction(1, 2), Fraction(1, 4)),
                    (Fraction(5, 8), Fraction(1, 8)))[mode]
    exact = coefficients[0] * x + coefficients[1] * y
    rounded = -(-exact.numerator // exact.denominator)
    return {"status": "returned", "values": [rounded + noise]}


def core_program():
    params = [{"name": name, "type": "u64"} for name in PARAMETERS]
    operations = []

    def op(opcode, args, output, typ="u64", attrs=None):
        operations.append({"op": opcode, "args": args,
                           "out": [{"name": output, "type": typ}],
                           "attrs": {} if attrs is None else attrs})

    for name, value in (("state_limit", STATE_MAX), ("quotient_limit", QUOTIENT_MAX),
                        ("noise_limit", NOISE_MAX), ("zero", 0), ("one", 1),
                        ("two", 2), ("four", 4), ("seven", 7), ("eight", 8),
                        ("sixteen", 16), ("twenty_four", 24),
                        ("thirty_two", 32), ("forty", 40)):
        op("const", [], name, attrs={"value": value})
    # These guards precede every multiplication. In particular, unchecked
    # q*8 cannot wrap to a plausible residual when the witness is malicious.
    for limit, value in (("state_limit", "x"), ("state_limit", "y"),
                         ("quotient_limit", "qx"), ("quotient_limit", "qy"),
                         ("one", "mode"), ("noise_limit", "noise")):
        op("int.sub.checked", [limit, value], "check_" + value)
    op("int.add.checked", ["four", "mode"], "a")
    op("int.sub.checked", ["two", "mode"], "b")
    for value, quotient, residue in (("x", "qx", "rx"), ("y", "qy", "ry")):
        op("int.mul.wrap", ["eight", quotient], value + "_base")
        op("int.sub.checked", [value, value + "_base"], residue)
        op("int.sub.checked", ["seven", residue], "check_" + residue)
    # All products now fit u64, so supported wrapping multiplication is exact.
    for coefficient, value, result in (("a", "qx", "left_base"),
                                        ("b", "qy", "right_base"),
                                        ("a", "rx", "left_remainder"),
                                        ("b", "ry", "right_remainder")):
        op("int.mul.wrap", [coefficient, value], result)
    op("int.add.checked", ["left_base", "right_base"], "base")
    op("int.add.checked", ["left_remainder", "right_remainder"], "numerator")
    # numerator is in [0,42]. Strict comparisons preserve zero and exact
    # multiples of eight: sum(numerator > 8*k, k=0..5) == ceil(numerator/8).
    thresholds = ("zero", "eight", "sixteen", "twenty_four", "thirty_two", "forty")
    for index, threshold in enumerate(thresholds):
        op("compare.gt", ["numerator", threshold], f"above_{index}", "bool")
        op("select", [f"above_{index}", "one", "zero"], f"unit_{index}")
    carry = "unit_0"
    for index in range(1, len(thresholds)):
        output = f"carry_{index}"
        op("int.add.checked", [carry, f"unit_{index}"], output)
        carry = output
    op("int.add.checked", ["base", carry], "rounded")
    op("int.add.checked", ["rounded", "noise"], "answer")
    if len(operations) > 64:
        raise ValueError("fixed-gain Core exceeds the installed operation budget")
    return {"schema": "hepta.hia.program.v8", "module": "cell_fixed_gain_v1",
            "functions": [{"name": FUNCTION, "params": params,
                           "returns": ["u64"], "effects": ["trap"], "entry": "entry",
                           "blocks": [{"id": "entry", "params": params,
                                       "ops": operations,
                                       "term": {"op": "ret", "values": ["answer"]}}]}]}


def workload():
    """512 distinct frozen cases, including malicious quotient-wrap aliases."""
    rows = []
    seen = set()

    def add(row):
        if tuple(row) not in seen:
            seen.add(tuple(row))
            rows.append(row)

    for mode in (0, 1):
        for x in range(8):
            for y in range(8):
                add([x, y, 0, 0, mode, 0])
        for x in (0, 1, 7, 8, 9, STATE_MAX - 7, STATE_MAX - 1, STATE_MAX):
            for y in (0, 7, 8, STATE_MAX):
                for noise in (0, NOISE_MAX):
                    add([x, y, x // 8, y // 8, mode, noise])
        for x, y in ((0, 0), (7, 7), (8, 8), (15, 16), (STATE_MAX, STATE_MAX)):
            for index in (2, 3):
                row = [x, y, x // 8, y // 8, mode, 0]
                row[index] += 1
                add(row)
                if row[index] > 1:
                    lower = list(row)
                    lower[index] -= 2
                    add(lower)
        for index, invalid in ((0, STATE_MAX + 1), (1, STATE_MAX + 1),
                               (0, WORD_MAX), (1, WORD_MAX), (4, 2), (4, WORD_MAX),
                               (5, NOISE_MAX + 1), (5, WORD_MAX)):
            row = [0, 0, 0, 0, mode, 0]
            row[index] = invalid
            add(row)
        for index in (2, 3):
            for invalid in (QUOTIENT_MAX + 1, 1 << 61, (1 << 61) + 1, WORD_MAX):
                row = [0, 0, 0, 0, mode, 0]
                row[index] = invalid
                add(row)
    rng = random.Random(2026122911)
    while len(rows) < 512:
        x, y = rng.randrange(STATE_MAX + 1), rng.randrange(STATE_MAX + 1)
        row = [x, y, x // 8, y // 8, rng.randrange(2), rng.randrange(NOISE_MAX + 1)]
        if len(rows) % 4 == 0:
            row[rng.choice((2, 3))] += 1
        add(row)
    if len(rows) != 512:
        raise ValueError("boundary cases exceed the frozen workload budget")
    return {"schema": "hepta.hia.agent.workload.v1", "warmup_iterations": 0,
            "repetitions": 1,
            "cases": [{"function": FUNCTION, "arguments": row,
                       "expected": reference(row)} for row in rows]}


def build(output):
    output.mkdir(parents=True, exist_ok=False)
    program = core_program()
    cases = workload()
    documents = {
        "fixed_gain.core.json": program, "workload.json": cases,
        "objective.json": {
            "schema": "hepta.hia.agent.objective.v1", "allow_unchanged": True,
            "metric": "artifact_bytes", "min_improvement_ratio": 0,
            "required_claims": ["core_admission", "behavior_equivalence",
                                "encoding_check", "lowering_refinement"]},
        "cost_policy.json": {
            "schema": "hepta.hia.agent.cost-policy.v1", "expected_invocations": "0",
            "external_costs": {"discovery_wall_ns": None, "model_tokens": None,
                               "model_wall_ns": None}, "external_costs_complete": False},
        "CONTRACT.json": {
            "schema": "hepta.cell.fixed-gain-witness-abi.v1", "function": FUNCTION,
            "parameters": list(PARAMETERS), "argument_type": "u64", "return_type": "u64",
            "bounds": {"state_max": STATE_MAX, "quotient_max": QUOTIENT_MAX,
                       "mode_max": 1, "noise_max": NOISE_MAX},
            "witness_contract": "qx=floor(x/8), qy=floor(y/8); each is checked before use",
            "mode_0": "ceil(x/2+y/4)+noise", "mode_1": "ceil(5*x/8+y/8)+noise",
            "invalid_words_or_witnesses": "trap",
            "scope": "new fixed-coefficient ABI; no general affine, Temporal V2, native execution or RSI claim"},
    }
    identity = {}
    for name, document in documents.items():
        data = (json.dumps(document, sort_keys=True, separators=(",", ":"),
                           allow_nan=False) + "\n").encode()
        (output / name).write_bytes(data)
        identity[name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    counts = {status: sum(row["expected"]["status"] == status for row in cases["cases"])
              for status in ("returned", "trapped")}
    manifest = {"schema": "hepta.cell.fixed-gain-hia-inputs.v1", "files": identity,
                "builder_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                "operation_count": len(program["functions"][0]["blocks"][0]["ops"]),
                "parameter_words": len(PARAMETERS), "case_counts": counts,
                "scope": "input generation only; qualification requires all four frozen claims"}
    (output / "SOURCE_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(build(args.output), indent=2))
