#!/usr/bin/env python3
"""Generate scoped candidates and exact-integer oracles; execute no HIA or native code."""
import hashlib
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent
U = 1 << 64
MASK = U - 1
L = 1 << 27


def sha(b):
    return hashlib.sha256(b).hexdigest()


def save_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def signed(x):
    assert type(x) is int and 0 <= x < U
    return x if x < U // 2 else x - U


def oracle(b, d):
    b, d = signed(b), signed(d)
    if abs(b) > L or d == 0 or d % 256:
        return MASK
    n = b + d // 256
    return n + L if abs(n) <= L else MASK


def checked_oracle(b, d, q):
    assert type(q) is int and 0 <= q < U
    if q > 2 * L or q * 256 != abs(signed(d)):
        return MASK
    return oracle(b, d)


def ladder_model(b, d):
    x = (b + L) & MASK
    s = (256 * x + d) & MASK
    valid = x <= 2 * L and d != 0 and (d & 255) == 0 and s <= 1 << 36
    remainder, quotient = s, 0
    for i in range(28, -1, -1):
        if remainder >= 256 << i:
            remainder -= 256 << i
            quotient += 1 << i
    if valid:
        assert remainder == 0
    return quotient if valid else MASK


def op_count(source):
    return sum(" = " in line for line in source.splitlines())


