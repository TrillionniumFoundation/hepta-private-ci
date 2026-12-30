"""Small deterministic tests. No real checkpoint is mutated."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

import numpy as np

from pft_paged import CAP, Store, digest, identity


class PagedTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.layout = [("a", (3, 3)), ("b", (24,))]
        self.a = np.arange(9, dtype="<f4").reshape(3, 3)
        self.b = np.arange(9, 33, dtype="<f4")
        for name, a in (("a", self.a), ("b", self.b)):
            np.save(self.root/(name+".npy"), a, allow_pickle=False)
        self.raw = self.a.tobytes() + self.b.tobytes()
        self.store = Store(self.root, self.layout, 8)
        self.doc = self.store.build(digest(self.raw))
        self.pin = identity(self.doc["root"])
        # Elements 15/16 straddle both a shard and a page boundary.
        self.edits = [("b", 6, np.array([41, 42], "<f4").tobytes())]
        self.expected = self.raw[:60] + self.edits[0][2] + self.raw[68:]
        self.plan = self.store.patch(self.doc, self.pin, self.edits, {"b"})

    def apply(self, *, doc=None, pin=None, plan=None, expected=None):
        return self.store.reconstruct(doc or self.doc, pin or self.pin, plan or self.plan,
                                      self.edits, {"b"}, expected or digest(self.expected))

    def test_cross_page_edit_and_rollback(self):
        self.assertEqual([len(p["shards"]) for p in self.doc["pages"]], [8, 9])
        self.assertEqual(self.store.shard(4), self.raw[32:40])  # spans tensor boundary
        self.assertEqual(self.store.shard(16), self.raw[-4:])
        self.assertEqual(self.store.reference(self.edits), digest(self.expected))
        child, changed = self.apply()
        self.assertEqual(changed, [7, 8])
        self.assertEqual(child["root"]["predecessor"], self.pin)
        self.assertEqual(child["root"]["generation"], 1)
        self.assertEqual(child["root"]["stream"], digest(self.expected))
        self.assertEqual(self.store.reference(), digest(self.raw))
        self.assertEqual(identity(self.doc["root"]), self.pin)
        self.assertEqual(self.apply()[0], child)

    def test_manifest_and_root_rejections(self):
        for op in ("missing", "swapped", "bad_leaf", "bad_count", "bad_layout", "extra"):
            doc = deepcopy(self.doc)
            if op == "missing":
                doc["pages"].pop()
            elif op == "swapped":
                doc["pages"].reverse()
            elif op == "bad_leaf":
                doc["pages"][0]["shards"][1] = "ab"*32
            elif op == "bad_count":
                doc["root"]["bytes"] += 4
            elif op == "bad_layout":
                doc["root"]["layout"] = "cd"*32
            else:
                doc["root"]["unexpected"] = True
            with self.subTest(op=op), self.assertRaises(ValueError):
                self.apply(doc=doc)
        with self.assertRaises(ValueError):
            self.apply(pin="ef"*32)

    def test_plan_trust_and_child_identity(self):
        for key, value in (("generation", 2), ("parent", "ff"*32), ("generation", True)):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                self.apply(plan={**self.plan, key: value})
        for key in ("before", "after"):
            changed = deepcopy(self.plan)
            changed["entries"][0][key] = "ff"*32
            with self.assertRaises(ValueError):
                self.apply(plan=changed)
        with self.assertRaises(ValueError):
            self.apply(expected="ef"*32)
        child, _ = self.apply()
        with self.assertRaises(ValueError):
            self.apply(doc=child, pin=identity(child["root"]))

    def test_bad_ranges_and_types(self):
        v = np.array([44], dtype="<f4").tobytes()
        cases = [
            [], self.edits * 2, [("a", 0, v)], [("b", 24, v)], [("b", -1, v)],
            [("b", True, v)], [("b", 0, b"")], [("b", 0, v[:3])],
            [("b", 0, v*3)], [("b", 0, np.array([np.inf], "<f4").tobytes())],
            [("b", 0, self.b[:1].tobytes())], [("b", 8, v), ("b", 6, v)],
        ]
        for i, edits in enumerate(cases):
            with self.subTest(case=i), self.assertRaises(ValueError):
                self.store.patch(self.doc, self.pin, edits, {"b"})

    def test_corrupt_untouched_parameter(self):
        changed = self.a.copy()
        changed[0, 0] = 77
        np.save(self.root/"a.npy", changed)
        with self.assertRaisesRegex(ValueError, "shard bytes"):
            self.apply()

    def test_shape_endian_and_finiteness(self):
        for array in (self.a.astype(">f4"), self.a.astype("<f8"),
                      self.a.ravel(), np.asfortranarray(self.a)):
            np.save(self.root/"a.npy", array, allow_pickle=False)
            with self.assertRaises(ValueError):
                Store(self.root, self.layout, 8)
        self.a[0, 0] = np.nan
        np.save(self.root/"a.npy", self.a)
        with self.assertRaisesRegex(ValueError, "nonfinite"):
            self.store.reference()

    def test_length_and_capacity(self):
        f = self.root/"a.npy"
        raw = f.read_bytes()
        for broken in (raw[:-1], raw+b"x"):
            f.write_bytes(broken)
            with self.assertRaises(ValueError):
                Store(self.root, self.layout, 8)
        f.write_bytes(raw)
        for cap in (0, 5, CAP+4):
            with self.assertRaises(ValueError):
                Store(self.root, self.layout, cap)
        with self.assertRaises(ValueError):
            Store(self.root, self.layout*2, 8)
        with self.assertRaisesRegex(ValueError, "parent stream"):
            self.store.build("00"*32)


if __name__ == "__main__":
    unittest.main()
