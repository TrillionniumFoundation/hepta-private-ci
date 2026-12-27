#!/usr/bin/env python3
"""Author a bounded native integer selector for the frozen H3 alpha table."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import random
import sys

import numpy as np

PARENT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PARENT))
import finite_control as control

SB, SW = 1 << 30, 1 << 32
GENERATION = "5bfbd0e9444cfc920fdeacb0acb60975ef40769f688c32141c47275ce63a07cd"
ALPHA = "87912ad7afef9e6ae0bbd1550f6d68b96a78c2d24bdd192cc1cb8dfa368f7616"


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def integer_oracle(weights, ready):
    if type(ready) is not int or not 0 <= ready <= SB:
        raise ValueError("ready must be an integer in the Q30 probability domain")
    scores = [a * (SB - ready) + b * ready for a, b in weights]
    best = max(scores)
    index = scores.index(best)
    return ((best + SB // 2) // SB) * 128 + index, index


def upper_breakpoints(rows):
    """Exact upper envelope, used only to place boundary probes."""
    unique, hull = {}, []
    for index, (a, b) in enumerate(rows):
        slope = b - a
        if slope not in unique or a > unique[slope][0]:
            unique[slope] = (a, index)
    for slope, (intercept, index) in sorted(unique.items()):
        start = None
        while hull:
            old_slope, old_intercept, _, old_start = hull[-1]
            start = (old_intercept - intercept) / (slope - old_slope)
            if old_start is None or start > old_start:
                break
            hull.pop()
        if not hull:
            start = None
        hull.append((slope, intercept, index, start))
    return [s for _, _, _, s in hull if s is not None and 0 < s < 1]


def assembly(weights):
    lines = ["hia-asm.v1 hepta.hia.program.v8 hcsn_h3_policy_q30_q32_v1",
             "exports(choose_h3)",
             "fn choose_h3(ready:u64) -> (u64) effects(trap) entry(entry)",
             "block entry(ready:u64)", f'  limit:u64 = const() {{"value":{SB}}}',
             "  valid:bool = compare.le(ready,limit)",
             "  branch valid score(ready) invalid()", "block score(p:u64)",
             f'  scale:u64 = const() {{"value":{SB}}}',
             "  n:u64 = int.sub.checked(scale,p)"]
    best, chosen = "s0", "i0"
    for index, (a, b) in enumerate(weights):
        s = format(index, "x")
        lines += [f'  a{s}:u64 = const() {{"value":{a}}}',
                  f'  b{s}:u64 = const() {{"value":{b}}}',
                  f'  i{s}:u64 = const() {{"value":{index}}}',
                  f"  l{s}:u64 = int.mul.checked(a{s},n)",
                  f"  r{s}:u64 = int.mul.checked(b{s},p)",
                  f"  s{s}:u64 = int.add.checked(l{s},r{s})"]
        if index:
            lines += [f"  c{s}:bool = compare.gt(s{s},{best})",
                      f"  m{s}:u64 = select(c{s},s{s},{best})",
                      f"  j{s}:u64 = select(c{s},i{s},{chosen})"]
            best, chosen = f"m{s}", f"j{s}"
    lines += [f'  half:u64 = const() {{"value":{SB // 2}}}',
              '  shift:u64 = const() {"value":30}', '  bits:u64 = const() {"value":7}',
              f"  rounded:u64 = int.add.checked({best},half)",
              "  value:u64 = int.shr.checked(rounded,shift)",
              "  high:u64 = int.shl.checked(value,bits)",
              f"  packed:u64 = bit.or(high,{chosen})", "  ret(packed)",
              "block invalid()", "  trap bounds", "end"]
    return "\n".join(lines) + "\n"


def workload(alpha, exact, weights, actions):
    rng = random.Random(20261227)
    beliefs = {i * SB // 64 for i in range(65)}
    beliefs.update(rng.randrange(SB + 1) for _ in range(73))
    quantized = [[Fraction(v, SW) - 1 for v in row] for row in weights]
    for point in upper_breakpoints(exact) + upper_breakpoints(quantized):
        center = round(point * SB)
        beliefs.update(q for q in range(center - 16, center + 17) if 0 <= q <= SB)
    cases, observations = [], []
    for ready in sorted(beliefs):
        packed, selected = integer_oracle(weights, ready)
        p = Fraction(ready, SB)
        values = [a * (1 - p) + b * p for a, b in exact]
        maximum = max(values)
        true_index = values.index(maximum)
        ordered = sorted(values, reverse=True)
        margin = ordered[0] - ordered[1]
        regret = maximum - values[selected]
        error = abs(Fraction(packed >> 7, SW) - 1 - maximum)
        assert regret <= Fraction(1, SW) and error <= Fraction(3, 2 * SW)
        separated = margin > Fraction(2, SW)
        fp_scores = alpha @ np.array([1 - float(p), float(p)])
        fp_index = int(np.argmax(fp_scores))
        if separated:
            assert selected == true_index == fp_index
        cases.append({"function": "choose_h3", "arguments": [ready],
                      "expected": {"status": "returned", "values": [packed]}})
        observations.append({"ready_q30": ready, "ready_probability": float(p),
            "integer_policy_index": selected, "fp64_policy_index": fp_index,
            "exact_source_policy_index": true_index, "root_action": int(actions[selected]),
            "fp64_root_action": int(actions[fp_index]), "packed_expected": packed,
            "exact_margin": str(margin), "margin_float": float(margin),
            "separated": separated, "policy_index_match": selected == true_index,
            "regret": float(regret), "decoded_value_abs_error": float(error)})
    for ready in (SB + 1, 2 * SB, (1 << 63) - 1, (1 << 64) - 1):
        cases.append({"function": "choose_h3", "arguments": [ready],
                      "expected": {"status": "trapped"}})
    assert len(cases) <= 512
    reference = {"schema": "hcsn.hia.frozen-h3-reference.v1",
        "valid_cases": len(observations), "trap_cases": 4, "case_count": len(cases),
        "separated_cases": sum(x["separated"] for x in observations),
        "near_tie_cases": sum(not x["separated"] for x in observations),
        "index_mismatches": [x for x in observations if not x["policy_index_match"]],
        "maximum_regret": max(x["regret"] for x in observations),
        "maximum_value_abs_error": max(x["decoded_value_abs_error"] for x in observations),
        "critical_exact_boundaries": [str(p) for p in upper_breakpoints(exact)],
        "critical_integer_boundaries": [str(p) for p in upper_breakpoints(quantized)],
        "observations": observations}
    return {"schema": "hepta.hia.agent.workload.v1", "cases": cases,
            "warmup_iterations": 0, "repetitions": 1}, reference


def build(base, output):
    base, output = Path(base).resolve(), Path(output).resolve()
    if output.exists():
        raise FileExistsError("use a fresh output directory")
    generation = control.load_generation(base)
    if generation.horizon != 3 or control.generation_digest(generation) != GENERATION:
        raise ValueError("only the frozen base H3 generation is supported")
    alpha, actions, _ = generation.levels[3]
    if alpha.shape != (128, 2) or control.tensor_digest(alpha) != ALPHA:
        raise ValueError("frozen alpha table mismatch")
    exact = [[Fraction.from_float(float(x)) for x in row] for row in alpha]
    assert all(0 <= x + 1 < 3 for row in exact for x in row)
    assert all(abs(b - a) <= 2 for a, b in exact)
    weights = [[int((x + 1) * SW // 1) for x in row] for row in exact]
    maximum = max(x for row in weights for x in row)
    assert maximum * SB + SB // 2 < 1 << 64
    assert ((maximum * SB + SB // 2) // SB) * 128 + 127 < 1 << 64
    source = assembly(weights)
    cases, reference = workload(alpha, exact, weights, actions)
    metadata = {"schema": "hcsn.hia.frozen-h3-weights.v1",
        "generation_id": generation.generation_id, "numeric_digest": GENERATION,
        "alpha_tensor_digest": ALPHA, "source_parameters_sha256": digest(base / "parameters.npz"),
        "source_manifest_sha256": digest(base / "manifest.json"),
        "finite_control_source_sha256": digest(PARENT / "finite_control.py"),
        "compiler_source_sha256": digest(__file__), "horizon": 3,
        "states": list(control.STATES), "actions": list(control.ACTIONS),
        "belief_scale": SB, "weight_scale": SW, "common_offset": 1,
        "alpha_exact_binary64_hex": [[float(x).hex() for x in row] for row in alpha],
        "unsigned_weights": weights, "root_actions": actions.tolist(),
        "native_tie_rule": "first integer maximum; update only on strict greater score",
        "packing": "low 7 bits index; remaining bits Q32 shifted utility",
        "maximum_coefficient": maximum, "maximum_score_bound": str(maximum * SB),
        "quantized_belief_score_error_bound": 1 / SW,
        "quantized_belief_value_error_bound": 1.5 / SW,
        "arbitrary_belief_score_error_bound": 1 / SW + 1 / SB,
        "arbitrary_belief_value_error_bound": 1.5 / SW + 1 / SB,
        "slope_absolute_bound": 2, "effect_authority": "none", "production_adoption": False,
        "host_computation": "Bayesian belief, physics, belief quantization and label decoding",
        "native_computation": "128 fixed alpha scores, argmax and packed utility"}
    output.mkdir(parents=True)
    (output / "selector.hiaasm").write_text(source)
    (output / "weights.json").write_text(json.dumps(metadata, indent=2) + "\n")
    (output / "workload.json").write_text(json.dumps(cases, separators=(",", ":")))
    (output / "reference.json").write_text(json.dumps(reference, indent=2) + "\n")
    print(json.dumps({"source_bytes": len(source.encode()),
        "source_sha256": digest(output / "selector.hiaasm"),
        **{key: value for key, value in reference.items() if key not in ("observations", "index_mismatches")},
        "index_mismatch_count": len(reference["index_mismatches"])}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--output", required=True)
    arguments = parser.parse_args()
    build(arguments.base, arguments.output)
