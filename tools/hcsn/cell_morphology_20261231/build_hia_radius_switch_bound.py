"""Generate a witnessed positive-part bound for a morphology radius switch.

The six-u64 Core returns max(0, ceil(gain*history/65536)+residual-radius).
Only arithmetic operators already used by the affine Core are emitted.
No native admission, execution, runtime adoption, or performance is claimed.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random

SCALE = 1 << 16
GAIN_MAX = 1 << 20
STATE_MAX = (1 << 40) - 1
QUOTIENT_MAX = (1 << 44) - 1
WORD_MAX = (1 << 64) - 1
FUNCTION = "cell_morphology_radius_switch"
PARAMETERS = ("gain", "history", "quotient", "residual", "radius", "side")


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


def reference(words):
    if (len(words) != 6 or any(type(x) is not int for x in words)
            or any(not 0 <= x <= WORD_MAX for x in words)):
        raise ValueError("six canonical u64 ABI words required")
    gain, history, quotient, residual, radius, side = words
    if (gain > GAIN_MAX or history > STATE_MAX or quotient > QUOTIENT_MAX
            or residual > STATE_MAX or radius > STATE_MAX or side > 1):
        return {"status": "trapped"}
    product = gain*history
    if quotient != product//SCALE:
        return {"status": "trapped"}
    incoming = (product+SCALE-1)//SCALE + residual
    if (side == 1 and incoming < radius) or (side == 0 and incoming > radius):
        return {"status": "trapped"}
    return {"status": "returned", "values": [max(0, incoming-radius)]}


def core_program():
    params = [{"name": name, "type": "u64"} for name in PARAMETERS]
    ops = []

    def op(code, args, name, typ="u64", attrs=None):
        ops.append({"op": code, "args": args,
                    "out": [{"name": name, "type": typ}],
                    "attrs": {} if attrs is None else attrs})

    for name, value in (("gain_limit", GAIN_MAX), ("state_limit", STATE_MAX),
                        ("quotient_limit", QUOTIENT_MAX), ("scale", SCALE),
                        ("remainder_limit", SCALE-1), ("zero", 0), ("one", 1)):
        op("const", [], name, attrs={"value": value})
    # Every scalar is range-guarded before arithmetic using its value.
    for name, limit in (("gain", "gain_limit"), ("history", "state_limit"),
                        ("quotient", "quotient_limit"), ("residual", "state_limit"),
                        ("radius", "state_limit"), ("side", "one")):
        op("int.sub.checked", [limit, name], "check_" + name)
    op("int.mul.wrap", ["gain", "history"], "product")
    op("int.mul.wrap", ["quotient", "scale"], "base")
    op("int.sub.checked", ["product", "base"], "remainder")
    op("int.sub.checked", ["remainder_limit", "remainder"], "check_remainder")
    op("compare.ne", ["remainder", "zero"], "has_fraction", "bool")
    op("select", ["has_fraction", "one", "zero"], "round_up")
    op("int.add.wrap", ["quotient", "round_up"], "ceiling")
    op("int.add.wrap", ["ceiling", "residual"], "incoming")
    # The untrusted bit selects the subtraction orientation; checked subtraction
    # verifies it. At equality either bit is valid and both return zero.
    op("compare.ne", ["side", "zero"], "positive_side", "bool")
    op("select", ["positive_side", "incoming", "radius"], "larger")
    op("select", ["positive_side", "radius", "incoming"], "smaller")
    op("int.sub.checked", ["larger", "smaller"], "distance")
    op("select", ["positive_side", "distance", "zero"], "excess")
    assert len(ops) == 26
    return {"schema": "hepta.hia.program.v8", "module": "cell_radius_switch_bound_v1",
            "functions": [{"name": FUNCTION, "params": params, "returns": ["u64"],
                           "effects": ["trap"], "entry": "entry",
                           "blocks": [{"id": "entry", "params": params, "ops": ops,
                                       "term": {"op": "ret", "values": ["excess"]}}]}]}


def workload():
    rows, seen = [], set()

    def add(row):
        if tuple(row) not in seen:
            seen.add(tuple(row))
            rows.append(row)

    def base_rows(gain, history, residual):
        q = gain*history//SCALE
        incoming = (gain*history+SCALE-1)//SCALE+residual
        for radius in sorted({0, STATE_MAX, min(incoming, STATE_MAX)}):
            for side in (0, 1):
                add([gain, history, q, residual, radius, side])
        add([gain, history, q+1, residual, 0, 1])
        if q:
            add([gain, history, q-1, residual, 0, 1])

    for gain in (0, 1, SCALE-1, SCALE, SCALE+1, 3*SCALE, GAIN_MAX):
        for history in (0, 1, SCALE-1, SCALE, SCALE+1, STATE_MAX):
            base_rows(gain, history, 0)
    for gain in (0, SCALE, GAIN_MAX):
        for history in (0, 1, STATE_MAX):
            base_rows(gain, history, STATE_MAX)
    # The previously reviewed physical example uses one integer unit = 1/8.
    for radius in (8, 80):
        for side in (0, 1):
            add([2*SCALE, 20, 40, 2, radius, side])
    for i, limit in enumerate((GAIN_MAX, STATE_MAX, QUOTIENT_MAX,
                                STATE_MAX, STATE_MAX, 1)):
        for value in (limit+1, 1 << 63, WORD_MAX):
            row = [SCALE, 1, 1, 0, 0, 1]
            row[i] = value
            add(row)
    # Without the quotient guard, q*65536 could wrap by exactly one u64 turn.
    add([SCALE, 1, (1 << 48)+1, 0, 0, 1])
    rng = random.Random(2026123105)
    while len(rows) < 512:
        gain, history = rng.randrange(GAIN_MAX+1), rng.randrange(STATE_MAX+1)
        residual, radius = rng.randrange(STATE_MAX+1), rng.randrange(STATE_MAX+1)
        q = gain*history//SCALE
        incoming = (gain*history+SCALE-1)//SCALE+residual
        side = int(incoming >= radius)
        row = [gain, history, q, residual, radius, side]
        if len(rows) % 7 == 0:
            row[2] += 1
        elif len(rows) % 11 == 0:
            row[5] = 1-side
        add(row)
    assert len(rows) == 512
    return {"schema": "hepta.hia.agent.workload.v1", "warmup_iterations": 0,
            "repetitions": 1, "cases": [{"function": FUNCTION, "arguments": row,
                                        "expected": reference(row)} for row in rows]}


def build(output):
    output.mkdir(parents=True, exist_ok=False)
    program, cases = core_program(), workload()
    documents = {
        "radius_switch_bound.core.json": program,
        "workload.json": cases,
        "objective.json": {
            "schema": "hepta.hia.agent.objective.v1",
            "allow_unchanged": True, "metric": "artifact_bytes", "min_improvement_ratio": 0,
            "required_claims": ["core_admission", "behavior_equivalence",
                                "encoding_check", "lowering_refinement"]},
        "cost_policy.json": {
            "schema": "hepta.hia.agent.cost-policy.v1",
            "expected_invocations": "0", "external_costs_complete": False,
            "external_costs": {"discovery_wall_ns": None, "model_tokens": None,
                               "model_wall_ns": None}},
        "CONTRACT.json": {
            "schema": "hepta.cell.radius-switch-bound.v1",
            "function": FUNCTION, "parameters": list(PARAMETERS),
            "argument_type": "u64", "return_type": "u64", "scale": SCALE,
            "gain_max": GAIN_MAX, "history_max": STATE_MAX,
            "residual_max": STATE_MAX, "radius_max": STATE_MAX,
            "quotient_max": QUOTIENT_MAX, "side_max": 1,
            "product_max": GAIN_MAX*STATE_MAX,
            "guarded_quotient_product_max": QUOTIENT_MAX*SCALE,
            "incoming_max": 17*STATE_MAX, "answer_max": 17*STATE_MAX,
            "formula": "max(0,ceil(gain*history/65536)+residual-radius)",
            "quotient_witness": "quotient=floor(gain*history/65536)",
            "side_witness": "1 requires incoming>=radius; 0 requires incoming<=radius; equality admits both",
            "invalid_bounded_input": "trap",
            "outside_u64_abi": "reject before invocation; no native claim",
            "state_unit": "one common caller-selected positive unit for history/residual/radius/excess",
            "radius_semantics": "exact integer reference radius in that unit; if used for phase contraction, caller proves radius>=R/(1-q)",
            "rounding_warning": "rounding a real minimal radius upward changes the reference; the result need not bound excess relative to the old real radius",
            "gain_source": "caller-proved upper bound, not a matrix-norm derivation",
            "history_source": "caller-proved complete-window exit bound, not current-only error",
            "iteration_domain": "history/residual/radius<=2^40-1 per call; output can exceed the next call domain and must be checked",
            "scope": "scalar comparison bound only; no native qualification, owner proof, adoption, performance or RSI claim"}
    }
    identities = {}
    for name, value in documents.items():
        data = encode(value)
        (output/name).write_bytes(data)
        identities[name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    manifest = {
        "schema": "hepta.cell.radius-switch-inputs.v1", "files": identities,
        "builder_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "operation_count": len(program["functions"][0]["blocks"][0]["ops"]),
        "operators": sorted({o["op"] for o in program["functions"][0]["blocks"][0]["ops"]}),
        "case_counts": {s: sum(c["expected"]["status"] == s for c in cases["cases"])
                        for s in ("returned", "trapped")},
        "baseline": "same Core: qualification preparation only, no optimization claim",
        "native_admitted": False, "native_executed": False, "agentd_qualified": False}
    (output/"SOURCE_MANIFEST.json").write_bytes(encode(manifest))
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    print(json.dumps(build(parser.parse_args().output), indent=2))
