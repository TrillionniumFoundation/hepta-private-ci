from itertools import product
import json
import os
from pathlib import Path
import unittest

from answer_data import Batch,HERE,present,read
from answer_ranges import limits,possible,shared
from answer_score import least,run,sharp


class Slots(unittest.TestCase):
    def test_parser(self):
        self.assertFalse(present("text only"))
        self.assertFalse(present("x</think>answer</think>   "))
        self.assertTrue(present("x</think>first</think>final"))
        with self.assertRaises(ValueError):
            possible(2,False)

    def test_selection(self):
        for widths in product(range(3),repeat=5):
            for target in range(sum(widths)+1):
                n = min(sum(mask) for mask in product((0,1),repeat=5)
                        if sum(a*b for a,b in zip(widths,mask))>=target)
                self.assertEqual(least(target,widths),n)

    def test_states(self):
        self.assertEqual(limits((0,False),(2,True))["first"],(1,1))
        r = shared(((0,False),(2,True),(2,True),(1,False)))
        self.assertEqual(r["gained"],(0,1))

    def test_conditional(self):
        # Compare all possible availability vectors with the greedy bound.
        record = [(((0,0),flag),((1,0),True)) for flag in (False,True,None)]
        sizes = [2,3,2]
        for credit in range(8):
            b = Batch(sizes,record,[dict(inst_ok=credit)])
            ok = []
            for rest in product([False,True],repeat=4):
                flags = [(False,rest[0]),(True,rest[1]),rest[2:]]
                if sum(sum(f)*(n-1) for f,n in zip(flags,sizes))>=credit:
                    ok.append(sum(f[0] for f in flags))
            if ok:
                self.assertEqual(sharp(b,0,(1,))[:2],[min(ok),max(ok)])
            else:
                with self.assertRaises(ValueError):
                    sharp(b,0,(1,))

    def test_claim(self):
        x = json.loads((HERE/"answer_score.json").read_bytes())
        self.assertEqual(x["hits"],[227,530,432,674])
        self.assertEqual(x["first_visible"],[25,79,57,98])
        p = x["patches"]["p50c"]
        self.assertEqual(p["first"]["11"],[25,2,5,-3,1])
        self.assertEqual(p["visible_net"],[-48,451])
        self.assertEqual(p["gain"][2]-p["loss"][2],447)
        self.assertFalse(x["causal"])

    @unittest.skipUnless(os.getenv("PATCH_INPUT") and os.getenv("GOOGLE_INPUT"),"pinned sources")
    def test_all(self):
        root = Path(os.environ["PATCH_INPUT"])
        google = Path(os.environ["GOOGLE_INPUT"])
        expected = json.loads((HERE/"answer_score.json").read_bytes())
        self.assertEqual(json.loads(json.dumps(run(read(root,google)))),expected)
