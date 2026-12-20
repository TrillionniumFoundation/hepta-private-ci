"""Freeze a bounded HIA control-kernel study; no remote execution or adoption.

Python integers produce the exact workload UTF-8 text. Its packed u64 values
must never be parsed into JavaScript Number on the transport path.
"""
import hashlib
import itertools
import json
from pathlib import Path
import random

ROOT = Path(__file__).resolve().parent
U32_MAX = (1 << 32) - 1
U64_MAX = (1 << 64) - 1


def packed(value, cost):
    assert 0 <= value <= U32_MAX and 0 <= cost <= U32_MAX
    return (value << 32) | cost


def reference(budget, allowed, pairs):
    # The oracle selects from decoded values and costs, rather than reproducing
    # the candidate's packed-priority maximum implementation.
    feasible = [(value, i) for i, (value, cost) in enumerate(pairs)
                if (allowed & (1 << i)) and cost <= budget]
    if not feasible:
        return 4
    return min(feasible, key=lambda row: (-row[0], row[1]))[1]


def make_source():
    params = "budget:u32,allowed:u8,p0:u64,p1:u64,p2:u64,p3:u64"
    lines = ["hia-asm.v1 hepta.hia.program.v8 portfolio_choice_q16",
             "exports(choose)",
             f"fn choose({params}) -> (u32) effects() entry(entry)",
             f"block entry({params})",
             f'  high_mask:u64 = const() {{"value":{U32_MAX << 32}}}',
             '  zero64:u64 = const() {"value":0}',
             '  zero8:u8 = const() {"value":0}',
             '  four:u32 = const() {"value":4}']
    best = None
    for i in range(4):
        lines.extend([
            f'  priority{i}:u64 = const() {{"value":{4-i}}}',
            f'  allowed_bit{i}:u8 = const() {{"value":{1 << i}}}',
            f'  cost{i}:u32 = int.cast(p{i}) {{"mode":"wrap"}}',
            f'  value_high{i}:u64 = bit.and(p{i},high_mask)',
            f'  rank{i}:u64 = bit.or(value_high{i},priority{i})',
            f'  affordable{i}:bool = compare.le(cost{i},budget)',
            f'  mask_bit{i}:u8 = bit.and(allowed,allowed_bit{i})',
            f'  enabled{i}:bool = compare.ne(mask_bit{i},zero8)',
            f'  legal{i}:bool = bool.and(affordable{i},enabled{i})',
            f'  candidate{i}:u64 = select(legal{i},rank{i},zero64)',
        ])
        if i == 0:
            best = "candidate0"
        else:
            lines.extend([
                f'  larger{i}:bool = compare.gt(candidate{i},{best})',
                f'  best{i}:u64 = select(larger{i},candidate{i},{best})',
            ])
            best = f"best{i}"
    lines.extend([
        f'  winning_priority:u32 = int.cast({best}) {{"mode":"wrap"}}',
        '  chosen:u32 = int.sub.wrap(four,winning_priority)',
        '  ret(chosen)', 'end',
    ])
    source = "\n".join(lines) + "\n"
    assert sum(" = " in line for line in lines) == 52
    return source


def make_cases():
    cases, descriptions = [], []
    def add(name, budget, allowed, pairs):
        assert 0 <= budget <= U32_MAX and 0 <= allowed <= 255
        assert len(pairs) == 4
        arguments = [budget, allowed] + [packed(v, c) for v, c in pairs]
        answer = reference(budget, allowed, pairs)
        cases.append({"function": "choose", "arguments": arguments,
                      "expected": {"status": "returned", "values": [answer]}})
        descriptions.append({"case": len(cases)-1, "name": name,
                             "values_raw_q16_16": [str(v) for v, c in pairs],
                             "cost_upper_bounds": [str(c) for v, c in pairs],
                             "budget": str(budget), "allowed": allowed,
                             "expected": answer,
                             "arguments_decimal_strings": [str(x) for x in arguments]})
    # Exhaustive reduced domain: all binary raw values and all four-bit masks.
    for values in itertools.product((0, 1), repeat=4):
        for mask in range(16):
            add("binary_value_mask_product", 3, mask,
                list(zip(values, (0, 1, 2, 3))))
    for budget in (0, 1, 2, 3, U32_MAX-1, U32_MAX):
        for mask in (0, 1, 2, 4, 8, 15, 16, 255):
            add("budget_and_mask_boundaries", budget, mask,
                list(zip((0, U32_MAX, 1, U32_MAX), (0, 1, 2, U32_MAX))))
    add("all_u64_max_equal_budget", U32_MAX, 255, [(U32_MAX,U32_MAX)]*4)
    add("all_u64_max_unaffordable", U32_MAX-1, 255, [(U32_MAX,U32_MAX)]*4)
    add("unsigned_high_bit_order", 0, 15,
        [(0x7fffffff,0),(0x80000000,0),(1,0),(0,0)])
    add("free_zero_values_have_real_winner", 0, 15, [(0,0)]*4)
    add("no_enabled_action", U32_MAX, 240, [(U32_MAX,0)]*4)
    add("quantized_tie_prefers_smaller_index", 0, 3,
        [(65536,0),(65536,0),(0,0),(0,0)])
    add("one_quantum_difference", 0, 3,
        [(65536,0),(65537,0),(0,0),(0,0)])
    add("unaffordable_best_is_excluded", 7, 15,
        [(U32_MAX,8),(U32_MAX-1,7),(65536,0),(0,7)])
    rng = random.Random(20261220)
    boundary = (0, 1, 2, 65535, 65536, 0x7fffffff, 0x80000000, U32_MAX-1, U32_MAX)
    for index in range(64):
        values = [rng.choice(boundary) if index % 2 else rng.randrange(1 << 32)
                  for _ in range(4)]
        costs = [rng.choice(boundary) if index % 3 else rng.randrange(1 << 32)
                 for _ in range(4)]
        budget = rng.choice(costs + list(boundary))
        add("fixed_seed_wide_integer_case", budget, rng.randrange(256), list(zip(values,costs)))
    assert len(cases) == 376
    assert cases[304]["arguments"][2:] == [U64_MAX]*4
    assert cases[304]["expected"]["values"] == [0]
    assert cases[305]["expected"]["values"] == [4]
    assert cases[306]["expected"]["values"] == [1]
    assert cases[307]["expected"]["values"] == [0]
    assert cases[308]["expected"]["values"] == [4]
    assert cases[309]["expected"]["values"] == [0]
    assert cases[310]["expected"]["values"] == [1]
    assert cases[311]["expected"]["values"] == [1]
    return cases, descriptions


