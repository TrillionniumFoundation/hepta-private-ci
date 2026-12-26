from dataclasses import replace
from fractions import Fraction as F
from hashlib import sha256
import json
import unittest

from . import ledger as l,train


def device(n,risk):
    return l.Update(n,"gpt",(("0011",(F(risk),)+(F(0),)*(l.WIDTH-1)),))


class Streams(unittest.TestCase):
    def test_denied_and_replay(self):
        bank = l.Ledger([(0,"gpt")])
        self.assertFalse(bank.receive(device(1,2)))
        self.assertFalse(bank.receive(replace(device(0,2),source="o4")))
        self.assertTrue(bank.receive(device(0,2)))
        first = bank.tables()
        self.assertFalse(bank.receive(device(0,2)))
        self.assertFalse(bank.receive(device(0,1)))
        self.assertEqual(first,bank.tables())
        bank.withdraw([(0,"gpt")])
        self.assertFalse(bank.receive(device(0,2)))
        self.assertFalse(any(bank.tables().values()))
        self.assertEqual(bank.history["conflict"],1)

    def test_zero_present(self):
        h = l.Ledger([(0,"gpt"),(1,"gpt")])
        h.receive(device(1,0))
        h.receive(device(0,1))
        self.assertEqual(h.tables()["gpt"]["0011"]["none"][0],F(1,2))
        h.withdraw([(0,"gpt")])
        self.assertIn("0011",h.tables()["gpt"])
        self.assertNotIn(b"@",device(0,1).wire())

    def test_locked(self):
        r = json.loads((train.HERE/"lock.json").read_bytes())
        for key,h in r["sources"].items():
            self.assertEqual(h,sha256((train.HERE/key).read_bytes()).hexdigest())
        streams = r["streams"]
        p = streams["partial"]
        self.assertEqual(p["permitted"],20)
        self.assertEqual(p["models"],streams["delayed"]["models"][3:])
        self.assertEqual(p["models"],streams["duplicates"]["models"])
        self.assertEqual(p["models"][-1],streams["reverse"]["models"][-1])
        self.assertEqual(p["withdrawal"]["account"]["trials"],20)
        self.assertEqual(streams["duplicates"]["wire"]["repeats"],p["wire"]["accepted"])
        self.assertTrue(p["withdrawal"]["empty_restored"])
        self.assertTrue(r["checks"]["all_restored"])
