import unittest
from collections import Counter,defaultdict
import numpy as np
from suffix_train import features,EOS,RADIX
from tree_context import fit,lookup,events,MAX,MASK11,BOS


def manual(lines,depth,bos,raw,discount):
    edges = defaultdict(Counter)
    left = defaultdict(set)
    for x in lines:
        s = (BOS,) if bos else ()
        for y in tuple(x)+(EOS,):
            for d in range(min(len(s),depth)+1):
                prefix = s[-d:] if d else ()
                edges[prefix][y] += 1
                if d<len(s):
                    left[prefix,y].add(s[-1-d])
            s = s+(y,)
    def predict(prefix):
        prefix = ((BOS,) if bos else ())+tuple(prefix)
        p = np.full(30,1./30)
        for d in range(min(depth,len(prefix))+1):
            ctx = prefix[-d:] if d else ()
            if ctx not in edges:
                continue
            if raw or d==depth or ctx[:1]==(BOS,):
                v = np.array([edges[ctx][i] for i in range(30)])
            else:
                v = np.array([len(left[ctx,i]) for i in range(30)])
            p = (np.maximum(v-discount,0)+p*(v>0).sum()*discount)/v.sum()
        return p
    return predict


class ContextTest(unittest.TestCase):
    def test_all_formulas(self):
        texts = [bytes([5,3,1,1,0,1,2,3,4,5,6,7,8,9,1,2]),
                 bytes([1,1,0,1,2,3,4,5,6,7,8,9,4,4]),bytes([0,0,0,0]),bytes([0])]
        t = fit(texts,Counter(k for line in texts for k in features(line)))
        variants = [(6,False,True,.75),(6,True,True,.75),(6,True,False,.75),
                    (11,True,False,.75),(11,True,False,.5)]
        refs = [manual(texts,*v) for v in variants]
        for text in texts+[bytes([28,23,2,1,0,0,5,8,1,1,0,1,0,3])]:
            h = BOS
            for j in range(len(text)+1):
                act = lookup(t,np.array([h]),j)[0]
                np.testing.assert_allclose(act,[f(text[:j]) for f in refs],rtol=1.e-13)
                if j<len(text):
                    h = ((h<<5)|text[j])&MASK11

    def test_count_mismatch(self):
        with self.assertRaises(ValueError):
            fit([b"\x01"],{32:1})

    def test_eos_forbidden_in_history(self):
        with self.assertRaises(ValueError):
            events([bytes([EOS])])

    def test_one_symbol(self):
        t = fit([b"\x01"])
        pred = lookup(t,np.array([BOS]),0)[0]
        self.assertTrue((pred>0).all())
        np.testing.assert_allclose(pred.sum(axis=1),1.)
        self.assertFalse(np.array_equal(pred[0],pred[1]))

    def test_prefix_fork(self):
        from tree_score import matrices
        from tree_mix import Bank
        from tree_context_score import run
        texts = [bytes([a,b,0,1])*6 for a in range(3) for b in range(3)]
        cells = [texts[:3],texts[3:6],texts[6:]]
        models = [fit(c) for c in cells]
        banks = [[Bank(Counter(k for x in c for k in features(x))) for c in cells]]
        first = texts[:3]
        other = [t[:8]+bytes([28,17])*8 for t in first]
        a,x,_ = run(banks,models,*matrices(first))
        b,y,_ = run(banks,models,*matrices(other))
        self.assertEqual(x,y)
        self.assertFalse(np.array_equal(a[:,:,0],b[:,:,0]))
        np.testing.assert_array_equal(a[:,:,5],b[:,:,5])
