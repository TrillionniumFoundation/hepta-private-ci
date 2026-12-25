from itertools import product
import json
import os
from pathlib import Path
from unittest import TestCase, skipUnless

import numpy as np

from . import bridge
from .infer import ALL, PAIRED, group, infer, partial, same_partition, unordered
from .simulator import BUDGETS, K, SEEDS, demos, execute, programs, tasks, world
from .study import run


HERE = Path(__file__).parent


class GroupTests(TestCase):
    def test_partition_search_and_inverses(self):
        self.assertEqual((len(ALL),int(PAIRED.sum())),(4140,105))
        bad = [(0,1,0,0,0),(0,1,0,1,0)]
        self.assertIsNone(partial(bad))
        # Two different inputs to a shared map cannot have the same output.
        order = [(0,1,0,0,0),(2,1,1,0,0)]
        ids,_ = group(partial(order))
        self.assertNotEqual(ids[0],ids[2])
        with self.assertRaises(ValueError):
            infer(bad)

    def test_row_permutation_and_no_order(self):
        w = world(SEEDS[0])
        for n in BUDGETS:
            inputs = programs(w.types(),SEEDS[0],n)
            rows = demos(w,inputs)
            ordered = [(r.first,r.second,r.x,r.z,r.y) for r in rows]
            model,meta = infer(ordered)
            other,extra = infer(ordered[::-1])
            self.assertEqual(meta,extra)
            np.testing.assert_array_equal(model["learned"].table(),other["learned"].table())
            masked = list(map(lambda r:r.unordered(),rows))
            m1,ids1,proof1 = unordered(masked)
            m2,ids2,proof2 = unordered([(b,a,x,z,y) for a,b,x,z,y in reversed(masked)])
            self.assertEqual((ids1,proof1),(ids2,proof2))
            np.testing.assert_array_equal(m1.table(),m2.table())
            if n==32:
                self.assertTrue(same_partition(m1.index,w.aliases))

    def test_handoff_is_not_teacher_forcing(self):
        w = world(SEEDS[0])
        table = w.maps[w.aliases]
        x,tokens = tasks(4)
        normal = execute(table,x,tokens)
        corrupted = execute(table,x,tokens,"corrupt")
        np.testing.assert_array_equal(normal[:,0],corrupted[:,0])
        self.assertTrue((normal[:,1:]!=corrupted[:,1:]).all())
        for i in range(0,len(x),91):
            state = x[i]
            for j,token in enumerate(tokens[i]):
                state = table[token,state]
                self.assertEqual(normal[i,j],state)


class BridgeTests(TestCase):
    def test_relabeling_and_anchors(self):
        w = world(SEEDS[3])
        inputs = programs(w.types(),SEEDS[3],32)
        cases = demos(w,inputs)
        endpoints = [r.terminal() for r in cases]
        estimate,stats = bridge.solve(w.aliases,endpoints)
        self.assertEqual(stats["components"],8)
        a,b = w.types()
        words = np.array(list(product(a,b,a)))
        x = np.zeros(len(words),dtype=int)
        terminals = []
        for k in range(8):
            other = w.relabel(k)
            shifted = [r.terminal() for r in demos(other,inputs)]
            self.assertEqual(endpoints,shifted)
            terminals.append(execute(other.maps[other.aliases],x,words)[:,-1])
        np.testing.assert_array_equal(np.sort(terminals,axis=0),
                                      np.broadcast_to(np.arange(K)[:,None],(K,len(words))))
        anchors = [(row.first,row.x,row.z) for row in cases[:7]]
        aligned = bridge.align(estimate,anchors)
        np.testing.assert_array_equal(aligned.maps,w.maps)
        with self.assertRaises(ValueError):
            bridge.align(estimate,[anchors[0],anchors[0]])

    def test_inconsistent_terminal_rows_rejected(self):
        w = world(SEEDS[1])
        first,second = [a[0] for a in w.types()]
        with self.assertRaises(ValueError):
            bridge.solve(w.aliases,[(first,second,0,1),(first,second,0,2)])


class Results(TestCase):
    def test_matched_models_and_counts(self):
        r = json.loads((HERE/"results.json").read_text())
        for budget,study in r["results"].items():
            self.assertEqual(study["training"],4*int(budget))
            for depth,count in ((3,4096),(4,32768)):
                panel = study[str(depth)]
                for cases in panel["results"].values():
                    for model in ("learned","oracle"):
                        self.assertEqual(cases[model],cases[model+"_single"])
                    self.assertTrue(all(v["mean"][0]>=v["mean"][-1] for v in cases.values()))
                for groups in panel["support"].values():
                    self.assertEqual(sum(t["count"] for t in groups.values()),count*len(SEEDS))
            self.assertEqual(study["3"]["orbit_cases"],512*len(SEEDS))

    @skipUnless(os.environ.get("CELL_BIN"),"Rust CellHeadV1 replay required")
    def test_full(self):
        self.assertEqual(run(Path(os.environ["CELL_BIN"])/"replay"),
                         json.loads((HERE/"results.json").read_text()))
