from unittest import TestCase

from ..direct_schur.run import simulate
from ..direct_stream.test_stream import synthetic
from .run import matched


class Direction(TestCase):
    def test_synthetic(self):
        waves = synthetic()
        results = {}
        for method in ("half","diagonal"):
            v,_ = simulate(waves,"natural",method)
            results[method] = dict(method=method,
                                 panels={"case":dict(natural=v,original=[],common=[],controls={})})
        matched(results["half"],results["diagonal"])
        results["half"]["panels"]["case"]["natural"][0]["ledger"][0][1] += 1
        with self.assertRaises(ValueError):
            matched(results["half"],results["diagonal"])
