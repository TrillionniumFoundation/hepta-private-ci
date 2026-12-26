from fractions import Fraction as F
from hashlib import sha256
import json
import unittest

import numpy as np

from . import train,live


class Audit(unittest.TestCase):
    def test_exact_big_weights(self):
        weights=[10**32,2*10**32]
        rows=np.zeros((2,4,2,4),np.int64)
        rows[0,:,:,0:2]=19
        rows[1,:,:,1]=19
        rows[1,:,:,2]=4
        rows[1,:,:,3]=38
        h=live.p.history(live.m.truth("mixed"))
        out=live.integrate(rows,h,weights,19)
        self.assertEqual(out["complete"],F(1,3))
        self.assertEqual(out["net"],F(1,3)-F(8,57)-F(2,15))

    def test_replay(self):
        data=json.loads((train.HERE/"results.json").read_bytes())
        for name,digest in data["sources"].items():
            self.assertEqual(sha256((train.HERE/name).read_bytes()).hexdigest(),digest)
        self.assertTrue(data["pristine"])
        self.assertEqual(data["gate"],live.gate(data["scores"],data["bounds"]))
        previous=json.loads((train.old.HERE/"results.json").read_bytes())
        self.assertEqual(previous["audit"],data["reproduction"])
        for name,panel in data["scores"].items():
            old=previous["results"][name]
            self.assertEqual(old["exact_net"],panel["open"]["exact"])
            for mode,record in panel.items():
                if mode!="open":
                    self.assertLessEqual(record["wrong_proposal"],.02)
                self.assertLessEqual(record["net"],record["optimal"])
                self.assertAlmostEqual(record["net"],record["complete"]-record["wrong_proposal"]-
                                       .1*(record["questions"]+1-record["covered"]))
                self.assertAlmostEqual(record["cost"],panel["open"]["net"]-record["net"])
                self.assertAlmostEqual(record["vs_local"],record["net"]-old["controls"]["local"][3]["net"])
        if data["bounds"]["same_choices"]:
            for panel in data["scores"].values():
                for key in panel["endpoint"]:
                    if key!="optimal":
                        self.assertEqual(panel["bernstein"][key],panel["endpoint"][key])
