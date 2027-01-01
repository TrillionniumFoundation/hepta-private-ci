"""Generate a HIA upward affine bound: ceil(gain*error/65536)+residual.
The four-word ABI includes an untrusted quotient checked by Core. Matrix gain,
migration history and adoption authority remain separate caller obligations.
"""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import random

SCALE, GAIN_MAX, STATE_MAX = 1 << 16, 1 << 20, (1 << 32) - 1
QUOTIENT_MAX, WORD_MAX = (1 << 36) - 1, (1 << 64) - 1
FUNCTION = "cell_migration_error_bound"
PARAMETERS = ("gain", "error", "quotient", "residual")


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


def reference(words):
    if len(words) != 4 or any(type(x) is not int for x in words):
        raise ValueError("four integer ABI words required")
    gain, error, quotient, residual = words
    if (any(x < 0 or x > WORD_MAX for x in words) or gain > GAIN_MAX
            or error > STATE_MAX or residual > STATE_MAX):
        return {"status": "trapped"}
    exact = Fraction(gain, SCALE) * error
    if quotient != exact.numerator // exact.denominator:
        return {"status": "trapped"}
    ceiling = -(-exact.numerator // exact.denominator)
    return {"status": "returned", "values": [ceiling + residual]}


def core_program():
    params = [{"name": name, "type": "u64"} for name in PARAMETERS]
    ops = []
    def op(code, args, name, typ="u64", attrs=None):
        ops.append({"op": code, "args": args, "out": [{"name": name, "type": typ}],
                    "attrs": {} if attrs is None else attrs})
    for name, value in (("gain_limit", GAIN_MAX), ("state_limit", STATE_MAX),
                        ("quotient_limit", QUOTIENT_MAX), ("scale", SCALE),
                        ("remainder_limit", SCALE-1), ("zero", 0), ("one", 1)):
        op("const", [], name, attrs={"value": value})
    # Guard all arguments before multiplication; q*scale must not wrap.
    for name, limit in (("gain", "gain_limit"), ("error", "state_limit"),
                        ("quotient", "quotient_limit"), ("residual", "state_limit")):
        op("int.sub.checked", [limit, name], "check_" + name)
    op("int.mul.wrap", ["gain", "error"], "product")
    op("int.mul.wrap", ["quotient", "scale"], "base")
    op("int.sub.checked", ["product", "base"], "remainder")
    op("int.sub.checked", ["remainder_limit", "remainder"], "check_remainder")
    op("compare.ne", ["remainder", "zero"], "nonzero", "bool")
    op("select", ["nonzero", "one", "zero"], "round_up")
    # product <= 2^52-2^20; answer <= 17*(2^32-1), hence no wrap.
    op("int.add.wrap", ["quotient", "round_up"], "ceiling")
    op("int.add.wrap", ["ceiling", "residual"], "answer")
    return {"schema": "hepta.hia.program.v8", "module": "cell_migration_bound_v1",
            "functions": [{"name": FUNCTION, "params": params, "returns": ["u64"],
                           "effects": ["trap"], "entry": "entry",
                           "blocks": [{"id": "entry", "params": params, "ops": ops,
                                       "term": {"op": "ret", "values": ["answer"]}}]}]}


def workload():
    rows, seen = [], set()
    def add(row):
        if tuple(row) not in seen:
            seen.add(tuple(row))
            rows.append(row)
    for gain in (0, 1, SCALE-1, SCALE, SCALE+1, 3*SCALE, GAIN_MAX):
        for error in (0, 1, SCALE-1, SCALE, SCALE+1, STATE_MAX):
            q = gain*error//SCALE
            for residual in (0, STATE_MAX):
                add([gain, error, q, residual])
            add([gain, error, q+1, 0])
            if q:
                add([gain, error, q-1, 0])
    for index, values in ((0, (GAIN_MAX+1, 1 << 63, WORD_MAX)),
                          (1, (STATE_MAX+1, 1 << 63, WORD_MAX)),
                          (2, (QUOTIENT_MAX+1, 1 << 48, (1 << 48)+1, WORD_MAX)),
                          (3, (STATE_MAX+1, WORD_MAX))):
        for value in values:
            row = [0, 0, 0, 0]
            row[index] = value
            add(row)
    rng = random.Random(2026123101)
    while len(rows) < 512:
        gain, error = rng.randrange(GAIN_MAX+1), rng.randrange(STATE_MAX+1)
        row = [gain, error, gain*error//SCALE, rng.randrange(STATE_MAX+1)]
        if len(rows) % 5 == 0:
            row[2] += 1
        add(row)
    assert len(rows) == 512
    return {"schema": "hepta.hia.agent.workload.v1", "warmup_iterations": 0,
            "repetitions": 1, "cases": [{"function": FUNCTION, "arguments": row,
                                       "expected": reference(row)} for row in rows]}


def build(output):
    output.mkdir(parents=True, exist_ok=False)
    program, cases = core_program(), workload()
    documents = {
        "migration_bound.core.json": program, "workload.json": cases,
        "objective.json": {"schema": "hepta.hia.agent.objective.v1",
            "allow_unchanged": True, "metric": "artifact_bytes", "min_improvement_ratio": 0,
            "required_claims": ["core_admission", "behavior_equivalence",
                                "encoding_check", "lowering_refinement"]},
        "cost_policy.json": {"schema": "hepta.hia.agent.cost-policy.v1",
            "expected_invocations": "0", "external_costs_complete": False,
            "external_costs": {"discovery_wall_ns": None, "model_tokens": None, "model_wall_ns": None}},
        "CONTRACT.json": {"schema": "hepta.cell.migration-error-bound.v1",
            "function": FUNCTION, "parameters": list(PARAMETERS), "argument_type": "u64",
            "return_type": "u64", "scale": SCALE, "gain_max": GAIN_MAX,
            "error_max": STATE_MAX, "residual_max": STATE_MAX, "quotient_max": QUOTIENT_MAX,
            "answer_max": 17*STATE_MAX, "formula": "ceil(gain*error/65536)+residual",
            "witness": "quotient=floor(gain*error/65536), checked before use",
            "invalid_input": "trap",
            "gain_source": "caller-proved upper bound, not a matrix-norm derivation",
            "iteration_domain": "error<=u32max per call; larger envelopes require another ABI",
            "scope": "scalar bound arithmetic; no migration, training, RSI, adoption or performance claim"}}
    identities = {}
    for name, value in documents.items():
        data = encode(value)
        (output/name).write_bytes(data)
        identities[name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    manifest = {"schema": "hepta.cell.migration-error-bound-inputs.v1", "files": identities,
        "builder_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "operation_count": len(program["functions"][0]["blocks"][0]["ops"]),
        "case_counts": {s: sum(c["expected"]["status"] == s for c in cases["cases"])
                        for s in ("returned", "trapped")},
        "baseline": "same Core: qualification only, no optimization claim"}
    (output/"SOURCE_MANIFEST.json").write_bytes(encode(manifest))
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    print(json.dumps(build(parser.parse_args().output), indent=2))
