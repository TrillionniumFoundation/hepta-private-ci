from pathlib import Path
import unittest
from tempfile import TemporaryDirectory
import numpy as np

from loop_compile import design, save, graphs
from planes_hia import pack, unpack, program
from planes_read import parse


class Lower(unittest.TestCase):
    def check_model(self,cfg,w):
        with TemporaryDirectory() as tmp:
            p = Path(tmp)
            save(p,"model",cfg,w)
            nodes = parse(p/"model.json",p/"model.npz")
            return nodes,program(p/"model.json",p/"model.npz")

    def test_reorder_units(self):
        cfg,w = design(graphs()["dedup"],"field")
        original = self.check_model(cfg,w)
        order = np.random.default_rng(32).permutation(len(w["L0.b1"]))
        w["L0.W1"] = w["L0.W1"][:,order]
        w["L0.b1"] = w["L0.b1"][order]
        w["L0.W2"] = w["L0.W2"][order]
        self.assertEqual(self.check_model(cfg,w),original)

    def test_changed_word(self):
        for name in ("emb.a","emb.f","out.b","out.W","L0.b1","L0.b2","L0.W1","L0.W2"):
            cfg,w = design(graphs()["dedup"],"field")
            w[name].flat[0] += 1
            with self.assertRaises(ValueError):
                self.check_model(cfg,w)
        cfg,w = design(graphs()["dedup"],"field")
        cfg["loops"]["const"] = 5
        with self.assertRaises(ValueError):
            self.check_model(cfg,w)

    def test_repeated_query(self):
        # At state 5 the action is 2. The destination 2 also asks action 2.
        cfg,w = design(graphs()["dedup"],"field")
        row = w["L0.W2"][12]
        row[4],row[2] = 0,1
        with self.assertRaisesRegex(ValueError,"repeated"):
            self.check_model(cfg,w)

    def test_unanswered(self):
        cfg,w = design(graphs()["dedup"],"field")
        row = w["L0.W2"][3]
        row[1],row[0] = 0,1
        with self.assertRaisesRegex(ValueError,"early"):
            self.check_model(cfg,w)

    def test_host(self):
        for k in [np.zeros((0,6),"u1"),np.zeros((65,6),"u1"),np.zeros((1,6)),
                  np.full((3,6),4,"u1"),np.zeros((64,5),"u1")]:
            with self.assertRaises(ValueError):
                pack(k)
        for val,n in [(bytes(24),65),(b"",5),(bytes(24),0)]:
            with self.assertRaises(ValueError):
                unpack(val,n)
