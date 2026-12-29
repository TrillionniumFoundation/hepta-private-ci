"""Deterministic, independent integer-oracle checks; no HIA tool calls.

The tiny text evaluator covers only the authored straight-line instruction
spelling. It is neither the HIA frontend nor a Core/native proof checker.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import re
import time
import unittest

import reference as ref

ROOT = Path(__file__).resolve().parent
SEED = 0xCE99128
RANDOM_DRAWS = 10_000
R1_BLOB = "10e6bacdbd804fa2c47abd78ec9ad3142a2ec04e"
R1_DELTAS = [887683, 6879546, 11495500, 13759092, 1775367, 10563432]
R1_BUDGET = 18014398509481984
R1_SUM = 484313290792382
R1_REMAINDER = 17530085218689602


def text_program():
    """Parse this restricted instruction list, without admitting HIA Core."""
    source = (ROOT / "consume_edit_budget_u128.hepta").read_text()
    lines = source.splitlines()
    assert lines[:3] == [
        "hia-asm.v1 hepta.hia.program.v8 hepta_head_edit_budget_u128",
        "fn consume_edit_budget_u128(hi:u64,lo:u64,delta:u64,part:bool) -> (u64) effects(trap) entry(entry)",
        "block entry(hi:u64,lo:u64,delta:u64,part:bool)"]
    assert lines[-2:] == ["  ret(answer)", "end"]
    pattern = re.compile(r"  ([a-z_0-9]+):(u64|bool) = ([a-z.]+)\(([^()]*)\)(?: (\{.*\}))?")
    operations = []
    declared = {"hi": "u64", "lo": "u64", "delta": "u64", "part": "bool"}
    for line in lines[3:-2]:
        match = pattern.fullmatch(line)
        assert match is not None, line
        name, kind, opcode, arguments, attributes = match.groups()
        args = arguments.split(",") if arguments else []
        attrs = json.loads(attributes) if attributes else {}
        assert name not in declared and all(value in declared for value in args)
        declared[name] = kind
        operations.append((name, kind, opcode, args, attrs))
    assert 1 <= len(operations) <= 64
    return source, operations


def text_model(operations, hi, lo, delta, part):
    """Straight-line u64 evaluation with explicit checked-operation abort."""
    ref.abi(hi, lo, delta, part)
    values = dict(hi=hi, lo=lo, delta=delta, part=part)
    for name, kind, opcode, arguments, attributes in operations:
        args = [values[key] for key in arguments]
        if opcode == "const":
            assert not args and set(attributes) == {"value"}
            value = attributes["value"]
        elif opcode == "bit.and":
            value = args[0] & args[1]
        elif opcode == "int.shr.checked":
            if not 0 <= args[1] < 64:
                raise ref.BudgetAbort("shift count")
            value = args[0] >> args[1]
        elif opcode == "int.shl.checked":
            if not 0 <= args[1] < 64:
                raise ref.BudgetAbort("shift count")
            value = args[0] << args[1]
            if value > ref.U64:
                raise ref.BudgetAbort("left-shift overflow")
        elif opcode == "int.mul.wrap":
            value = (args[0] * args[1]) & ref.U64
        elif opcode == "int.add.wrap":
            value = (args[0] + args[1]) & ref.U64
        elif opcode == "int.sub.wrap":
            value = (args[0] - args[1]) & ref.U64
        elif opcode == "int.add.checked":
            value = args[0] + args[1]
            if value > ref.U64:
                raise ref.BudgetAbort("addition overflow")
        elif opcode == "int.sub.checked":
            value = args[0] - args[1]
            if value < 0:
                raise ref.BudgetAbort("subtraction underflow")
        elif opcode == "compare.lt":
            value = args[0] < args[1]
        elif opcode == "select":
            assert type(args[0]) is bool
            value = args[1] if args[0] else args[2]
        else:
            raise AssertionError("unknown local-model opcode " + opcode)
        assert (type(value) is bool) if kind == "bool" else (
            type(value) is int and 0 <= value <= ref.U64)
        values[name] = value
    return values["answer"]


def checked_vector(operations, hi, lo, delta, label):
    row = ref.check_case(hi, lo, delta)
    for part, key in ((False, "newlo"), (True, "newhi")):
        try:
            value = text_model(operations, hi, lo, delta, part)
        except ref.BudgetAbort:
            value = None
        expected = None if row["abort"] else int(row[key])
        assert value == expected, (label, part, row, value)
    return dict(label=label, **row)


def boundary_deltas():
    values = {0, ref.U64}
    for bit in range(65):
        for adjustment in (-1, 0, 1):
            value = (1 << bit) + adjustment
            if 0 <= value <= ref.U64:
                values.add(value)
    return sorted(values)


def boundary_budgets(delta):
    square = delta ** 2
    hi, lo = ref.split_budget(square)
    possible = {0, 1, ref.U64, 1 << 64, ref.U128,
                square - 1, square, square + 1,
                square + ref.U64, square + (1 << 64),
                (hi << 64), (hi << 64) | ref.U64,
                (hi + 1) << 64}
    return sorted(value for value in possible if 0 <= value <= ref.U128)


def random_cases():
    rng = random.Random(SEED)
    for index in range(RANDOM_DRAWS):
        delta = rng.getrandbits(64)
        square = delta ** 2
        for label, budget in (("uniform", rng.getrandbits(128)),
                              ("exact", square), ("below", square - 1),
                              ("above", square + 1)):
            if 0 <= budget <= ref.U128:
                yield f"random_{index}_{label}", *ref.split_budget(budget), delta


def r1_cases(operations):
    raw = (ROOT / "rust_probe_v2.json").read_bytes()
    actual_blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    assert actual_blob == R1_BLOB
    fixture = json.loads(raw)
    deltas = [abs(a - b) for a, b in zip(fixture["anchor_q24"], fixture["weights_q24"])]
    assert deltas == R1_DELTAS
    budget = fixture["maximum_delta_l2_q24"] ** 2
    assert budget == R1_BUDGET
    assert sum(delta ** 2 for delta in deltas) == int(fixture["edit_squared_l2_q48"]) == R1_SUM
    rows = []
    for index, delta in enumerate(deltas):
        row = checked_vector(operations, *ref.split_budget(budget), delta, f"r1_step_{index}")
        assert not row["abort"]
        budget = (int(row["newhi"]) << 64) | int(row["newlo"])
        rows.append(row)
    assert budget == R1_REMAINDER
    too_small = R1_SUM - 1
    abort_index = None
    for index, delta in enumerate(deltas):
        row = checked_vector(operations, *ref.split_budget(too_small), delta,
                             f"r1_one_short_step_{index}")
        rows.append(row)
        if row["abort"]:
            abort_index = index
            break
        too_small = (int(row["newhi"]) << 64) | int(row["newlo"])
    assert abort_index == 5
    return dict(probe_git_blob=R1_BLOB, deltas=[str(x) for x in deltas],
                starting_budget=str(R1_BUDGET), sum_squared=str(R1_SUM),
                final_budget=str(budget), one_short_abort_index=abort_index,
                vectors=rows)


def negative_controls(operations):
    """Concrete counterexamples to tempting incorrect narrower operations."""
    examples = []
    # Truncating delta to u32 loses the complete high-half charge.
    delta = 1 << 32
    row = checked_vector(operations, 0, 0, delta, "reject_truncated_u32_delta")
    assert row["abort"] and (delta & ref.MASK32) ** 2 == 0
    examples.append(dict(control="u32_delta_truncation", vector=row, bad_accepts=True))
    # A wrapping u64 square of the largest delta is 1, but the full square is not.
    delta = ref.U64
    row = checked_vector(operations, 0, 1, delta, "reject_wrapping_u64_square")
    assert row["abort"] and (delta * delta) & ref.U64 == 1
    examples.append(dict(control="u64_square_truncation", vector=row, bad_accepts=True))
    # Missing the low-product addition carry understates the high square by one.
    square = ref.square_limbs(delta)
    assert square.carry == 1
    bad_budget = ((square.phi - 1) << 64) | square.plo
    row = checked_vector(operations, *ref.split_budget(bad_budget), delta, "reject_missing_square_carry")
    assert row["abort"]
    examples.append(dict(control="missing_square_carry", vector=row, bad_accepts=True))
    # Missing the subtraction borrow increases the answer by 2**64.
    row = checked_vector(operations, 1, 0, 1, "subtract_low_limb_borrow")
    assert not row["abort"] and int(row["newhi"]) == 0 and int(row["newlo"]) == ref.U64
    examples.append(dict(control="missing_budget_borrow", vector=row,
                         bad_newhi="1", bad_newlo=str(ref.U64)))
    # Computing/returning low only cannot skip either high underflow check.
    for hi, lo, delta, label in [(0, 0, 1, "borrow_underflow"),
                                (0, ref.U64, 1 << 32, "high_limb_underflow")]:
        row = checked_vector(operations, hi, lo, delta, "low_part_must_abort_" + label)
        assert row["abort"]
        examples.append(dict(control="unguarded_low_return_" + label, vector=row, bad_accepts=True))
    return examples


class DomainControls(unittest.TestCase):
    def test_abi_rejects_out_of_range_and_boolean_integer_substitution(self):
        for index in range(3):
            for invalid in (-1, 1 << 64, True, 1.0):
                args = [0, 0, 0, False]
                args[index] = invalid
                for model in (ref.candidate_limb, ref.bigint_reference):
                    with self.assertRaises(ValueError):
                        model(*args)
        for part in (0, 1, 2, None, "high"):
            for model in (ref.candidate_limb, ref.bigint_reference):
                with self.assertRaises(ValueError):
                    model(0, 0, 0, part)

    def test_largest_signed_coordinate_difference_uses_full_u64_delta(self):
        delta = abs(-(1 << 63) - ((1 << 63) - 1))
        self.assertEqual(delta, ref.U64)
        square = ref.square_limbs(delta)
        self.assertEqual(square.phi, ref.U64 - 1)
        self.assertEqual(square.plo, 1)
        self.assertEqual(square.phi_base, ref.U64 - 2)
        self.assertEqual(square.thi, (1 << 33) - 4)

    def test_two_read_only_calls_have_no_order_or_replay_dependence(self):
        arguments = (ref.U64, 0, (1 << 63) + 1)
        low = ref.candidate_limb(*arguments, False)
        high = ref.candidate_limb(*arguments, True)
        self.assertEqual(ref.candidate_limb(*arguments, True), high)
        self.assertEqual(ref.candidate_limb(*arguments, False), low)
        self.assertEqual((high << 64) | low,
                         (arguments[0] << 64) - arguments[2] ** 2)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    destination = Path(args.output)
    if destination.exists():
        parser.error("refusing to overwrite an existing verification")
    destination.mkdir()
    started = time.perf_counter()
    source, operations = text_program()
    count = Counter()
    digest = hashlib.sha256()
    boundary = []
    for delta in boundary_deltas():
        for budget in boundary_budgets(delta):
            row = checked_vector(operations, *ref.split_budget(budget), delta, "boundary")
            boundary.append(row)
            count["boundary_cases"] += 1
            count["boundary_abort" if row["abort"] else "boundary_success"] += 1
            digest.update((json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n").encode())
    for label, hi, lo, delta in random_cases():
        row = checked_vector(operations, hi, lo, delta, label)
        count["random_cases"] += 1
        count["random_abort" if row["abort"] else "random_success"] += 1
        digest.update((json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n").encode())
    r1 = r1_cases(operations)
    negative = negative_controls(operations)
    with (destination / "domain-tests.txt").open("w") as stream:
        result = unittest.TextTestRunner(stream=stream, verbosity=2).run(
            unittest.defaultTestLoader.loadTestsFromTestCase(DomainControls))
    assert result.wasSuccessful()
    selected = {0, 1, (1 << 31) - 1, 1 << 31, (1 << 32) - 1,
                1 << 32, (1 << 32) + 1, (1 << 63) - 1, 1 << 63,
                (1 << 63) + 1, ref.U64 - 1, ref.U64}
    native = []
    for delta in sorted(selected):
        for label, budget in (("one_below", delta ** 2 - 1),
                              ("exact", delta ** 2), ("one_above", delta ** 2 + 1),
                              ("maximum_budget", ref.U128)):
            if 0 <= budget <= ref.U128:
                native.append(checked_vector(operations, *ref.split_budget(budget), delta, label))
    native += r1["vectors"]
    native += [row["vector"] for row in negative]
    summary = dict(schema="hepta.hia.u128-budget.python-reference.v1",
                   hia_instruction_count=len(operations), hia_return_terminators=1,
                   counts=dict(count), random_seed=SEED, random_draws=RANDOM_DRAWS,
                   combined_case_digest=digest.hexdigest(), domain_tests=result.testsRun,
                   r1=r1, negative_controls=negative,
                   source_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                  for p in (ROOT/"reference.py", Path(__file__),
                                            ROOT/"consume_edit_budget_u128.hepta",
                                            ROOT/"rust_probe_v2.json")},
                   elapsed_seconds=time.perf_counter()-started,
                   validation_scope="Python limb model and restricted authored-text evaluator versus independent arbitrary-precision oracle",
                   hia_tools_called=0, core_admission_verified=False,
                   native_object_emitted=False, native_execution_verified=False,
                   independent_lowering_refinement_proved=False,
                   production_default_changed=False,
                   unsupported_proof_scope_pending=["int.shr.checked", "int.shl.checked"])
    (destination/"VALIDATION.json").write_text(json.dumps(summary, indent=2)+"\n")
    (destination/"BOUNDARY_CASES.json").write_text(json.dumps(boundary, indent=2)+"\n")
    (destination/"NATIVE_CASE_INDEX.json").write_text(json.dumps(
        {"schema":"hepta.hia.u128-budget.native-cases.unexecuted.v1",
         "native_executed":False, "part_false":"newlo", "part_true":"newhi",
         "same_original_inputs_required":True, "cases":native}, indent=2)+"\n")
    print(json.dumps({k:v for k,v in summary.items() if k not in ("r1", "negative_controls")},indent=2))
    print(json.dumps({"r1_final":r1["final_budget"],"r1_one_short_abort_index":r1["one_short_abort_index"],
                      "negative_controls":len(negative),"native_vectors_unexecuted":len(native)}))


if __name__ == "__main__":
    main()
