import json
import os
from pathlib import Path
from unittest import TestCase, skipUnless

import numpy as np

from prefix import Q
from .learn import COLUMNS, GROUPS, hierarchy, only_terminal, smooth, transitions
from .numeric import Native, greedy, independent, quantize, recurrent
from .source import ACTIONS, END, INDEX, WORDS, extract
from .study import collapse, run


HERE = Path(__file__).parent


class Visibility(TestCase):
    def test_project_and_pad(self):
        messages = [
            dict(role="assistant"),dict(role="user"),dict(role="assistant"),
            dict(role="user",tool_calls=[dict(name="get_private")]),
            dict(role="tool",requestor="user"),dict(role="user"),
            dict(role="assistant",tool_calls=[dict(name="find_item"),dict(name="update_item")])]
        self.assertIsNone(extract(dict(messages=messages[:-1])))
        self.assertEqual(extract(dict(messages=messages)),(1,[END]*3))
        suffix = [dict(role="tool",requestor="assistant"),
                  dict(role="assistant",tool_calls=[dict(name="update_item")])]
        self.assertEqual(extract(dict(messages=messages+suffix)),(1,[2,END,END]))
        with self.assertRaises(ValueError):
            extract(dict(messages=messages+[dict(role="tool")]))

    def test_no_middle_for_terminal_only(self):
        y = np.array([[0,1,2],[1,2,3],[5,6,4]])
        x = np.array([12,14,15])
        def solve():
            return only_terminal(x,y[:,2].copy(),COLUMNS,Native(None))
        a = solve()
        y[:,:2] = 7
        b = solve()
        np.testing.assert_array_equal(a.marginal,b.marginal)
        np.testing.assert_array_equal(a.terminal,b.terminal)
        self.assertIsNone(a.joint)


class Paths(TestCase):
    def test_absorbing_state(self):
        self.assertEqual(len(INDEX),585)
        self.assertNotIn((END,1,2),INDEX)
        counts = transitions([0,0],[[END,END,END],[2,END,END]])
        self.assertEqual(counts.sum(),3)
        self.assertEqual(counts[2,END],1)
        logits = np.zeros((64,ACTIONS),dtype=np.int64)
        logits[:,END] = Q
        q = recurrent(logits)
        np.testing.assert_array_equal(q.best,INDEX[(END,)*3])
        np.testing.assert_array_equal(q.terminal,END)
        np.testing.assert_array_equal(greedy(logits),q.best)

    def test_quantization_and_integer_paths(self):
        rng = np.random.default_rng(37)
        c = rng.integers(0,100,size=(64,ACTIONS))
        p = quantize(smooth(c))
        np.testing.assert_array_equal(p.sum(axis=1),Q)
        # Check all possible third words by recursive extension at one seed.
        out = recurrent(p)
        for j,word in enumerate(WORDS):
            ctx,mass = 13,1
            for act in word:
                mass *= int(p[ctx,act])
                if act==END:
                    break
                ctx = 8*(ctx%8)+act
            n = list(word).index(END)+1 if END in word else 3
            self.assertAlmostEqual(out.joint[13,j],mass/(Q**n))
        equal = independent([np.ones_like(p)]*3)
        np.testing.assert_array_equal(equal.best,0)
        np.testing.assert_allclose(equal.joint,1/585)

    def test_group_count_and_task_weighting(self):
        groups = hierarchy(np.zeros((64,9),dtype=int))
        self.assertEqual(set(groups),set(GROUPS))
        for k,g in groups.items():
            self.assertEqual(len(np.unique(g)),k)
        a = collapse(np.array([[1.],[1.],[1.],[0.]]),np.array(["A","A","A","B"]))
        self.assertEqual(a.mean(),.5)


class Results(TestCase):
    def test_comparisons(self):
        r = json.loads((HERE/"results.json").read_text())
        for data in ("train","validation","evaluation"):
            for coverage in r[data]["coverage"].values():
                self.assertEqual(coverage["trials"],coverage["scored"]+coverage["excluded"])
        for panel in r["views"].values():
            if panel["trials"]:
                self.assertEqual(panel["scores"]["ward8"],panel["scores"]["bank"])
        self.assertEqual(len(r["random"]),32)

    @skipUnless(os.environ.get("CELL_BIN") and os.environ.get("MINI_TREE"),
                "native replay and pinned public archives required")
    def test_full(self):
        result = run(os.environ["MINI_TREE"],Path(os.environ["CELL_BIN"])/"replay")
        self.assertEqual(result,json.loads((HERE/"results.json").read_text()))
