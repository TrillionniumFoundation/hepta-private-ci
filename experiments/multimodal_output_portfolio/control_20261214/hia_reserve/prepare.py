"""Write explicit HIA assembly and a frozen finite workload. No native execution."""

import hashlib
import json
from pathlib import Path
import random

from reference import admits, arguments


def source():
    parameters = ["budget:u32", "emit:u32", "refine:u32", "count:u32"] + [f"s{i}:u32" for i in range(16)]
    signature = ",".join(parameters)
    lines = ["hia-asm.v1 hepta.hia.program.v6 anytime_emission_reserve", "exports(admit)",
             f"fn admit({signature}) -> (bool) effects(trap) entry(entry)", f"block entry({signature})",
             '  zero:u32 = const() {"value":0}', '  ceiling:u32 = const() {"value":4096}',
             '  capacity:u32 = const() {"value":16}',
             "  budget_bounded:bool = compare.le(budget,ceiling)",
             "  count_positive:bool = compare.gt(count,zero)",
             "  count_bounded:bool = compare.le(count,capacity)",
             "  emit_positive:bool = compare.gt(emit,zero)",
             "  refine_positive:bool = compare.gt(refine,zero)",
             "  emit_fits:bool = compare.le(emit,budget)",
             "  refine_fits:bool = compare.le(refine,budget)"]
    checks = ["budget_bounded", "count_positive", "count_bounded", "emit_positive", "refine_positive", "emit_fits", "refine_fits"]
    accumulator = checks[0]
    for i, check in enumerate(checks[1:]):
        lines.append(f"  header_ok_{i}:bool = bool.and({accumulator},{check})")
        accumulator = f"header_ok_{i}"
    passed = ",".join(["budget", "refine", "count", *[f"s{i}" for i in range(16)]])
    lines.append(f"  branch {accumulator} reserve({passed}) reject()")
    reserve_parameters = ",".join(["b:u32", "r:u32", "n:u32", *[f"t{i}:u32" for i in range(16)]])
    lines.extend([f"block reserve({reserve_parameters})", "  remaining:u32 = int.sub.checked(b,r)",
                  '  reserve_zero:u32 = const() {"value":0}'])
    accumulator = None
    for i in range(16):
        lines.extend([f'  index_{i}:u32 = const() {{"value":{i}}}',
                      f"  active_{i}:bool = compare.gt(n,index_{i})",
                      f"  positive_{i}:bool = compare.gt(t{i},reserve_zero)",
                      f"  fits_{i}:bool = compare.le(t{i},remaining)",
                      f"  supported_ok_{i}:bool = bool.and(positive_{i},fits_{i})",
                      f"  inactive_{i}:bool = bool.not(active_{i})",
                      f"  slot_ok_{i}:bool = bool.or(inactive_{i},supported_ok_{i})"])
        if accumulator is None:
            accumulator = f"slot_ok_{i}"
        else:
            lines.append(f"  all_ok_{i}:bool = bool.and({accumulator},slot_ok_{i})")
            accumulator = f"all_ok_{i}"
    lines.extend([f"  ret({accumulator})", "block reject()", '  rejected:bool = const() {"value":false}', "  ret(rejected)", "end"])
    return "\n".join(lines) + "\n"


def main():
    directory = Path(__file__).resolve().parent
    cases = []
    def add(name, budget, emit, refine, successors, padding=2**32 - 1):
        cases.append({"name": name, "budget": budget, "current_emit_cost": emit,
                      "refine_cost": refine, "successor_emit_costs": successors, "padding": padding,
                      "expected": admits(budget, emit, refine, successors)})
    for name, budget, emit, refine, successors in [
        ("zero_budget", 0, 1, 1, [1]), ("exact_reserve", 2, 1, 1, [1]),
        ("current_emit_unaffordable", 2, 3, 1, [1]), ("subtraction_underflow", 2, 1, 3, [1]),
        ("empty_remaining", 4, 1, 4, [1]), ("multi_all_fit", 5, 2, 2, [1, 3]),
        ("multi_one_fails", 5, 2, 2, [1, 4]), ("multi_permuted_failure", 5, 2, 2, [4, 1]),
        ("ceiling_exact", 4096, 4096, 4095, [1]), ("ceiling_no_reserve", 4096, 1, 4096, [1]),
        ("below_emit_boundary", 4095, 4096, 1, [1]), ("budget_above_profile", 4097, 1, 1, [1]),
        ("u32_budget_max", 2**32 - 1, 1, 1, [1]), ("u32_refine_max", 2, 1, 2**32 - 1, [1]),
        ("u32_successor_max", 2, 1, 1, [2**32 - 1]), ("zero_emit", 2, 0, 1, [1]),
        ("zero_refine", 2, 1, 0, [1]), ("zero_successor", 2, 1, 1, [0]),
        ("empty_support", 2, 1, 1, []), ("support_over_capacity", 2, 1, 1, [1] * 17),
    ]:
        add(name, budget, emit, refine, successors)
    for count in [1, 2, 3, 8, 16]:
        add(f"support_{count}_fit", 17, 1, 1, [16] * count)
        add(f"support_{count}_last_fails", 17, 1, 1, [16] * (count - 1) + [17])
    randomizer = random.Random(3179)
    for i in range(96):
        successors = [randomizer.randint(1, 32) for _ in range(randomizer.randint(1, 16))]
        refine = randomizer.randint(1, 16)
        budget = refine + max(successors) + randomizer.choice([-1, 0, 1])
        emit = randomizer.randint(1, budget + 1)
        add(f"seeded_{i:03}", budget, emit, refine, successors)
    assembly = source()
    (directory / "reserve.hia").write_text(assembly)
    (directory / "CASES.json").write_text(json.dumps({"schema": "hepta.reserve-admission.cases.v1", "seed": 3179, "cases": cases}, indent=2) + "\n")
    workload = {"schema": "hepta.hia.agent.workload.v1", "warmup_iterations": 0, "repetitions": 1,
                "cases": [{"function": "admit", "arguments": arguments(case),
                           "expected": {"status": "returned", "values": [case["expected"]]}} for case in cases]}
    (directory / "WORKLOAD.json").write_text(json.dumps(workload, separators=(",", ":")) + "\n")
    print(json.dumps({"cases": len(cases), "positive": sum(case["expected"] for case in cases),
                      "source_bytes": len(assembly.encode()), "source_sha256": hashlib.sha256(assembly.encode()).hexdigest()}))


if __name__ == "__main__":
    main()
