from fractions import Fraction as F
import json
import unittest

import numpy as np

from student import retail as env,features
from . import dynamic as d,examples as e,train


class Trained(unittest.TestCase):
    def test_collision(self):
        for style in e.PREFACES:
            for i in range(4):
                examples=list(e.wording(style,i))
                fields=[features.encode(env.View(0,text,True,False,"")) for text,_ in examples]
                self.assertEqual(len(set(fields)),1)
                self.assertEqual(sum(fields[0][9:13]),1)
                self.assertEqual(fields[0][9+i],1)
                self.assertEqual(len({goal for _,goal in examples}),4)
                for text,goal in examples:
                    self.assertEqual(e.marker(text),int((i!=goal)^(style=="inverted")))
        # The original encoder includes a substring search for 'void'.
        self.assertEqual(features.cues("Please avoid it."),[0,1,0,0])

    def test_independent_solver(self):
        for labels in ((3,5,6,4),(3,4,4,7),(3,4,4,4)):
            rows=[(a,n) for a,n in zip(labels,(3,1,1,1),strict=True)]
            dist=tuple((i,a,F(n,6)) for i,(a,n) in enumerate(rows))
            for ch in d.c.CHANNELS:
                for depth in d.HORIZONS:
                    self.assertEqual(d.tree(dist,ch,depth),d.c.fit(rows,ch,depth))

    def test_absent_and_exact_support(self):
        a=np.zeros((4,8),int)
        a[2,6]=2
        row=d.unique_rows(a)
        self.assertEqual(d.tree(row,"stress",2),d.c.Node(F(1),6))
        a[2,5]=1
        with self.assertRaises(ArithmeticError):
            d.unique_rows(a)

    def test_heterogeneous_withdrawal(self):
        data=np.zeros((2,4,4,2,4,8),np.int64)
        data[0,0,0,0,0,3]=1
        data[1,0,0,1,2,6]=2
        total=data.sum(axis=0)
        bank=d.learn(total)
        checks=train.remove(data,total,bank)
        for item in checks:
            self.assertGreater(item["dropped"],0)
            self.assertGreater(item["changed_tree"],0)

    def test_record(self):
        data=json.loads((train.HERE/"lock.json").read_bytes())
        self.assertEqual(sum(a["removed"] for a in data["deletions"]),data["examples"])
        self.assertEqual(data["held_bytes"],7*data["merged_bytes"])
        self.assertEqual(data["clusters"]*6,data["examples"])
        self.assertEqual(len(data["deletions"]),7)
        self.assertEqual(len(data["sources"]),len(train.FILES))
