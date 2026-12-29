"""Independent integer/bit-extraction oracles for the isolated shift candidate."""

import hashlib
import json
import os
from pathlib import Path
import random
import sys
import unittest

ROOT = Path(os.environ["CE99_SHIFT_RESEARCH_ROOT"])
sys.path.insert(0, str(ROOT / "candidate-r1"))
import z3 as z
from hepta import hia_safe_core as core
from hepta import hia_safe_core_x64 as x64

COUNTS = {"concrete_core_cases": 0, "symbolic_machine_cases": 0,
          "alias_cases": 0, "instruction_admission_cases": 0}


def shift_document(operation, typ="u64"):
    params = [{"name": "value", "type": typ}, {"name": "count", "type": typ}]
    return {"schema": "hepta.hia.program.v8", "module": "checked_shift_fixture",
        "functions": [{"name": "checked_shift", "params": params, "returns": [typ],
            "effects": ["trap"], "entry": "entry", "blocks": [{"id": "entry", "params": params,
                "ops": [{"op": operation, "args": ["value", "count"], "attrs": {},
                         "out": [{"name": "answer", "type": typ}]}],
                "term": {"op": "ret", "values": ["answer"]}}]}]}


def integer_oracle(operation, word, amount, width):
    mask = (1 << width) - 1
    a, b = word & mask, amount & mask
    if b >= width:
        return "abort", None
    if operation == "int.shl.checked":
        # Deliberately use integer multiplication, not the checker shift expression.
        return "return", (a * (2 ** b)) % (2 ** width)
    return "return", a // (2 ** b)


def bit_oracle(value, count, operation):
    """Bit selection/concatenation, independent of the modeled variable shift."""
    if count == 0:
        return value
    if operation == "shl":
        return z.Concat(z.Extract(63 - count, 0, value), z.BitVecVal(0, count, ctx=value.ctx))
    return z.ZeroExt(count, z.Extract(63, count, value))


def machine_snippet(operation, observation="value", alias=False):
    if alias:
        # MOV RCX,RDI; SHL/SHR RCX,CL; MOV RAX,RCX; RET.
        return bytes.fromhex("48 89 f9 48 d3 " + ("e1" if operation == "shl" else "e9") + " 48 89 c8 c3")
    text = bytes.fromhex("48 89 f8 48 89 f1 48 d3 " + ("e0" if operation == "shl" else "e8"))
    if observation != "value":
        # SETB/SETE AL then AND RAX,255, preserving the observed low-byte result.
        text += bytes.fromhex("40 0f " + ("92" if observation == "cf" else "94") + " c0 48 81 e0 ff 00 00 00")
    return text + b"\xc3"