def main():
    old_bytes = (ROOT / "original_shift_v1.hepta").read_bytes()
    wb = (ROOT / "retained_workload.json").read_bytes()
    assert sha(old_bytes) == "3faa667573dc42268dd70bcb822f4219583f40f915b234149da1753fc46a35fe"
    assert sha(wb) == "f7b432f0dc0e055d0d921c25f25e23d4728d87bf008042d6eb093d9098ec06b0"
    old, workload = old_bytes.decode(), json.loads(wb)
    assert len(workload["cases"]) == 421
    v3, v4 = ROOT / "v3_ladder_feasibility", ROOT / "v4_checked_quotient"
    v3.mkdir(exist_ok=True)
    v4.mkdir(exist_ok=True)
    s = ["hia-asm.v1 hepta.hia.program.v8 hepta_sequence_bias_ladder_v3", "fn bias_step(bias:u64,delta:u64) -> (u64) effects(trap) entry(entry)", "block entry(bias:u64,delta:u64)"]
    for name, value in [("zero", 0), ("limit", L), ("encoded_limit", 2 * L), ("scale", 256), ("grid_mask", 255), ("scaled_limit", 1 << 36), ("invalid", MASK)]:
        s.append(f'  {name}:u64 = const() {{"value":{value}}}')
    s += ["  biased:u64 = int.add.wrap(bias,limit)", "  baseline_ok:bool = compare.le(biased,encoded_limit)", "  residue:u64 = bit.and(delta,grid_mask)", "  exact:bool = compare.eq(residue,zero)", "  nonzero:bool = compare.ne(delta,zero)", "  scaled_bias:u64 = int.mul.wrap(biased,scale)", "  scaled_result:u64 = int.add.wrap(scaled_bias,delta)", "  result_ok:bool = compare.le(scaled_result,scaled_limit)", "  input_ok:bool = bool.and(baseline_ok,exact)", "  changed_input_ok:bool = bool.and(input_ok,nonzero)", "  accepted:bool = bool.and(changed_input_ok,result_ok)", "  take_28:bool = compare.ge(scaled_result,scaled_limit)", "  remove_28:u64 = select(take_28,scaled_limit,zero)", "  r_28:u64 = int.sub.wrap(scaled_result,remove_28)", "  q_28:u64 = select(take_28,encoded_limit,zero)"]
    for i in range(27, 0, -1):
        s += [f'  threshold_{i}:u64 = const() {{"value":{256 << i}}}', f'  bit_{i}:u64 = const() {{"value":{1 << i}}}', f"  take_{i}:bool = compare.ge(r_{i+1},threshold_{i})", f"  remove_{i}:u64 = select(take_{i},threshold_{i},zero)", f"  r_{i}:u64 = int.sub.wrap(r_{i+1},remove_{i})", f"  add_{i}:u64 = select(take_{i},bit_{i},zero)", f"  q_{i}:u64 = int.add.wrap(q_{i+1},add_{i})"]
    s += ['  one:u64 = const() {"value":1}', "  take_0:bool = compare.ne(r_1,zero)", "  q_plus_one:u64 = int.add.wrap(q_1,one)", "  q_0:u64 = select(take_0,q_plus_one,q_1)", "  result:u64 = select(accepted,q_0,invalid)", "  ret(result)", "end"]
    source3 = "\n".join(s) + "\n"
    assert op_count(source3) == 216
    (v3 / "sequence_bias_ladder_v3.hepta").write_text(source3)
    rows3 = []
    for i, c in enumerate(workload["cases"]):
        expected = oracle(*c["arguments"])
        actual = ladder_model(*c["arguments"])
        assert c["expected"] == {"status": "returned", "values": [expected]}
        assert actual == expected
        rows3.append({"index": i, "arguments_decimal": list(map(str, c["arguments"])), "expected_decimal": str(expected), "integer_ladder_model_decimal": str(actual)})
    save_json(v3 / "FEASIBILITY.json", {"operations": 216, "blocks": 1, "functions": 1, "limit_operations": 64, "fits_original_profile": False, "reason": "this exact construction exceeds the unchanged total operation limit", "general_impossibility_proved": False, "new_context_created": False, "native_emission_requested": False, "official_refinement_requested": False, "source_sha256": sha(source3.encode()), "integer_model_cases": 421, "different_values": 0, "rows": rows3})
    source4 = old.replace("hepta_sequence_bias_exact_v1", "hepta_sequence_bias_checked_quotient_v4").replace("fn bias_step(bias:u64,delta:u64)", "fn bias_step_with_quotient(bias:u64,delta:u64,quotient:u64)").replace("block entry(bias:u64,delta:u64)", "block entry(bias:u64,delta:u64,quotient:u64)").replace('shift:u64 = const() {"value":8}', 'scale:u64 = const() {"value":256}').replace("  change_magnitude:u64 = int.shr.checked(delta_magnitude,shift)", "  scaled_quotient:u64 = int.mul.wrap(quotient,scale)\n  quotient_exact:bool = compare.eq(scaled_quotient,delta_magnitude)").replace("change_magnitude", "quotient").replace("  input_ok:bool = bool.and(baseline_ok,exact)", "  grid_and_quotient_ok:bool = bool.and(exact,quotient_exact)\n  input_ok:bool = bool.and(baseline_ok,grid_and_quotient_ok)")
    assert op_count(source4) == 34
    assert all(op not in source4 for op in ["int.div.checked", "int.shr.checked", "call("])
    (v4 / "sequence_bias_checked_quotient_v4.hepta").write_text(source4)
    cases, labels = [], []
    for i, c in enumerate(workload["cases"]):
        b, d = c["arguments"]
        q = abs(signed(d)) // 256
        expected = oracle(b, d)
        assert checked_oracle(b, d, q) == expected
        cases.append({"function": "bias_step_with_quotient", "arguments": [b, d, q], "expected": {"status": "returned", "values": [expected]}})
        labels.append({"kind": "prepared_original_case", "original_index": i})
    for i, c in enumerate(workload["cases"]):
        b, d = c["arguments"]
        if oracle(b, d) == MASK:
            continue
        q = abs(signed(d)) // 256
        assert q > 0
        alternatives = [("one_too_small", q - 1), ("one_too_large", q + 1), ("wrapping_multiply_alias", q + (1 << 56)), ("maximum_u64", MASK)]
        assert len({v for _, v in alternatives}) == 4
        for kind, wrong in alternatives:
            assert checked_oracle(b, d, wrong) == MASK
            cases.append({"function": "bias_step_with_quotient", "arguments": [b, d, wrong], "expected": {"status": "returned", "values": [MASK]}})
            labels.append({"kind": kind, "original_index": i})
    assert len(cases) == len({tuple(c["arguments"]) for c in cases}) == 485
    new_workload = {"schema": workload["schema"], "cases": cases, "warmup_iterations": 0, "repetitions": 1}
    wb4 = (json.dumps(new_workload, separators=(",", ":")) + "\n").encode()
    (v4 / "workload_checked_quotient_v4.json").write_bytes(wb4)
    rows4 = [{"index": i, **labels[i], "arguments_decimal": list(map(str, c["arguments"])), "expected_decimal": str(c["expected"]["values"][0])} for i, c in enumerate(cases)]
    save_json(v4 / "ORACLE_CASES_DECIMAL.json", {"cases": 485, "prepared_original_cases": 421, "wrong_quotient_cases": 64, "accepted_updates": 16, "sentinel_returns": 469, "native_calls": 0, "official_hia_calls": 0, "rows": rows4})
    summary = {"original_source_sha256": sha(old_bytes), "original_workload_sha256": sha(wb), "source_sha256": sha(source4.encode()), "workload_sha256": sha(wb4), "operations": 34, "functions": 1, "blocks": 1, "abi_params": ["u64", "u64", "u64"], "abi_returns": ["u64"], "host_preparation": "abs(signed_i64(raw_delta_q32)) // 256; the supplied quotient is untrusted and checked in HIA", "cases": 485, "prepared_original_cases": 421, "additional_wrong_quotient_cases": 64, "old_two_input_conversion_qualified": False, "native_calls_executed": 0}
    save_json(v4 / "HOST_PREPARATION_MANIFEST.json", summary)
    print(json.dumps({"v3_operations": 216, "v3_fits_original_profile": False, "v4": summary}, sort_keys=True))


if __name__ == "__main__":
    main()
