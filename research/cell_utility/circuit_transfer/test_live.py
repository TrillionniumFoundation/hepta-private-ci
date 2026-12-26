from hashlib import sha256
import json
import unittest

from live_check import HERE,Machine,PIN,SIZE,source
from reserve_trial import PRIMARY


class Stub:
    def __init__(self,behavior):
        self.behavior=behavior

    def invoke(self,raw,n,out,cap,buf,size):
        self.behavior(raw,out,buf)
        return 102


class TestLive(unittest.TestCase):
    def test_reject_unchanged(self):
        noop=Machine(Stub(lambda a,b,c:None))
        self.assertEqual(noop.request(bytes(3),102),165)
        for where,index in ((0,1),(1,0),(1,1),(2,0),(2,SIZE)):
            def mutate(*args):
                args[where][index]=32
            machine=Machine(Stub(mutate))
            with self.assertRaises(ValueError):
                machine.request(bytes(3),102)

    def test_shape(self):
        o=Machine(Stub(lambda a,b,c:None))
        with self.assertRaises(ValueError):
            o.request(bytes(3),102,cap=3)
        with self.assertRaises(ValueError):
            source(13)

    def test_frozen_counts(self):
        receipt=json.loads((HERE/"live_result.json").read_bytes())
        self.assertEqual(sha256(source(26)).hexdigest(),receipt["identity"]["source"])
        self.assertEqual(sha256((HERE/"live_check.py").read_bytes()).hexdigest(),receipt["implementation"])
        data=(HERE/"reserve_score.json").read_bytes()
        self.assertEqual(sha256(data).hexdigest(),PIN)
        self.assertEqual(receipt["previous"],PIN)
        totals={k:0 for k in receipt["totals"]}
        self.assertIn(PRIMARY,receipt["panels"])
        for tag,variants in receipt["panels"].items():
            orig=json.loads((HERE/("reserve_"+tag+".json")).read_bytes())
            for order,m in variants.items():
                ref=orig[order]["summary"]["both"]
                for k in ("n","updates","episodes","fifths"):
                    self.assertEqual(m[k],ref[k])
                self.assertEqual(m["streams"],ref["subtractions"])
                self.assertEqual(m["requests"],2*(m["n"]+m["episodes"])+m["streams"])
                for k in totals:
                    totals[k]+=m[k]
        self.assertEqual(totals,receipt["totals"])
        self.assertEqual(receipt["qualification"]["bad_requests"],
                         10+251+5+4+65536-28+5+241+4)


if __name__=="__main__":
    unittest.main()
