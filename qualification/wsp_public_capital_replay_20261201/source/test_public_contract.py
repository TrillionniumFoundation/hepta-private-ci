"""Two public contract controls only. No Torch, model, tasks import or download."""
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import unittest

spec = importlib.util.spec_from_file_location("capital_contract_under_test",
                                             Path(__file__).with_name("edit_contract.py"))
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)


def f32(value):
    return struct.unpack("<f", struct.pack("<f", value))[0]


def words(values):
    return b"".join(struct.pack("<f", x) for x in values)


class PublicContractControls(unittest.TestCase):
    def test_01_key_value_and_exact_unit_addressing(self):
        # Independent storage-coordinate oracle: gate/up address a row;
        # down addresses a column. No Qwen weights are constructed here.
        prefix = "model.layers.14.mlp."
        gate, up, down = [prefix + x + ".weight" for x in ("gate_proj", "up_proj", "down_proj")]
        self.assertEqual(C.selected_names("KEY_ONLY"), (gate, up))
        self.assertEqual(C.selected_names("VALUE_ONLY"), (down,))
        self.assertEqual(C.selected_names("FULL"), (gate, up, down))
        self.assertEqual(C.selected_names("KEEP"), ())
        self.assertEqual(C.selected_names("KEEP_ICL16"), ())
        for name, shape in ((gate, (4864, 896)), (up, (4864, 896)), (down, (896, 4864))):
            indices = C.expected_indices(name)
            coordinates = [divmod(i, shape[1]) for i in indices]
            expected = ([(4234, column) for column in range(896)] if name != down
                        else [(row, 4234) for row in range(896)])
            self.assertEqual(coordinates, expected)
            self.assertEqual(len(set(indices)), 896)
            C.validate_descriptor(name, shape, indices)
            shifted = tuple(i + 1 for i in indices)
            with self.assertRaises(ValueError):
                C.validate_descriptor(name, shape, shifted)
            with self.assertRaises(ValueError):
                C.validate_descriptor(name, shape, indices[:-1] + (indices[0],))
        with self.assertRaises(ValueError):
            C.validate_descriptor(down, (4864, 896), C.expected_indices(down))
        with self.assertRaises(ValueError):
            C.selected_names("ADAPTIVE_EDIT")

    def test_02_copy_restoration_and_partial_failure(self):
        # This is a concrete FP32 counterexample to subtract-delta restoration.
        base, delta = f32(1), f32(2 ** 24)
        applied = f32(base + delta)
        self.assertEqual(words([applied]), words([delta]))
        self.assertNotEqual(words([f32(applied - delta)]), words([base]))
        original = [base, f32(3), f32(5), f32(7)]
        expected_hash = hashlib.sha256(words(original)).hexdigest()
        for failure in (None, "partial_apply", "evaluation", "unowned_parameter"):
            values = list(original)
            calls = {"apply": 0, "evaluate": 0, "restore": 0}
            work, receipts = {}, []
            def emit(current):
                receipts.append(json.loads(json.dumps(current)))
            def apply(arm):
                self.assertEqual(arm, "FULL")
                calls["apply"] += 1
                values[0] = f32(values[0] + delta)
                if failure == "partial_apply":
                    raise RuntimeError("manufactured apply interruption")
                values[1], values[2] = f32(11), f32(13)
            def evaluate():
                calls["evaluate"] += 1
                if failure == "evaluation":
                    raise RuntimeError("manufactured evaluation interruption")
                if failure == "unowned_parameter":
                    values[3] = f32(17)
                return {"public_result": 1}
            def restore():
                calls["restore"] += 1
                values[:3] = original[:3]  # only the three owned locations
                actual = hashlib.sha256(words(values)).hexdigest()
                return {"verified": actual == expected_hash,
                        "actual_sha256": actual, "original_sha256": expected_hash}
            if failure is None:
                returned = C.run_transaction("FULL", apply, evaluate, restore, emit, work)
                self.assertEqual(returned, {"public_result": 1})
                self.assertTrue(work["transaction_returned"])
            else:
                with self.assertRaises(C.CellFailure):
                    C.run_transaction("FULL", apply, evaluate, restore, emit, work)
                self.assertFalse(work["transaction_returned"])
            self.assertEqual(calls["apply"], 1)
            self.assertEqual(calls["evaluate"], 0 if failure == "partial_apply" else 1)
            self.assertEqual(calls["restore"], 1)
            self.assertTrue(work["restoration_attempted"])
            self.assertTrue(receipts[-1]["restoration_attempted"])
            if failure == "unowned_parameter":
                self.assertFalse(work["restoration_verified"])
                self.assertFalse(work["restoration"]["verified"])
                self.assertIn("restoration_error", work)
            else:
                self.assertEqual(words(values), words(original))
                self.assertTrue(work["restoration_verified"])
                if failure is not None:
                    self.assertIn("primary_error", work)


if __name__ == "__main__":
    unittest.main(verbosity=2)
