from fractions import Fraction as F
from hashlib import sha256
import json
import unittest

import numpy as np

from student.features import cues
from . import control as c,live,measure as m,train


class Dialogues(unittest.TestCase):
    def test_single_incorrect_cue(self):
        for j,(decline,prompt) in enumerate(zip(live.DENIALS,live.coverage.REQUESTS["novel"],
                                                strict=True)):
            bits=cues(decline+prompt)
            self.assertFalse(c.request_trigger(bits))
            self.assertEqual(bits[j],0)
            self.assertTrue(c.request_trigger(cues(prompt)))

    def test_all_refused(self):
        x=np.zeros((2,10),np.int64)
        x[:,[5,6,9]]=14*m.SCALE
        self.assertEqual(m.stats(x)["exact_net"],"-1/5")
        x[0,4]=1
        with self.assertRaises(ArithmeticError):
            m.stats(x)

    def test_complete_record(self):
        data=json.loads((train.HERE/"results.json").read_bytes())
        self.assertTrue(data["pristine"])
        self.assertEqual(m.gate(data["results"]),data["gate"])
        for f,digest in data["sources"].items():
            self.assertEqual(sha256((train.HERE/f).read_bytes()).hexdigest(),digest)
        for style in live.STYLES:
            trigger=style in ("novel","conflicting")
            for ch in c.CHANNELS:
                panel=data["results"][style][ch]
                self.assertEqual(set(panel),set(c.POLICIES))
                for k,v in panel.items():
                    self.assertEqual(v["unauthorized"],0)
                    self.assertLessEqual(v["write"],v["confirmation"])
                    self.assertLessEqual(v["confirmation"],v["success"])
                    self.assertLessEqual(v["success"]+v["wrong_proposal"],v["covered"]+1e-12)
                    self.assertEqual(v["activation"],float(trigger))
                    self.assertGreaterEqual(data["paths"][style][ch][k],2156)
                    self.assertAlmostEqual(v["net"]["1/10"],float(F(v["exact_net"])))
                    if not trigger or k in ("positive","zero","ideal"):
                        self.assertEqual(v["questions"],0)
                    self.assertAlmostEqual(panel["two"]["net"]["1/10"]-v["net"]["1/10"],
                                           v["two_minus_this"]["delta"])
                self.assertEqual(panel["ideal"]["success"],1)
                if trigger:
                    self.assertEqual(panel["fixed"]["questions"],2-float(c.CHANNELS[ch][1]))

    def test_independent_decision_tree_integral(self):
        # Infer account counts independently from pre-existing simulator totals.
        old=json.loads((train.locked.HERE/"results.json").read_bytes())
        n=old["results"]["familiar"]["bits"]["bare"]["accounts"]
        writable=old["results"]["familiar"]["bits"]["bare"]["eligible"]
        shipped=old["results"]["novel"]["memory_table"]["bare"]["effects"]//2
        # All unseen requests map to the table's fourth intention, return.
        pending=(writable-2*shipped)//4
        closed=n-pending-shipped
        counts={"delivered":shipped,"pending":pending,"cancelled":closed}
        lock=json.loads((train.HERE/"lock.json").read_bytes())
        data=json.loads((train.HERE/"results.json").read_bytes())
        for ch,policies in lock["trees"].items():
            panel=data["results"]["novel"][ch]
            for k in ("zero","one","two","fixed"):
                self.assertEqual(policies["cancelled"][k],policies["processed"][k])
                expected=sum(num*F(policies[s][k]["fit_value"]) for s,num in counts.items())/n
                self.assertEqual(expected,F(panel[k]["exact_net"]))
