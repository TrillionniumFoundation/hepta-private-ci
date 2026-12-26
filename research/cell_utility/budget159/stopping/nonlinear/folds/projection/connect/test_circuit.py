import unittest
import numpy as np
from .circuit import channels,choose,memory,merge,model,statistics


class Tests(unittest.TestCase):
    def test_structure(self):
        rng = np.random.default_rng(1022)
        widths = [3,7,2,21,1]
        bits = rng.integers(0,2,(14,sum(widths)),dtype=np.int16)
        identity = np.repeat(np.arange(7),2)[:,None]
        x = memory(bits,identity)
        d = len(bits[0])+1
        self.assertFalse(x[::2,d:].any())
        np.testing.assert_array_equal(x[1::2,d:],x[::2,:d])
        z,names = channels(x,widths,rng.normal(size=(len(bits),172)))
        self.assertEqual(len(names),56)
        for r,row in enumerate(x):
            parts = []
            for j in [0,d]:
                for n in widths:
                    parts.append(np.flatnonzero(row[j:j+n]))
                    j += n
            for b,(i,j) in enumerate(names[:45]):
                expect = {((s+1)*31+(t+1)*17+7*s*t)%16 for s in parts[i] for t in parts[j]}
                self.assertEqual(set(np.flatnonzero(z[r,2*d+16*b:2*d+16*(b+1)])),expect)
        identity[1,0] = 1
        identity[-1,0] = 0
        with self.assertRaises(ValueError):
            memory(bits,identity)

    def test_gain(self):
        rng = np.random.default_rng(100)
        z = rng.integers(-1,2,(120,87)).astype(float)
        y = np.eye(4)[rng.integers(0,4,len(z))]
        g,r = statistics(z,y)
        for a,b in zip(merge([statistics(z[i::3],y[i::3]) for i in range(3)]),(g,r),strict=True):
            np.testing.assert_array_equal(a,b)
        ids,trace,weight = choose(g,r,7)
        def objective(ix):
            x = z[:,ix]
            w = model(x.T@x,x.T@y)
            return np.sum((x@w-y)**2)+4*np.sum(w*w)
        prefix = list(range(7))
        remain = list(range(5))
        for item in trace:
            def add(i):
                return prefix+list(range(7+16*i,23+16*i))
            win = min(remain,key=lambda j:objective(add(j)))
            self.assertEqual(win,item["index"])
            self.assertAlmostEqual(objective(prefix)-objective(add(win)),item["gain"])
            prefix = add(win)
            remain.remove(win)
        self.assertEqual(ids,prefix)
        np.testing.assert_allclose(z[:,prefix]@weight,z[:,prefix]@model(
            z[:,prefix].T@z[:,prefix],z[:,prefix].T@y),atol=1e-9)
