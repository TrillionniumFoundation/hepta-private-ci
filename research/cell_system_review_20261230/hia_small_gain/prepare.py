"""Freeze a pure HIA Q24 comparison-gain check and independent integer cases."""

from __future__ import annotations

import hashlib
import itertools
import json
import random
from pathlib import Path

SCALE = 1 << 24
MAX_CROSS_GAIN = (1 << 32) - 1
U64_MAX = (1 << 64) - 1
ENTRY = "cell_small_gain_guard_q24"


def reference(q: int, p: int, alpha: int, beta: int) -> int:
    if not all(type(x) is int and 0 <= x <= U64_MAX for x in (q, p, alpha, beta)):
        raise ValueError("The scalar ABI takes four unsigned 64-bit integers")
    if q >= SCALE or p >= SCALE or alpha > MAX_CROSS_GAIN or beta > MAX_CROSS_GAIN:
        return 2
    return int((SCALE - q) * (SCALE - p) > alpha * beta)


def program() -> dict:
    params = [{"name": x, "type": "u64"} for x in ("q", "p", "alpha", "beta")]
    ops = []

    def op(name, kind, args, result="u64", **attrs):
        ops.append({"op": kind, "args": args, "out": [{"name": name, "type": result}], "attrs": attrs})

    for name, value in [("scale", SCALE), ("cross_max", MAX_CROSS_GAIN), ("zero", 0), ("one", 1), ("invalid", 2)]:
        op(name, "const", [], value=value)
    op("q_valid", "compare.lt", ["q", "scale"], "bool")
    op("p_valid", "compare.lt", ["p", "scale"], "bool")
    op("alpha_valid", "compare.le", ["alpha", "cross_max"], "bool")
    op("beta_valid", "compare.le", ["beta", "cross_max"], "bool")
    op("diagonal_valid", "bool.and", ["q_valid", "p_valid"], "bool")
    op("cross_valid", "bool.and", ["alpha_valid", "beta_valid"], "bool")
    op("valid", "bool.and", ["diagonal_valid", "cross_valid"], "bool")
    op("q_gap", "int.sub.wrap", ["scale", "q"])
    op("p_gap", "int.sub.wrap", ["scale", "p"])
    op("diagonal_product", "int.mul.wrap", ["q_gap", "p_gap"])
    op("cross_product", "int.mul.wrap", ["alpha", "beta"])
    op("positive_margin", "compare.gt", ["diagonal_product", "cross_product"], "bool")
    op("classification", "select", ["positive_margin", "one", "zero"])
    op("result", "select", ["valid", "classification", "invalid"])
    return {
        "schema": "hepta.hia.program.v8",
        "module": "cell_small_gain_guard_q24_v1",
        "functions": [{"name": ENTRY, "params": params, "returns": ["u64"], "effects": [], "entry": "entry",
                       "blocks": [{"id": "entry", "params": params, "ops": ops,
                                   "term": {"op": "ret", "values": ["result"]}}]}],
    }


def cases() -> list[dict]:
    values = []
    seen = set()

    def append(row):
        if row not in seen:
            seen.add(row)
            values.append({"function": ENTRY, "arguments": list(row),
                           "expected": {"status": "returned", "values": [reference(*row)]}})

    for q, p, alpha, beta in itertools.product(range(4), range(4), range(5), range(5)):
        append(tuple(x * (SCALE // 4) for x in (q, p, alpha, beta)))
    for row in [
        (SCALE - 1, SCALE - 1, 0, 0), (SCALE - 1, SCALE - 1, 1, 1),
        (SCALE - 1, SCALE - 1, 1, 0), (SCALE // 2, SCALE // 2, SCALE // 2 + 1, SCALE // 2 - 1),
        (SCALE // 2, SCALE // 2, SCALE // 2 + 1, SCALE // 2),
        (0, 0, MAX_CROSS_GAIN, MAX_CROSS_GAIN), (0, 0, MAX_CROSS_GAIN, 0),
        (0, 0, 0, MAX_CROSS_GAIN), (SCALE - 1, SCALE - 1, MAX_CROSS_GAIN, 0),
        (SCALE, 0, 0, 0), (0, SCALE, 0, 0), (0, 0, MAX_CROSS_GAIN + 1, 0),
        (0, 0, 0, MAX_CROSS_GAIN + 1),
        (U64_MAX, 0, 0, 0), (0, U64_MAX, 0, 0),
        (0, 0, U64_MAX, 0), (0, 0, 0, U64_MAX), (U64_MAX,) * 4,
    ]:
        append(row)
    rng = random.Random(0x0A2C)
    while len(values) < 448:
        append((rng.randrange(SCALE), rng.randrange(SCALE), rng.randrange(2 * SCALE), rng.randrange(2 * SCALE)))
    return values


def main() -> None:
    root = Path(__file__).resolve().parent
    workload = {"schema": "hepta.hia.agent.workload.v1", "cases": cases(), "warmup_iterations": 0, "repetitions": 1}
    documents = {
        "source.core.json": program(),
        "WORKLOAD.json": workload,
        "OBJECTIVE.json": {"schema": "hepta.hia.agent.objective.v1", "metric": "artifact_bytes",
                           "required_claims": ["core_admission", "lowering_refinement", "encoding_check"],
                           "allow_unchanged": True, "min_improvement_ratio": 0, "require_net_benefit": False},
        "COST_POLICY.json": {"schema": "hepta.hia.agent.cost-policy.v1", "external_costs": {
            "model_tokens": None, "model_wall_ns": None, "discovery_wall_ns": None},
            "external_costs_complete": False, "expected_invocations": str(len(workload["cases"]))},
    }
    manifest = {"schema": "hepta.cell.small-gain-preparation.v1", "entry": ENTRY,
                "scale": SCALE, "maximum_cross_gain_raw": MAX_CROSS_GAIN,
                "return_codes": {"0": "condition_not_met", "1": "strict_positive_margin", "2": "invalid_domain"},
                "cases": len(workload["cases"]), "case_counts": {}, "files": [],
                "model_gains_measured": False, "native_calls": 0, "candidate_adopted": False}
    for code in range(3):
        manifest["case_counts"][str(code)] = sum(c["expected"]["values"] == [code] for c in workload["cases"])
    for name, value in documents.items():
        data = (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()
        assert len(data) <= 65536, name
        (root / name).write_bytes(data)
        manifest["files"].append({"path": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    (root / "PREPARATION.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest, sort_keys=True))


if __name__ == "__main__":
    main()
