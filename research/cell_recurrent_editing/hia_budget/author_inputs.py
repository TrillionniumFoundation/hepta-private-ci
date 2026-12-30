#!/usr/bin/env python3
"""Freeze a bounded HIA budget comparator and an independent Fraction workload.

This module authors data. It does not compile, execute, adopt, or grant authority.
"""
import hashlib
import itertools
import json
from collections import Counter
from fractions import Fraction
from pathlib import Path
import random

ROOT = Path(__file__).resolve().parent
U32 = 2**32 - 1
U64 = 2**64 - 1


def param(name, type_="u64"):
    return {"name": name, "type": type_}


def instruction(name, op, args=(), type_="u64", **attrs):
    return {"op": op, "args": list(args), "out": [param(name, type_)], "attrs": attrs}


def block(id_, names, ops, term):
    return {"id": id_, "params": [param(n) for n in names], "ops": ops, "term": term}


def branch(cond, true_target, false_target, false_args=(), true_args=()):
    return {"op": "branch", "cond": cond,
            "then": {"target": true_target, "args": list(true_args)},
            "else": {"target": false_target, "args": list(false_args)}}


def returned(value):
    return {"op": "ret", "values": [value]}


def oracle(a, b, c, d):
    if b == 0 or d == 0:
        return 2
    if max(a, b, c, d) > U32:
        return 3
    return int(Fraction(a, b) <= Fraction(c, d))


