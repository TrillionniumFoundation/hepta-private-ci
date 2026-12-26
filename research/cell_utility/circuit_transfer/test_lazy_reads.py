from itertools import product
from pathlib import Path
import os
import json
import unittest

import numpy as np

import lazy_reads as l


def certifies(inp,mask,prior,groups):
    # Existence of an arbitrary completion overturning any required answer.
    arr = np.asarray(inp)
    for n in range(1,len(groups)+1):
        for g in {None,*groups[:n]}:
            score = np.asarray(prior).copy()
            low = score.copy()
            high = score.copy()
            for i in range(n):
                if groups[i]!=g:
                    score += arr[i]
                    low += arr[i]*mask[i]
                    high += 1-(1-arr[i])*mask[i]
            win = score.argmax()
            high[win] = low[win]
            if high.argmax()!=win:
                return False
    return True


class Incremental(unittest.TestCase):
    def test_small(self):
        for codes in product(range(8),repeat=3):
            groups = [1,1,2]
            prior = [1,0,0]
            steps = [[(x>>i)&1 for i in range(3)] for x in codes]
            for permanent in (True,False):
                table = l.Pending(prior,3,lambda t,j:steps[t][j])
                history = []
                for i,g in enumerate(groups):
                    lead,answer = table.begin(g,i)
                    before = np.asarray(prior)+sum((np.asarray(x) for x in history),np.zeros(3,int))
                    self.assertEqual((lead,answer),(before.argmax(),steps[i][lead]))
                    history.append(steps[i])
                    table.observe(1)
                    table.reduce()
                    saved = table.summary()
                    for removed in (None,*sorted(set(groups[:i+1]))):
                        full = np.asarray(prior).copy()
                        for j,x in enumerate(history):
                            if groups[j]!=removed:
                                full += x
                        self.assertEqual(table.resolve(removed,permanent)[0],full.argmax())
                    if not permanent:
                        self.assertEqual(saved,table.summary())
                    table.reduce()
                self.assertLessEqual(table.calls,9)

    def test_floor(self):
        for bits in product((0,1),repeat=4):
            y = np.array(bits).reshape(2,2)
            prior = np.array([1,0])
            groups = [0,1]
            auditor = l.Lower(prior)
            marks = np.zeros_like(y)
            for i in range(2):
                lead = (prior+y[:i].sum(0)).argmax()
                marks[i,lead] = 1
                auditor.add(y[i,lead],lead)
                for g in [None,*groups[:i+1]]:
                    keep = [j for j in range(i+1) if groups[j]!=g]
                    auditor.certify(len(keep),prior+y[keep].sum(0))
            value = 5
            for query in product((0,1),repeat=4):
                mask = np.array(query).reshape(2,2)
                if (marks<=mask).all() and certifies(y,mask,prior,groups):
                    value = min(value,int(mask.sum()))
            self.assertTrue(auditor.value()<=value<=4)

    def test_causal(self):
        called = []
        x = l.Pending([1,0,0],3,lambda u,v:called.append((u,v)) or v)
        self.assertEqual(x.begin(0,0),(0,0))
        self.assertEqual(called,[(0,0)])
        with self.assertRaises(ValueError):
            x.resolve(None,False)
        x.observe(0)
        with self.assertRaises(ValueError):
            x.observe(1)

    @unittest.skipUnless(os.getenv("TAU"),"public archives needed")
    def test_replay(self):
        result = l.run(Path(os.environ["TAU"]))
        self.assertEqual(result,json.loads(Path(l.__file__).with_name("lazy_reads.json").read_bytes()))


if __name__=="__main__":
    unittest.main()
