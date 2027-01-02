"""Independent saved-byte, grid feasibility and bounded admission checks."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest import mock

from .arithmetic import Budget, Refusal
from .model import Model, Tree
from . import saving


def model_from_row(row, floor=F(1, 32)):
    budget = Budget()
    width = len(row)
    children = (tuple(range(1, width + 1)),) + ((),) * width
    tree = Tree.build(children, (floor,) + (None,) * width,
                      (None,) + tuple(range(width)), budget)
    return Model.build(tree, ((tuple(row),),), budget)


def new_manifest(raw, **updates):
    record = json.loads(raw)
    record.update(updates)
    return json.dumps(record, sort_keys=True, separators=(",", ":")).encode()


def compositions(total, width):
    """Independent exhaustive simplex lattice for tiny test rows."""
    if width == 1:
        yield (total,)
    else:
        for value in range(total + 1):
            for suffix in compositions(total - value, width - 1):
                yield (value,) + suffix


class SavedBytesIndependentTests(unittest.TestCase):
    def test_real_file_roundtrip_and_independent_binary64_words(self):
        original = model_from_row((F(1, 2), F(1, 4), F(1, 4)))
        budget = Budget()
        manifest, payload = saving.encode(original, 53, budget)
        # The oracle uses the declared wire format directly, not the decoder.
        words = tuple(F.from_float(pair[0]) for pair in struct.iter_unpack("<d", payload))
        self.assertEqual(words, original.rows[0][0])
        self.assertEqual(len(payload), 24)
        with tempfile.TemporaryDirectory(prefix="pft-saving-test-") as directory:
            root = Path(directory)
            (root / "manifest.json").write_bytes(manifest)
            (root / "parameters.f64le").write_bytes(payload)
            restored = saving.decode((root / "manifest.json").read_bytes(),
                                      (root / "parameters.f64le").read_bytes(), budget)
        self.assertEqual(restored.rows, original.rows)
        self.assertEqual(restored.tree, original.tree)
        self.assertEqual(restored.identity, original.identity)
        self.assertGreater(budget.operations, 0)

    def test_depth_four_53bit_nodes_keep_more_than_binary64_path_precision(self):
        budget = Budget()
        children = ((1, 2), (3, 4), (), (5, 6), (), (7, 8), (), (), ())
        tokens = (None, None, 0, None, 1, None, 2, 3, 4)
        delta = F(1, 1 << 54)
        tree = Tree.build(children, tuple(delta if row else None for row in children),
                          tokens, budget)
        q = F((1 << 53) - 1, 1 << 53)
        original = Model.build(tree, (((q, 1-q),) * 4,), budget)
        raw, payload = saving.encode(original, 53, budget)
        restored = saving.decode(raw, payload, budget)
        exact = restored.leaf_probability(0, 3, budget)
        self.assertEqual(exact, q ** 4)
        self.assertEqual(exact.denominator.bit_length(), 213)
        self.assertNotEqual(exact, F.from_float(float(q) ** 4))
        self.assertEqual(sum(restored.leaf_probability(0, t, budget) for t in range(5)), F(1))
        self.assertGreater(budget.peak_bits, 53)

    def test_duplicate_json_key_and_extra_missing_fields_refused(self):
        model = model_from_row((F(1, 2), F(1, 2)))
        raw, payload = saving.encode(model, 4, Budget())
        duplicate = raw[:-1] + b',"precision":4}'
        with self.assertRaises(Refusal):
            saving.decode(duplicate, payload, Budget())
        for key in json.loads(raw):
            record = json.loads(raw)
            del record[key]
            with self.subTest(missing=key), self.assertRaises(Refusal):
                saving.decode(json.dumps(record).encode(), payload, Budget())
        with self.assertRaises(Refusal):
            saving.decode(new_manifest(raw, unexpected=True), payload, Budget())

    def test_payload_and_metadata_tampering_refused(self):
        model = model_from_row((F(1, 2), F(1, 4), F(1, 4)))
        raw, payload = saving.encode(model, 4, Budget())
        corrupt = bytes([payload[0] ^ 1]) + payload[1:]
        cases = [(raw, corrupt), (new_manifest(raw, model_identity="0" * 64), payload),
                 (new_manifest(raw, precision=True), payload),
                 (new_manifest(raw, components=True), payload),
                 (new_manifest(raw, payload_bytes=True), payload)]
        for data in (payload[:-1], payload + b"\x00" * 8):
            cases.append((new_manifest(raw, payload_bytes=len(data),
                          payload_sha256=hashlib.sha256(data).hexdigest()), data))
        for value in (float("nan"), float("inf"), -float("inf"), -0.5, 0.0, 0.625):
            data = struct.pack("<d", value) + payload[8:]
            cases.append((new_manifest(raw, payload_sha256=hashlib.sha256(data).hexdigest()), data))
        for index, (manifest, data) in enumerate(cases):
            with self.subTest(case=index), self.assertRaises(Refusal):
                saving.decode(manifest, data, Budget())

    def test_saved_parameter_grid_refused_independently_of_f64_exactness(self):
        model = model_from_row((F(1, 8), F(7, 8)), F(1, 32))
        raw, payload = saving.encode(model, 3, Budget())
        with self.assertRaises(Refusal):
            saving.decode(new_manifest(raw, precision=2), payload, Budget())

    def test_non_dyadic_input_and_invalid_precision_refused(self):
        model = model_from_row((F(1, 3), F(2, 3)))
        with self.assertRaises(Refusal):
            saving.encode(model, 53, Budget())
        exact = model_from_row((F(1, 2), F(1, 2)))
        for precision in (True, 0, 54, F(2)):
            with self.subTest(precision=precision), self.assertRaises(Refusal):
                saving.encode(exact, precision, Budget())

    def test_noncanonical_floors_refused(self):
        model = model_from_row((F(1, 2), F(1, 2)))
        raw, payload = saving.encode(model, 4, Budget())
        for text in ("01/32", "1/032", "+1/32", "0.03125", "2/64", " 1/32", "1e-5"):
            floors = [text, None, None]
            with self.subTest(text=text), self.assertRaises(Refusal):
                saving.decode(new_manifest(raw, deltas=floors), payload, Budget())

    def test_large_exponent_refused_before_unbounded_fraction_parser(self):
        model = model_from_row((F(1, 2), F(1, 2)))
        raw, payload = saving.encode(model, 4, Budget())
        malformed = new_manifest(raw, deltas=["1e999999999999999999999", None, None])
        # This sentinel prevents allocation and proves textual admission occurs
        # before a parser that can expand a short exponent into a huge integer.
        with mock.patch.object(saving, "Fraction", side_effect=AssertionError("unbounded parser reached")):
            with self.assertRaises(Refusal):
                saving.decode(malformed, payload, Budget())

    def test_byte_and_cumulative_operation_budgets_refused(self):
        model = model_from_row((F(1, 2), F(1, 2)))
        raw, payload = saving.encode(model, 4, Budget())
        with self.assertRaises(Refusal):
            saving.encode(model, 4, Budget(limit=1))
        with self.assertRaises(Refusal):
            saving.decode(raw, payload, Budget(limit=1))
        with mock.patch.object(saving, "MAX_BYTES", len(raw)-1):
            with self.assertRaises(Refusal):
                saving.encode(model, 4, Budget())
            with self.assertRaises(Refusal):
                saving.decode(raw, payload, Budget())
        with mock.patch.object(saving, "MAX_BYTES", len(payload)-1):
            with self.assertRaises(Refusal):
                saving.encode(model, 4, Budget())
        budget = Budget(limit=2)
        saving.encode(model, 4, budget)
        with self.assertRaises(Refusal):
            saving.encode(model, 4, budget)


class DyadicProjectionIndependentTests(unittest.TestCase):
    def test_grid_projection_matches_exhaustive_small_simplex(self):
        parent = model_from_row((F(1, 2), F(1, 4), F(1, 4)))
        scale, c, floor = 16, F(1, 2), F(1, 32)
        lower = tuple(max(floor, c * v) for v in parent.rows[0][0])
        for numerator in range(10, 27):
            target = (F(numerator, 40), F(1, 8), F(7, 8)-F(numerator, 40))
            if not all(q >= ell for q, ell in zip(target, lower)):
                continue
            candidate = Model.build(parent.tree, ((target,),), Budget())
            projected = saving.quantize(parent, candidate, c, 4, Budget())
            actual = projected.rows[0][0]
            feasible = [tuple(F(n, scale) for n in row) for row in compositions(scale, 3)
                        if all(F(n, scale) >= ell for n, ell in zip(row, lower))]
            objective = lambda row: sum((a-b)**2 for a, b in zip(row, target))
            with self.subTest(target=target):
                self.assertEqual(sum(actual), F(1))
                self.assertTrue(all(q >= ell for q, ell in zip(actual, lower)))
                self.assertEqual(objective(actual), min(map(objective, feasible)))
                self.assertTrue(all((q*scale).denominator == 1 for q in actual))

    def test_positive_and_negative_rounding_residuals(self):
        parent = model_from_row((F(1, 2), F(1, 4), F(1, 4)))
        cases = ((F(1, 2), (F(1, 3),)*3, (F(3, 8), F(5, 16), F(5, 16))),
                 (F(9, 10), (F(9, 20), F(9, 40), F(13, 40)), parent.rows[0][0]))
        for c, target, expected in cases:
            candidate = Model.build(parent.tree, ((target,),), Budget())
            result = saving.quantize(parent, candidate, c, 4, Budget())
            self.assertEqual(result.rows[0][0], expected)

    def test_retention_survives_actual_saved_byte_roundtrip(self):
        budget = Budget()
        parent = model_from_row((F(1, 2), F(1, 4), F(1, 4)))
        candidate = Model.build(parent.tree, (((F(1, 3),)*3,),), budget)
        saved = saving.quantize(parent, candidate, F(1, 2), 53, budget)
        raw, payload = saving.encode(saved, 53, budget)
        decoded = saving.decode(raw, payload, budget)
        row = decoded.rows[0][0]
        self.assertEqual(sum(row), F(1))
        self.assertTrue(all(q >= max(F(1, 32), old/2) for q, old in zip(row, parent.rows[0][0])))
        self.assertEqual(decoded.identity, saved.identity)

    def test_invalid_anchor_retention_and_budget_refused(self):
        parent = model_from_row((F(1, 2), F(1, 2)))
        too_far = Model.build(parent.tree, (((F(1, 8), F(7, 8)),),), Budget())
        with self.assertRaises(Refusal):
            saving.quantize(parent, too_far, F(1, 2), 4, Budget())
        non_dyadic = model_from_row((F(1, 3), F(2, 3)))
        with self.assertRaises(Refusal):
            saving.quantize(non_dyadic, non_dyadic, F(1, 2), 53, Budget())
        for c in (F(0), F(1), F(-1), True):
            with self.subTest(c=c), self.assertRaises(Refusal):
                saving.quantize(parent, parent, c, 4, Budget())
        before = parent.rows
        with self.assertRaises(Refusal):
            saving.quantize(parent, parent, F(1, 2), 4, Budget(limit=1))
        self.assertEqual(parent.rows, before)


if __name__ == "__main__":
    unittest.main()
