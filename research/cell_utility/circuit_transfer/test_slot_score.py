from hashlib import sha256
import json
import os
from pathlib import Path
import unittest
import numpy as np

import slot_score as q


def read(file):
    return json.loads((q.HERE/file).read_bytes())


class Grade(unittest.TestCase):
    def test_fresh(self):
        rows = q.fresh("air")
        self.assertEqual(len(rows),72)
        self.assertEqual(len(set(q.s.canonical(r.text)[0] for r in rows)),36)
        self.assertEqual([sum(v.teacher==i for v in rows) for i in range(3)],[24]*3)

    def test_lock(self):
        lock = read("slot_lock.json")
        self.assertEqual(sha256((q.HERE/"slot_lock.json").read_bytes()).hexdigest(),q.PIN)
        table = read("slot_score.json")
        self.assertEqual(table["pin"],q.PIN)
        self.assertFalse(table["production"])
        for tag,parts in table["models"].items():
            for name,row in parts.items():
                arm = lock["table"][tag]["methods"][name]
                self.assertEqual(row["idx"],arm["chosen"])
                record = arm["rows"][row["idx"]]
                self.assertEqual(row["cut"],record["selected"]["cut"])
                self.assertEqual(row["matrix"],record["matrix"])
                self.assertEqual(row["old_pass"],all(q.s.h.loss(row[k])==0 for k in ("protection","fresh_old")))

    def test_price(self):
        table = read("slot_score.json")
        for rows in table["models"].values():
            for r in rows.values():
                panel = r["fresh"]
                m = np.array(panel["matrix"])
                np.testing.assert_equal(m.sum(1),[24]*3)
                self.assertEqual(panel["legal"],72-m[:,3].sum())
                self.assertEqual(panel["correct"],np.trace(m))
                a = np.array(panel["service"])
                np.testing.assert_equal(a.sum(1),m.sum(1))
                self.assertEqual(int(a[:,:2].sum()),panel["accepted"])
                self.assertEqual(panel["accepted"],0)
                pairs = [(t,j) for t in range(3) for j in range(3) for _ in range(a[t,j])]
                for phase in q.task.PHASES:
                    self.assertEqual(q.task.show(*zip(*pairs),phase),panel["grade"][str(phase)])
                self.assertEqual(panel["native"]["actions"],0)
                self.assertEqual(panel["native"]["top"],0)

    def test_timing(self):
        x = read("slot_clock.json")
        for r in x["times"].values():
            self.assertEqual(len(r["common"]),5)
            for name,t in r["work"].items():
                self.assertEqual(len(t),5)
                time = np.array(t)[:,0]
                self.assertEqual(r["median"][name],[np.median(time),np.median(time+np.array(r["common"])[:,0])])
        self.assertEqual(x["checks"],q.gate(read("slot_score.json"),x["times"]))
        self.assertFalse(all(x["checks"].values()))

    @unittest.skipUnless(os.environ.get("TINY"),"pinned model absent")
    def test_model(self):
        root = Path(os.environ["TINY"])
        self.assertEqual(q.compare(*q.verify(root),root),read("slot_score.json"))
