from pathlib import Path
import os
import unittest

from . import minimum as m


class TestWitnesses(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=m.examples(m.lines.u.environment(Path(os.environ["TAU_REPO"])))

    def test_minimum(self):
        for mode in m.MODES:
            cases=[c for c in self.data if c.mode==mode]
            proof=m.witnesses(cases,mode)
            columns=set()
            for value in proof["terms"].values():
                here={j for j,z in value["features"] if z}
                self.assertTrue(here.isdisjoint(columns) and here)
                columns.update(here)
            result=m.minimal(mode)
            self.assertEqual(sum(v!=0 for v in result),proof["required"])
            self.assertEqual(m.evaluate(cases,result,True)["hits"],m.limits(cases))

    def test_failure(self):
        cases=[c for c in self.data if c.mode=="scope"]
        trial=m.evaluate(cases,m.proposed("scope"))
        expected=m.limits(cases)
        delta={k:expected[k]-v for k,v in trial["hits"].items() if expected[k]!=v}
        self.assertEqual(delta,{"air/scope/2":24,"air/scope/3":24})

    def test_ray(self):
        self.assertGreater(sum(m.check_ray(self.data).values()),0)
        self.assertEqual(m.evaluate(self.data,m.weights(m.RAY))["hits"],m.limits(self.data))
