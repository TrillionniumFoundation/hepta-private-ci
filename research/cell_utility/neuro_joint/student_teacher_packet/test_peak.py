from unittest import TestCase
import json
import zlib

from . import peak as p


class Point(TestCase):
    def test_point(self):
        weights,correction,_,_=p.a.source()
        payload=zlib.compress(p.a.compact(weights,correction),9)
        old=json.loads((p.HERE/"results.json").read_bytes())
        expected=old["tests"][0]["digest"]
        report,clocks=p.probe("point",payload,p.x.digest(payload),expected,old["compiler"])
        self.assertEqual(report["digest"],expected)
        self.assertGreaterEqual(clocks["child"]["ready"]["VmHWM"],clocks["child"]["before"]["VmHWM"])
