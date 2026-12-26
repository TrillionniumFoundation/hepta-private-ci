import json
from fractions import Fraction as F
from unittest import TestCase
from .run import HERE,BASIS,digest,lock
from .solve import audit,OFFSET
from .priced import response
from ..direct_flight_uniform.tree import make
from ..direct_flight_obscured.matrix import dot
from ..direct_flight_jointfloor.game import WEIGHTS
from ..direct_flight_fsm.wire import decode_bank
from ..direct_flight_fsm.automaton import expand


class Results(TestCase):
    def test_dual(self):
        result = json.loads((HERE/"results.json").read_bytes())
        previous = json.loads((BASIS/"results.json").read_bytes())
        self.assertEqual((result["source"],result["prior"]),(lock(),digest(previous)))
        active = tuple(tuple(q) for q in result["active"])
        trees = [make(q[:4],False) for q in active]
        for mode,entry in result["games"].items():
            price,law,w,caps = [tuple(map(F,entry[key])) for key in ("price","law","weights","caps")]
            self.assertTrue(min(law)>=0 and sum(law)==sum(w)==1 and min(w)>0)
            if mode=="cap":
                self.assertGreaterEqual(min(price),0)
            oracle = response(active,trees,law,price)
            self.assertEqual([hex(c) for c in oracle],entry["oracle"])
            costs,dev = audit(active,tuple(zip(oracle,WEIGHTS,strict=True)),caps)
            self.assertEqual(OFFSET-dot(law,costs)-dot(price,dev),F(entry["upper"]))
            raw = bytes.fromhex(entry["bank"]["frame"])
            rows,roots,_ = decode_bank(raw,False,len(w))
            codes = expand(6,False,rows,roots)
            losses,gaps = audit(active,tuple(zip(codes,w,strict=True)),caps)
            self.assertEqual(max(losses),dot(law,losses))
            self.assertEqual(OFFSET-max(losses),F(entry["lower"]))
            self.assertEqual(dot(price,gaps),0)
            self.assertLessEqual(max(gaps),0)
            if mode=="equal":
                self.assertEqual(min(gaps),0)

    def test_counterexample(self):
        # Four guaranteed open opportunities. Couple every physical coin.
        extra = []
        for success in (0,1):
            for third in (0,1):
                static = (2,3)
                adaptive = (2,3 if success else 4)
                self.assertEqual(len(static),len(adaptive))
                income = {2:14*success-11,3:14*third-11,4:3}
                extra.append(sum(income[t] for t in adaptive)-sum(income[t] for t in static))
        self.assertEqual(F(sum(extra),len(extra)),F(7,2))
