from math import inf,log2,fsum
from random import Random
import unittest

from utf8_content import encode,train
from utf8_guard import Reader,Head,score
from utf8_parallel import mixture,readout


class CircuitTests(unittest.TestCase):
    def test_equal(self):
        for n in range(7):
            for bits in (0.,1.,104.,1.e7):
                self.assertEqual(mixture(bits,[bits]*n),bits)

    def test_long(self):
        self.assertEqual(mixture(1.e7,[1]*6),1+log2(10/6))
        self.assertEqual(mixture(5,[1.e6]*6),5+log2(2.5))
        for bad in (inf,-1.,float("nan")):
            self.assertRaises(ValueError,mixture,bad,[1.,2.])
            self.assertRaises(ValueError,mixture,1.,[bad])

    def test_telescoping_and_permutation(self):
        rng=Random(527)
        texts=["语言","字节","pet 🐕","áÉ","tail","📝","العربية"]
        heads=[Head(train(encode([w]))) for w in texts]
        for n in range(7):
            for text in [*texts,"".join(rng.choices(texts,k=15))]:
                h=heads[:n+1]
                readers=list(map(Reader,h))
                weights=[4/(4+n)]+[1/(4+n)]*n
                total=[]
                for x in text.encode():
                    nums=[w*r.step(x)[-1] for w,r in zip(weights,readers,strict=True)]
                    p=fsum(nums)
                    total.append(-log2(p))
                    weights=[v/p for v in nums]
                    self.assertAlmostEqual(fsum(weights),1.,places=13)
                base,*extra=[score(a,text)["loss"]["mix"] for a in h]
                bits=mixture(base,extra)
                self.assertAlmostEqual(bits,fsum(total),places=10)
                self.assertEqual(mixture(base,extra[::-1]),bits)

    def test_label_only_affects_omission(self):
        hs=[Head(train(encode([chr(k+104)*8]))) for k in range(14)]
        allrows=[readout(hs,"ooooooo",j) for j in range(10)]
        self.assertEqual(len({r[1][:-1] for r in allrows}),1)
        self.assertGreater(allrows[4][1][-1],allrows[0][1][-1])
        for _,v,_ in allrows[:4]:
            self.assertEqual(v[-1],v[9])
