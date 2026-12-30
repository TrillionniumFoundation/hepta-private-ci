"""Synthetic checks only. These tests never fetch UJI or access PenDigits."""
import json
import unittest

import numpy as np

if __package__:
    from . import pen_repair_eval as trial
else:
    import pen_repair_eval as trial

m = trial.model


class Repair(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((trial.HERE / "pen_repair_weights.json").read_bytes())

    def test_frozen(self):
        self.assertEqual(trial.verify(),
                         "7f2fbe7b8f34020219438d47c98571c57e253d0a95512c624ced6eddb3ad2734")
        for stages in self.manifest["lineages"].values():
            raw = b""
            for stage in stages:
                new = raw + bytes.fromhex(stage["added_hex"])
                self.assertEqual(m.rollback(new, stage["child"], len(raw), stage["parent"]), raw)
                self.assertTrue(stage["new_correct"] > 0 and stage["lost"] == 0)
                self.assertTrue(stage["rollback_exact"] and stage["wrong_probe_rejected"])
                raw = new
            self.assertEqual(len(raw), 800)
            self.assertEqual(len(m.decode(raw)), 32)

    def test_rollback_wrong_head_parent_size(self):
        old = m.Row(1, bytes(16), 1, 2).pack()
        new = old + old
        for head, size, parent in [(m.digest(old), len(old), m.digest(old)),
                                   (m.digest(new), len(old), m.digest(new)),
                                   (m.digest(new), 1, m.digest(new[:1])),
                                   (m.digest(new), len(new), m.digest(new))]:
            with self.assertRaises(ValueError):
                m.rollback(new, head, size, parent)

    def test_bad_fields(self):
        for label, xy, radius, gain in ((10, bytes(16), 1, 2), (0, bytes(17), 1, 2),
                                         (2, b"z"*16, 1, 2), (2, bytes(16), 0, 2),
                                         (0, bytes(16), 1, 1<<30)):
            with self.assertRaises(ValueError):
                m.Row(label, xy, radius, gain).pack()
        with self.assertRaises(ValueError):
            m.decode(bytes(33*25))

    def test_support_and_no_accumulation(self):
        s = np.zeros((4, 10), dtype="i8")
        result = s.copy()
        row = m.Row(2, bytes(16), 10, 57)
        for _ in range(3):
            m.apply(result, s, row, np.array([0, 3, 10, 11]))
        np.testing.assert_array_equal(result[:, 2], [57, 39, 0, 0])
        np.testing.assert_array_equal(result[:, 3], 0)

    def test_guard_and_tie(self):
        before = np.array([[1, 0], [1, 0], [1, 0]])
        y = np.array([0, 1, 1])
        self.assertFalse(m.permitted(before, np.array([[1, 1], [0, 1], [0, 1]]), y))
        self.assertTrue(m.permitted(before, np.array([[1, 0], [0, 1], [1, 0]]), y))
        self.assertFalse(m.permitted(before, before, y))

    def test_reader_equivalence_and_plain_isolation(self):
        packets = [p for _,p in m.initial_anchors()[:17]]
        f = m.features(packets)
        base = m.nearest(f)
        y = m.decide(-(base @ m.WEIGHT["h"]))
        old = m.old.predict(f, m.old.compile_bank(m.old.blank()))["renewal"]
        np.testing.assert_array_equal(y, old)
        changed = base.copy()
        changed[:, :, 2:] = 10000
        np.testing.assert_array_equal(changed @ m.WEIGHT["plain"], base @ m.WEIGHT["plain"])

    def test_ink_up_and_format(self):
        raw = (b"// synthetic\nWORD 6 tst_UPV_W13-02\nNUMSTROKES 2\n"
               b"POINTS 3 # -3 9 -3 9 -2 9\nPOINTS 2 # 18 9 24 9\n"
               b"WORD A trn_UJI_W04-01\nNUMSTROKES 1\nPOINTS 2 # 1 0 1 1\n")
        rows = list(trial.records(raw))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][:3], ("6", "tst_UPV_W13", "02"))
        xy = m.array([rows[0][3]])[0]
        self.assertEqual(xy[1,0], 78)
        np.testing.assert_array_equal(xy[:,1], 50)
        vertical = m.array([trial.resample([[[0,1], [0,5]]])])[0]
        self.assertEqual((vertical[0,1], vertical[-1,1]), (100,0))
        self.assertIsNone(trial.resample([[[0,0],[0,0]]]))
        with self.assertRaises(ValueError):
            list(trial.records(raw.replace(b"POINTS 3", b"POINTS 4")))


if __name__ == "__main__":
    unittest.main()
