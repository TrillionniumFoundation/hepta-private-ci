from pathlib import Path
import json
import os
import unittest
import numpy as np

import slot_fit as s


class Names(unittest.TestCase):
    def test_exchange(self):
        for panel in ("train","selection"):
            for entry in s.text.examples(panel,("shop","air")):
                line,swap = s.canonical(entry.text)
                self.assertEqual(swap,entry.order)
                other,f = s.canonical(s.PATTERN.sub(lambda m: "AB"[int(m.group()=="A")],entry.text))
                self.assertEqual(other,line)
                self.assertNotEqual(f,swap)
        for bad in ("cancel A","cancel A and A","cancel A B and B","cancel AB"):
            with self.assertRaises(ValueError):
                s.canonical(bad)

    def test_map(self):
        y = np.array([0,1,2,3,1,0])
        k = np.array([1,1,1,1,0,0])
        a = s.restore_classes(y,k)
        np.testing.assert_equal(a,[1,0,2,3,1,0])
        np.testing.assert_equal(s.restore_classes(a,k),y)

    @unittest.skipUnless(os.environ.get("TINY"),"pinned model absent")
    def test_activation(self):
        e = s.h.Engine(Path(os.environ["TINY"]))
        rows = s.text.examples("selection",("air",))
        x,y = [s.Inputs(e,rows,k) for k in (False,True)]
        self.assertEqual(len(x.lines),12)
        self.assertEqual([line+[4] for line in x.ids],y.ids)
        for b in (x,y):
            z = np.zeros((12,512))
            z[np.arange(12),b.batch.y] = 5.
            raw,codes = b.map(e,z,2)
            np.testing.assert_equal(raw,b.y)
            np.testing.assert_equal(codes,b.y)

    def test_lock(self):
        lock = json.loads(Path(__file__).with_name("slot_lock.json").read_bytes())
        self.assertFalse(lock["test"])
        for group in lock["table"].values():
            for label,arm in group["methods"].items():
                self.assertEqual(len(arm["rows"]),8)
                def order(item):
                    i = item["selected"]
                    return (-item["defect"],s.task.F(i["net"]),item["correct"],item["legal"],
                            -item["old"]["kl"],-item["old"]["changed"],-item["id"],-i["cut"])
                self.assertEqual(max(arm["rows"],key=order)["id"],arm["chosen"])