def main():
    cases, descriptions = make_cases()
    workload = {"schema": "hepta.hia.agent.workload.v1", "cases": cases,
                "warmup_iterations": 0, "repetitions": 1}
    objective = {"schema": "hepta.hia.agent.objective.v1", "metric": "artifact_bytes",
                 "required_claims": ["core_admission", "encoding_check"],
                 "allow_unchanged": True, "min_improvement_ratio": 0.0,
                 "require_net_benefit": False}
    cost_policy = {"schema": "hepta.hia.agent.cost-policy.v1",
                   "external_costs": {"model_tokens": None, "model_wall_ns": None,
                                      "discovery_wall_ns": None},
                   "external_costs_complete": False, "expected_invocations": "0"}
    plan = {"schema": "hepta.research.hia-portfolio-kernel.v1",
            "scope": "Functional finite control kernel only; no adoption, deployment or performance benefit claim",
            "core_schema": "hepta.hia.program.v8", "function": "choose",
            "abi_argument_words": 6, "functions": 1, "blocks": 1, "operations": 52,
            "input_layout": "u32 budget, u8 allowed mask, four u64 packed words: value_raw<<32 | deterministic_cost_upper_bound",
            "value_format": "Unsigned Q16.16 raw u32; nonnegative values only; kernel does not perform quantization",
            "quantization_example": {"real_values": ["1", "1+1/131072"],
                                     "floor_raw_values": [65536,65536], "expected_index": 0},
            "cost_scope": "Known deterministic cost or conservative pre-established upper bound; no claim for unknown random costs",
            "tie_rule": "Larger raw value, then smaller enabled affordable index",
            "no_action_result": 4, "ignored_allowed_bits": [4,5,6,7],
            "transport": "Exact Python integer JSON bytes retained as UTF-8 artifact text; packed integers never converted to JavaScript Number",
            "workload_cases": len(cases), "workload_random_seed": 20261220,
            "evaluation_design": "Identical immutable baseline/candidate native artifact; independent expected values for all cases; no optimization comparison",
            "optional_additional_claim": "Independent exact Core/object/shared-ELF refinement, only if admitted by discovered profile",
            "context_budget": {"max_candidates": 2, "max_memory_bytes": "536870912",
                               "max_model_tokens": 0, "max_native_wall_ms": 60000,
                               "max_total_wall_ms": 600000},
            "planned_hia_model_invocations": 0, "all_authorship_external_costs_known": False,
            "no_adoption": True, "no_existing_slot_mutation": True,
            "no_colab_kaggle_request_change": True}
    values = {"source.hia": make_source(),
              "workload.json": json.dumps(workload,separators=(",", ":"))+"\n",
              "objective.json": json.dumps(objective,separators=(",", ":"))+"\n",
              "cost_policy.json": json.dumps(cost_policy,separators=(",", ":"))+"\n",
              "CASE_PROVENANCE.json": json.dumps(descriptions,indent=2)+"\n",
              "PLAN.json": json.dumps(plan,indent=2)+"\n"}
    for name, value in values.items():
        assert not (ROOT/name).exists(), f"refusing to replace {name}"
        if name in ("source.hia","workload.json","objective.json","cost_policy.json"):
            assert len(value) <= 65536
    for name,value in values.items():
        (ROOT/name).write_text(value)
    identity = {name: {"bytes": len(value.encode()), "sha256": hashlib.sha256(value.encode()).hexdigest()}
                for name,value in values.items()}
    identity["freeze_inputs.py"] = {"bytes": Path(__file__).stat().st_size,
                                    "sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    path = ROOT/"INPUT_MANIFEST.json"
    assert not path.exists()
    path.write_text(json.dumps(identity,indent=2)+"\n")
    print(json.dumps({"cases":len(cases),"inputs":identity},indent=2))


if __name__ == "__main__":
    main()
