from copy import deepcopy
import unittest
from unittest.mock import patch

import numpy as np
from .model import encode,describe,decisions,split_case
from .score import choose,contrast,run,summary


def user(s):
    return {"speaker":"USER","utterance":s,"frames":[{"state":"hidden"}]}


def system(key=None):
    frames = [] if key is None else [{"service":key[0],"service_call":{"method":key[1]}}]
    return dict(speaker="SYSTEM",frames=frames,utterance="not used")


class Methods(unittest.TestCase):
    def test_causality(self):
        original = dict(turns=[user("first"),system(("A_1","FindRoute")),user("again"),system()])
        changed = dict(turns=[user("first"),system(("B_2","Pay")),user("again"),system()])
        x,y = [list(decisions(d)) for d in [original,changed]]
        self.assertTrue(np.array_equal(x[0][1],y[0][1]))
        self.assertNotEqual(x[0][3],y[0][3])
        self.assertTrue(np.array_equal(x[1][0],y[1][0]))
        self.assertFalse(np.array_equal(x[1][1],y[1][1]))
        self.assertEqual([item[2] for item in x],[True,False])
        hidden = deepcopy(original)
        hidden["services"] = ["irrelevant"]
        hidden["turns"][0]["frames"] = []
        hidden["turns"][1]["utterance"] = "other"
        for a,b in zip(x,decisions(hidden),strict=True):
            self.assertTrue(np.array_equal(a[1],b[1]))

    def test_short_memory(self):
        d = dict(turns=[ev for i in range(5) for ev in (user(str(i)),system())])
        a = list(decisions(d))
        d["turns"][0] = user("altered")
        b = list(decisions(d))
        self.assertFalse(np.array_equal(a[-2][0],b[-2][0]))
        self.assertTrue(np.array_equal(a[-1][0],b[-1][0]))

    def test_catalogue(self):
        s = dict(service_name="A",description="ride",intents=[
            dict(name="GetRide",description="get ride",required_slots=["departure"])])
        self.assertEqual(split_case("GetRide"),"Get Ride")
        names,desc = describe([s,dict(s,service_name="B")])
        self.assertEqual(names,(("A","GetRide"),("B","GetRide")))
        with self.assertRaises(ValueError):
            describe([s,s])
        self.assertTrue(np.allclose(np.linalg.norm(desc,axis=1),1))
        self.assertTrue(np.array_equal(encode("Hello world"),encode("world HELLO")))

    def test_misses(self):
        self.assertEqual(choose(np.array([[0,0],[0,2],[2,1]])).tolist(),[-2,1,0])
        target = np.array([1,-1,-1,0,0,1])
        rank = np.array([0,1,1,-2,0,1])
        call = np.array([1,1,-1,1,0,1])
        stats,v = summary(target,rank,call,np.repeat([0,1],3),np.ones(6,dtype=bool),
                          np.where(target>=0,1,0))
        self.assertEqual(set(stats["errors"].values()),{1})
        self.assertAlmostEqual(stats["hit"],1/6)
        self.assertEqual(stats["groups"]["calls"]["ranked"],2)
        self.assertEqual(stats["groups"]["calls"]["final"],1)

    def test_contrasts(self):
        m = dict(combined=np.ones(9),history=np.ones(9),direct=np.zeros(9))
        r = contrast(m)
        self.assertTrue(r["direct"]["passed"])
        self.assertFalse(r["history"]["passed"])

    def test_identity_gate(self):
        with patch("pathlib.Path.read_bytes",return_value=b'{}'), \
             patch(__package__+".score.learn",return_value=(None,None,{"changed":True})), \
             patch(__package__+".score.evaluate") as evaluate:
            with self.assertRaises(ValueError):
                run(None)
            evaluate.assert_not_called()
