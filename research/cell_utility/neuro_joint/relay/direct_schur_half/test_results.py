from hashlib import sha256
import json
from unittest import TestCase

from ..direct_schur.test_results import verify,clocks
from .lock import HERE,PREVIOUS
from .run import matched


def read(name):
    return json.loads((HERE/name).read_text())


class Paired(TestCase):
    def test_result(self):
        data = read("results.json")
        self.assertEqual(data["source"],read("source.json"))
        self.assertEqual(data["method"],"half")
        for k,h in data["source"]["code"].items():
            self.assertEqual(h,sha256((HERE/k).read_bytes()).hexdigest())
        verify(self,data,read("../direct_shrink/results.json"))
        matched(data,json.loads((PREVIOUS/"results.json").read_text()))

    def test_timing(self):
        data = read("results.json")
        for path in ("timing.json","timing_repeat.json"):
            clocks(self,read(path),data)