class CheckedShiftTests(unittest.TestCase):
    def test_pinned_runtime_and_closed_source_identity(self):
        self.assertEqual(z.get_version_string(), "4.15.4")
        record = json.loads((ROOT / "candidate-r1/CANDIDATE_IDENTITY.json").read_text())
        installed = Path(record["installed_package"])
        for name, digest in record["installed_sha256"].items():
            self.assertEqual(hashlib.sha256((installed / name).read_bytes()).hexdigest(), digest)
        identity = core._checker_source_identity()
        for name, pair in record["changed"].items():
            self.assertEqual(identity[name], pair["after"])
        self.assertEqual(core._solver_identity(z)["version"], "4.15.4")

    def test_old_profiles_and_default_decoder_remain_closed(self):
        for name in ("int.shl.checked", "int.shr.checked"):
            checked = core.verify_program(shift_document(name))
            for version in (1, 2):
                with self.assertRaisesRegex(core.SafeCoreRejected, "operation lies outside Safe Core"):
                    core._profile(checked, profile_version=version)
        for direction in ("shl", "shr"):
            with self.assertRaises(x64.SafeCoreMachineRejected):
                x64.decode(machine_snippet(direction))
        for version in (True, 4, "4", "ce99.checked-shifts.r2"):
            with self.assertRaises(core.SafeCoreRejected):
                core._profile_configuration(version)

    def test_new_profile_does_not_admit_signed_or_u16_or_other_schemas(self):
        for typ in ("i8", "i32", "i64", "u16"):
            checked = core.verify_program(shift_document("int.shr.checked", typ))
            with self.assertRaises(core.SafeCoreRejected):
                core._profile(checked, profile_version=core.RESEARCH_VERSION)
        doc = shift_document("int.shl.checked")
        doc["schema"] = "hepta.hia.program.v9"
        with self.assertRaises(core.SafeCoreRejected):
            core._profile(core.verify_program(doc), profile_version=core.RESEARCH_VERSION)

    def test_core_against_big_integer_oracle_including_high_abi_bits(self):
        rng = random.Random(202612290427)
        for typ, width in (("u8", 8), ("u32", 32), ("u64", 64), ("usize", 64)):
            mask = (1 << width) - 1
            values = [0, 1, 2, mask, mask - 1, 1 << (width - 1), (1 << 64) - 1]
            amounts = [0, 1, width - 1, width, width + 1, mask, (1 << 64) - 1]
            pairs = [(a, b) for a in values for b in amounts]
            pairs += [(rng.getrandbits(64), rng.getrandbits(64)) for _ in range(96)]
            pairs += [(rng.getrandbits(64), (rng.getrandbits(64) & ~mask) | rng.randrange(width)) for _ in range(64)]
            for operation in ("int.shl.checked", "int.shr.checked"):
                checked = core.verify_program(shift_document(operation, typ))
                fn, blocks = core._profile(checked, profile_version=core.RESEARCH_VERSION)
                theory = core._Theory(z, 60000)
                theory.arguments(fn)
                coverage, abort, result, memory = theory.merge(theory.reference(fn, blocks, None))
                self.assertTrue(z.is_true(z.simplify(memory == theory.memory)))
                for a, b in pairs:
                    replacements = [(theory.words[0], theory.bv(a)), (theory.words[1], theory.bv(b))]
                    self.assertTrue(z.is_true(z.simplify(z.substitute(coverage, replacements))))
                    kind, expected = integer_oracle(operation, a, b, width)
                    self.assertEqual(z.is_true(z.simplify(z.substitute(abort, replacements))), kind == "abort")
                    if kind == "return":
                        self.assertEqual(z.simplify(z.substitute(result, replacements)).as_long(), expected)
                    COUNTS["concrete_core_cases"] += 1

    def test_bad_count_is_not_a_hardware_mask_and_left_overflow_wraps(self):
        self.assertEqual(integer_oracle("int.shr.checked", 123, 64, 64), ("abort", None))
        self.assertEqual(integer_oracle("int.shl.checked", (1 << 64) - 1, 1, 64), ("return", (1 << 64) - 2))
        self.assertEqual(integer_oracle("int.shr.checked", 1 << 63, 63, 64), ("return", 1))
        # The previous test checks the actual candidate reference against these
        # independent rules; these distinguish two realistic wrong implementations.

    def test_closed_d3_encoding_inventory(self):
        for register in range(16):
            for group in (4, 5):
                code = bytes([0x49 if register >= 8 else 0x48, 0xd3,
                              0xc0 | (group << 3) | (register & 7)])
                decoded = x64.decode(code, checked_shift_forms=True)
                self.assertEqual(decoded[0].args, (register,))
                self.assertEqual(decoded[0].op, "shl_cl" if group == 4 else "shr_cl")
                with self.assertRaises(x64.SafeCoreMachineRejected):
                    x64.decode(code)
                COUNTS["instruction_admission_cases"] += 2
        bad = ["d3 e0", "40 d3 e0", "48 d3 f8", "48 d3 c0", "4c d3 e0",
               "4a d3 e0", "48 d3 a0 00 00 00 00", "48 d3", "66 48 d3 e0"]
        for text in bad:
            with self.assertRaises(x64.SafeCoreMachineRejected):
                x64.decode(bytes.fromhex(text), checked_shift_forms=True)
            COUNTS["instruction_admission_cases"] += 1
        with self.assertRaises(x64.SafeCoreMachineRejected):
            x64.decode(b"\xc3", checked_shift_forms=1)

    def test_native_model_result_cf_zf_for_every_effective_count(self):
        theory = core._Theory(z, 60000)
        value = z.BitVec("oracle_input", 64, ctx=theory.ctx)
        raw_counts = list(range(128)) + [1 << 32, (1 << 63) + 31, (1 << 64) - 1]
        for operation in ("shl", "shr"):
            for observation in ("value", "cf", "zf"):
                for raw_count in raw_counts:
                    binding = {"text": machine_snippet(operation, observation), "entry": 0, "calls": {}}
                    machine = x64.Executor(theory, binding, [value, theory.bv(raw_count)], None,
                                           checked_shift_forms=True)
                    outcomes = machine.run()
                    self.assertEqual(len(outcomes), 1)
                    self.assertEqual(outcomes[0]["kind"], "return")
                    count = raw_count % 64
                    shifted = bit_oracle(value, count, operation)
                    if observation == "value":
                        expected = shifted
                    else:
                        if count == 0:
                            flag = z.Bool("initial_" + observation, ctx=theory.ctx)
                        elif observation == "zf":
                            flag = shifted == 0
                        else:
                            index = 64 - count if operation == "shl" else count - 1
                            flag = z.Extract(index, index, value) == 1
                        expected = z.If(flag, theory.bv(1), theory.bv(0))
                    equality = z.simplify(outcomes[0]["value"] == expected)
                    if not z.is_true(equality):
                        solver = z.Solver(ctx=theory.ctx)
                        solver.set(timeout=1000)
                        solver.add(z.Not(equality))
                        self.assertEqual(solver.check(), z.unsat)
                    COUNTS["symbolic_machine_cases"] += 1

    def test_rcx_destination_reads_old_cl_before_writing(self):
        theory = core._Theory(z, 60000)
        rng = random.Random(202612290428)
        values = [0, 1, 63, 64, 65, (1 << 64) - 1]
        values += [(rng.getrandbits(64) & ~63) | k for k in range(64)]
        for operation in ("shl", "shr"):
            binding = {"text": machine_snippet(operation, alias=True), "entry": 0, "calls": {}}
            for value in values:
                machine = x64.Executor(theory, binding, [theory.bv(value)], None, checked_shift_forms=True)
                result = machine.run()[0]["value"]
                count = value % 64
                expected = value * (2 ** count) % (1 << 64) if operation == "shl" else value // (2 ** count)
                self.assertEqual(z.simplify(result).as_long(), expected)
                COUNTS["alias_cases"] += 1


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(CheckedShiftTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    (ROOT / "UNIT_CASE_COUNTS.json").write_text(json.dumps(COUNTS, indent=2) + "\n")
    raise SystemExit(0 if result.wasSuccessful() else 1)
