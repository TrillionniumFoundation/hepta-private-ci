import json
from pathlib import Path
from statistics import median
import unittest

import numpy as np
import cell_layout as e


def direct(choices,assign):
    uncertain = choices.sum(axis=1)>1
    selected = choices[uncertain]
    return [int(selected[:,np.array(assign)==k].any(axis=1).sum()) for k in range(4)]


class Layout(unittest.TestCase):
    def test_disjoint_and_coincident(self):
        rows = np.eye(60,dtype=bool)
        self.assertEqual(e.learn(e.masks(rows)),(e.START,[0]))
        rows[0,15] = True
        rows = np.vstack([rows,rows[[0]]])
        bits = e.masks(rows)
        self.assertEqual(e.loads(bits,e.START),[2,2,0,0])
        learned,costs = e.learn(bits)
        self.assertEqual(costs,[6,4])
        self.assertEqual(learned[0],learned[15])
        self.assertEqual(direct(rows,learned),e.loads(bits,learned))
        with self.assertRaises(ValueError):
            e.owners([0]*60)

    def test_all_swaps(self):
        random = np.random.default_rng(216)
        rows = random.random((78,60))<0.05
        rows[np.arange(len(rows)),random.integers(0,60,len(rows))] = True
        layout = list(e.perm(8))
        options = []
        initial = e.criterion(direct(rows,layout))
        for i in range(60):
            for j in range(i+1,60):
                if layout[i]!=layout[j]:
                    other = layout.copy()
                    other[i],other[j] = other[j],other[i]
                    load = direct(rows,other)
                    if e.criterion(load)<initial:
                        options.append((e.criterion(load),sum(load),i,j))
        self.assertEqual(min(options,default=None),e.step(e.masks(rows),layout))

    def test_equal_scores_and_negative(self):
        a = np.ones((3,60),dtype=bool)
        table = np.full((3,60),-100,dtype="i8")
        a[0] = False
        a[0,0] = True
        table[1,4] = table[1,25] = -5
        for i in range(10):
            self.assertEqual(e.apply(table,a,e.perm(i)),[2]*4)

    def test_results(self):
        data = json.loads((Path(__file__).with_name("cell_layout.json")).read_bytes())
        for k,item in data["states"].items():
            self.assertEqual(item["summary"]["random_median"],median(item["random_totals"]))
            self.assertEqual(len(item["random_totals"]),99)
            for f in item["folds"]:
                self.assertTrue(all(x>y for x,y in zip(f["train_cost"],f["train_cost"][1:])))
                for m in f["methods"].values():
                    order = tuple(map(int,m["order"]))
                    e.owners(order)
                    self.assertEqual(sum(m["counts"]),m["edges"])
                    self.assertEqual(max(m["counts"]),m["peak"])
                    self.assertEqual(sum(a!=b for a,b in zip(e.START,order)),m["moved"])
                    self.assertEqual(m["install"],8576*m["moved"]+60*int(m["moved"]>0))
            self.assertEqual(sum(f["n"] for f in item["folds"]),8640)
        self.assertFalse(data["states"]["3"]["peak_pass"])
        for f in data["states"]["7"]["folds"]:
            a,b = f["methods"]["original"],f["methods"]["learned"]
            self.assertLess(b["edges"],a["edges"])
            self.assertLessEqual(b["peak"],a["peak"])
            # Even fractional replays cannot both amortize movement and beat local.
            self.assertGreater(b["install"]*a["edges"],514560*(a["edges"]-b["edges"]))


if __name__=="__main__":
    unittest.main()
