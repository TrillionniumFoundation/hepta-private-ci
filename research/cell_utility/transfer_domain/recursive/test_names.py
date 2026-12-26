from itertools import product
import json
from pathlib import Path
import unittest

import numpy as np

from .names import apply,roundtrip
from .nameless import VERBS,blind,rename,lower_bound
from .registry import Registry
from ..freeze import project,empty_audit,matrix


class Names(unittest.TestCase):
    def test_bijection(self):
        r = Registry("ns",[("get_a","tool_1"),("tool_1","tool_2")])
        self.assertEqual(r.resolve("ns",r.alias("ns","get_a")),"get_a")
        for bad in ("get_a","","tool 1",None):
            with self.assertRaises(ValueError):
                r.resolve("ns",bad)
        with self.assertRaises(ValueError):
            r.resolve("other","tool_1")
        for pairs in [[],[("a","one"),("a","two")],[("a","one"),("b","one")]]:
            with self.assertRaises(ValueError):
                Registry("ns",pairs)

    def test_rename_projection(self):
        names = ["get_a","cancel_b","invoke_c",""]
        episodes = []
        for actions in product(names,repeat=3):
            events = []
            for name in actions:
                calls = [dict(name=name)] if name else []
                events += [dict(role="user"),dict(role="assistant",tool_calls=calls)]
            episodes.append(dict(messages=events))
        self.assertEqual(roundtrip(episodes,"unit")["rows"],192)
        event = dict(messages=[dict(role="user",tool_calls=[dict(name="hidden")])])
        with self.assertRaises(ValueError):
            apply(event,lambda a:a)
        a = matrix(list(project(episodes[0],empty_audit())))[0]
        for word in VERBS:
            self.assertTrue(np.array_equal(blind(rename(a,word)),blind(a)))

    def test_bound(self):
        x = np.array([[1],[1],[1],[0],[0]])
        t = np.array([1,0,1,0,-1])
        r = lower_bound(x,t)
        best = min(int((np.take(v,x[:,0])!=t).sum()) for v in product((-1,0,1),repeat=2))
        self.assertEqual(r["minimum"],best)
        self.assertEqual(r["conflicts"],2)

    def test_invariance(self):
        r = json.loads(Path(__file__).with_name("names_results.json").read_bytes())
        self.assertEqual(r["lower"]["named"]["action"]["minimum"],0)
        self.assertEqual(r["lower"]["blind"]["action"]["minimum"],1884)
        self.assertEqual(r["roundtrip"]["variants"],7)
        self.assertEqual([k for k,v in r["pass_both"].items() if v],["canonical"])
        for word,case in r["summary"].items():
            for key,rec in case.items():
                actual = [v[word][key] for v in r["panel_summary"].values()]
                self.assertEqual(sum(sum(a["coverage"]) for a in actual),r["rows"])
                self.assertEqual(sum(a["fixed"][-1] for a in actual),rec["fixed"])
                self.assertEqual(sum(a["changes"]["action"] for a in actual),rec["action"])
