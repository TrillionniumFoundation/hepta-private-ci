"""Independent scalar checks for slices, mixture decisions and partial histories."""
from collections import Counter
from copy import deepcopy
from fractions import Fraction as F
import unittest
import zlib
import numpy as np

from suffix_inputs import LANG, body, sha
from suffix_train import EOS, RADIX, pack, unpack, features
from suffix_merge import direct, collect, increment, merge
from suffix_route import Circuit, Model, withdrawals, advance
from suffix_evaluate import greedy, measure


def scalar(counts,line):
    p = [F(1,RADIX)]*RADIX
    for k in range(min(len(line),6)+1):
        code = 1
        for c in line[len(line)-k:]:
            code = code*32+int(c)
        a = [counts[32*code+i] for i in range(RADIX)]
        p = [(x+8*y)/(sum(a)+8) for x,y in zip(a,p)]
    return p


def reference(sources,prefix):
    seen = []
    weights = [F(1)]*len(sources)
    def step():
        return [scalar(c,seen) for c in sources.values()]
    def add(rows,c):
        seen.append(c)
        for i,p in enumerate(rows):
            weights[i] *= p[c]
    for c in prefix:
        add(step(),int(c))
    route = weights.index(max(weights))
    emitted = []
    for _ in range(8):
        experts = step()
        votes = [sum(w*p[y] for w,p in zip(weights,experts)) for y in range(RADIX)]
        y = votes.index(max(votes))
        if y==EOS:
            break
        add(experts,y)
        emitted.append(y)
    return emitted+[-1]*(8-len(emitted)),route


class Protocol(unittest.TestCase):
    def setUp(self):
        self.seq = [bytes([k%17,1,k//2,1,k%5]*4) for k in range(15)]
        self.sources = {l:direct(self.seq[j::3]) for j,l in enumerate(LANG)}
        self.x = np.array([list(q[:8]) for q in self.seq])
        self.net = Circuit(self.sources)

    def test_direct(self):
        for q in self.seq+[bytes([0]*20),bytes([28]*12)]:
            self.assertEqual(Counter(features(q)),direct([q]))

    def test_replay(self):
        c = merge(self.sources.values())
        self.assertEqual(unpack(pack(c)),dict(c))
        with self.assertRaises(ValueError):
            unpack(pack(c)+b"x")
        for b in [b"\x81\x00",b"\x01",pack({32:1})[:-1],pack({63:1}),pack({64:1}),
                  pack({(32+29)*32:1}),b"\x01\x20\x00",b"\x02\x20\x01\x00\x01"]:
            with self.subTest(b=b),self.assertRaises(ValueError):
                unpack(b)

    def test_transfer(self):
        m = dict(sizes=[5],streams={l:{"sha256":l} for l in LANG})
        a = {}
        for l in LANG:
            c = self.sources[l]
            raw = pack(c)
            z = zlib.compress(raw)
            r = dict(limit=5,sent_bytes=len(z),packet=sha(z),raw_bytes=len(raw),raw_sha256=sha(raw),
                     increments=sum(c.values()),events=105,active=len(c),state=sha(raw))
            a[l] = (dict(input_manifest=sha(body(m)),name=l,stream=l,records=[r],
                         total_bytes=len(z),digest=sha(z)),z)
        self.assertEqual(list(collect(m,a))[0][1],self.sources)
        with self.assertRaises(ValueError):
            list(collect(m,{l:a[l] for l in LANG[:-1]}))
        for key in ("state","increments","events","raw_bytes","raw_sha256","packet","limit","active"):
            b = deepcopy(a)
            b[LANG[0]][0]["records"][0][key] = 0
            with self.subTest(key=key),self.assertRaises(ValueError):
                list(collect(m,b))
        for k in ("name","input_manifest","stream","digest"):
            b = deepcopy(a)
            b[LANG[0]][0][k] = ""
            with self.subTest(key=k),self.assertRaises(ValueError):
                list(collect(m,b))
        with self.assertRaises(ValueError):
            increment(z+z,dict(r,packet=sha(z+z),sent_bytes=2*len(z)))

    def test_probability(self):
        c = merge(self.sources.values())
        model = Model(c)
        h = np.zeros(len(self.seq),np.int64)
        for i in range(15):
            expected = [[float(f) for f in scalar(c,q[:i])] for q in self.seq]
            np.testing.assert_allclose(model.predict(h,i),expected,rtol=2e-15,atol=1e-16)
            h = advance(h,np.array([q[i] for q in self.seq]))

    def test_exact_routing(self):
        out,selected = greedy(self.net,1,self.x,np.arange(len(self.x))%3)
        for r,q in enumerate(self.x):
            guess,i = reference(self.sources,q)
            self.assertEqual(out[4,r].tolist(),guess)
            self.assertEqual(int(selected[r]),i)

    def test_only_oracle_sees_locale(self):
        a,b = [greedy(self.net,1,self.x,np.full(len(self.x),k))[0] for k in (0,1)]
        np.testing.assert_array_equal(a[1:],b[1:])

    def test_stops(self):
        net = Circuit({l:direct([bytes(range(8))]*60) for l in LANG})
        out,k = greedy(net,1,np.tile(np.arange(8),(2,1)),np.array([0,2]))
        np.testing.assert_array_equal(k,[0,0])
        np.testing.assert_array_equal(out,-np.ones_like(out))

    def test_paths(self):
        self.assertEqual(len(withdrawals(self.sources,self.x)),3)
        x = np.array([list(q)+[EOS] for q in self.seq])
        m = measure(self.net,x,np.arange(len(x))%3)
        self.assertTrue(m[-1]["max_mixture_error_bits"]<1e-11)


if __name__=="__main__":
    unittest.main()
