from collections import Counter
import unittest

import numpy as np

from . import train as t


class Cube(unittest.TestCase):
    def test_margins(self):
        for i,n in enumerate((3,18,6),1):
            group=[tag for tag in t.TAGS if len(set(tag))==i]
            self.assertEqual(len(group),n)
            for j in range(3):
                self.assertEqual(Counter(tag[j] for tag in group),{x:n//3 for x in "012"})

    def test_locality(self):
        table={tag:[(k,j) for j in range(3)] for k,tag in enumerate(t.u.CONFIG[:3])}
        for tag in t.TAGS:
            self.assertEqual(t.assemble(table,tag),[(int(x),j) for j,x in enumerate(tag)])
        self.assertEqual(list(t.ANCHORS.values()),["000","111","222","012","120","201"])

    def test_price(self):
        fake={"route":[7,5,0,7],"full":np.full((4,85),t.u.CAP).tolist()}
        bill=t.payload(fake)
        self.assertEqual(bill["compiled"],1024)
        self.assertEqual(bill["required_heads_plus_gate"],1364)
        self.assertEqual(bill["scalar_answers_signed64_per_mask"],[168,112,56,168])
