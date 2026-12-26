import unittest

import numpy as np

from . import law

e=law.e


class Integration(unittest.TestCase):
    def test_marginals(self):
        self.assertEqual(len(e.words(e.TOPIC)),16)
        self.assertEqual(len(e.words(e.BRANCH)),41)
        for names in e.words(e.TOPIC):
            choices=list(e.selectors(names))
            for index in range(8):
                self.assertEqual(sum(v for _,_,k,v in choices if k==index),60)

    def test_key(self):
        record=e.src.Case(tuple(e.src.Record("item"+str(j),name,place,j<2)
           for j,(name,place) in enumerate((("earth","cedar"),("sky","pine"),("sky","birch"),
           ("earth","cedar"),("earth","pine")))),"review all earth except item3",2,False)
        for text in record.requests():
            x,rule,choice=e.view.observe(e.src.Reader(record,text),text)
            a,b,c,d=e.scan(record,text)
            self.assertEqual(d,choice)
            self.assertEqual(e.encode(a,b,c),(x.astype(np.uint8).tobytes(),rule))

    def test_unobserved_domain(self):
        left=dict(profiles=[[[0,3]]],mass=3,free_choice=3)
        right=dict(profiles=[[[7,0]]],mass=7,free_choice=7)
        answer=law.mix(left,right,0)
        self.assertEqual(answer["gain"],[21])