def write_json(name, value):
    (ROOT / name).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def main():
    blocks = [
        block("entry", ["a", "b", "c", "d"], [
            instruction("zero", "const", value=0),
            instruction("b_zero", "compare.eq", ["b", "zero"], "bool"),
            instruction("d_zero", "compare.eq", ["d", "zero"], "bool"),
            instruction("bad_denominator", "bool.or", ["b_zero", "d_zero"], "bool"),
        ], branch("bad_denominator", "invalid", "range", ["a", "b", "c", "d"])),
        block("invalid", [], [instruction("invalid_status", "const", value=2)], returned("invalid_status")),
        block("range", ["ra", "rb", "rc", "rd"], [
            instruction("factor_max", "const", value=U32),
            instruction("a_ok", "compare.le", ["ra", "factor_max"], "bool"),
            instruction("b_ok", "compare.le", ["rb", "factor_max"], "bool"),
            instruction("c_ok", "compare.le", ["rc", "factor_max"], "bool"),
            instruction("d_ok", "compare.le", ["rd", "factor_max"], "bool"),
            instruction("ab_ok", "bool.and", ["a_ok", "b_ok"], "bool"),
            instruction("cd_ok", "bool.and", ["c_ok", "d_ok"], "bool"),
            instruction("all_ok", "bool.and", ["ab_ok", "cd_ok"], "bool"),
        ], branch("all_ok", "compare", "unsupported", true_args=["ra", "rb", "rc", "rd"])),
        block("unsupported", [], [instruction("unsupported_status", "const", value=3)], returned("unsupported_status")),
        block("compare", ["pa", "pb", "pc", "pd"], [
            instruction("left", "int.mul.wrap", ["pa", "pd"]),
            instruction("right", "int.mul.wrap", ["pc", "pb"]),
            instruction("within", "compare.le", ["left", "right"], "bool"),
            instruction("no", "const", value=0),
            instruction("yes", "const", value=1),
            instruction("answer", "select", ["within", "yes", "no"]),
        ], returned("answer")),
    ]
    source = {"schema": "hepta.hia.program.v8", "module": "rational_budget_u32_factors_v1",
              "functions": [{"name": "compare_rational_budget", "params": [param(n) for n in ["a", "b", "c", "d"]],
                             "returns": ["u64"], "effects": [], "entry": "entry", "blocks": blocks}]}
    assert len(blocks) == 5 and sum(len(b["ops"]) for b in blocks) == 20

    items = {}
    def add(arguments, tag):
        arguments = tuple(arguments)
        assert len(arguments) == 4 and all(type(v) is int and 0 <= v <= U64 for v in arguments)
        items.setdefault(arguments, tag)

    for args in itertools.product(range(4), repeat=4):
        add(args, "exhaustive_small_0_to_3")
    for value in [U32-1, U32, U32+1, 2**63, U64]:
        for i in range(4):
            args = [1, 1, 1, 1]
            args[i] = value
            add(args, "single_factor_boundary")
            for j in [1, 3]:
                invalid_args = args.copy()
                invalid_args[j] = 0
                add(invalid_args, "zero_denominator_precedence")
    for args in itertools.product([U32-1, U32], repeat=4):
        add(args, "near_maximum_exact_products")
    for args in [(0, U32, 0, U32), (U32, U32, 1, 1), (U32, 1, U32, 1),
                 (U32, U32, U32, U32), (1, U32, 1, U32-1), (1, U32-1, 1, U32),
                 (U32, U32-1, U32-1, U32), (U64, 0, U64, U64),
                 (U64, U64, U64, 0), (0, 1, 0, U64), (0, U64, 0, 1)]:
        add(args, "targeted_boundary")
    rng = random.Random(2026123001)
    for _ in range(32):
        p, q, k, ell = [rng.randint(1, 65535) for _ in range(4)]
        add((p*k, q*k, p*ell, q*ell), "equal_fractions")
    for _ in range(24):
        add([rng.randrange(U64+1) for _ in range(4)], "full_u64_outside_profile")
    while len(items) < 512:
        add((rng.randrange(U32+1), rng.randrange(1, U32+1), rng.randrange(U32+1), rng.randrange(1, U32+1)), "seeded_valid_fractions")
    assert len(items) == 512
    cases = [{"function": "compare_rational_budget", "arguments": list(args),
              "expected": {"status": "returned", "values": [oracle(*args)]}} for args in items]
    workload = {"schema": "hepta.hia.agent.workload.v1", "cases": cases, "warmup_iterations": 0, "repetitions": 1}
    objective = {"schema": "hepta.hia.agent.objective.v1", "metric": "artifact_bytes",
                 "required_claims": ["core_admission", "lowering_refinement", "encoding_check"],
                 "allow_unchanged": True, "min_improvement_ratio": 0.0, "require_net_benefit": False}
    cost = {"schema": "hepta.hia.agent.cost-policy.v1", "external_costs": {
        "model_tokens": None, "model_wall_ns": None, "discovery_wall_ns": None},
        "external_costs_complete": False, "expected_invocations": "0"}
    write_json("source.core.json", source)
    write_json("workload.json", workload)
    # The live UTF-8 artifact contract permits at most 65,536 characters.
    # Compact JSON retains exact integer literals and every frozen case.
    compact_workload = json.dumps(workload, sort_keys=True, separators=(",", ":")) + "\n"
    assert len(compact_workload) <= 65536
    (ROOT / "workload.compact.json").write_text(compact_workload, encoding="utf-8")
    write_json("workload_tags.json", {"seed": 2026123001, "oracle": "Python fractions.Fraction over arbitrary-precision integers",
        "cases": [{"index": i, "tag": tag} for i, tag in enumerate(items.values())],
        "category_counts": dict(Counter(items.values())),
        "expected_status_counts": dict(Counter(str(c["expected"]["values"][0]) for c in cases))})
    write_json("objective.json", objective)
    write_json("cost_policy.json", cost)
    paths = ["author_inputs.py", "source.core.json", "workload.json", "workload.compact.json", "workload_tags.json", "objective.json", "cost_policy.json"]
    write_json("SOURCE_FREEZE.json", {"schema": "hepta.rational-budget.source-freeze.v1", "input_count": 4, "input_type": "u64", "blocks": 5,
        "operations": 20, "acyclic": True, "profile_max_factor": U32, "maximum_exact_product": U32**2,
        "product_less_than_2_to_64": U32**2 < 2**64,
        "status_meaning": {"0": "valid in-profile fraction exceeds budget", "1": "valid in-profile fraction is within budget",
                           "2": "zero denominator (priority over factor range)", "3": "outside this bounded factor profile; no infeasibility claim"},
        "finite_case_count": len(cases), "files": [{"path": p, "size_bytes": (ROOT/p).stat().st_size,
        "sha256": hashlib.sha256((ROOT/p).read_bytes()).hexdigest()} for p in paths]})
    print(json.dumps({"cases": len(cases), "blocks": len(blocks), "ops": 20,
                      "category_counts": dict(Counter(items.values())),
                      "expected_status_counts": dict(Counter(str(c["expected"]["values"][0]) for c in cases))}, sort_keys=True))


if __name__ == "__main__":
    main()
