from itertools import product
from random import Random
from unittest import TestCase

from . import codec as c


class Codec(TestCase):
    def test_rank(self):
        seq = [k for k in product(range(7),repeat=5) if sum(k)<=6]
        ids = [c.rank(h) for h in seq]
        self.assertEqual(sorted(ids),list(range(len(seq))))
        self.assertEqual(list(map(c.unrank,ids)),seq)
        self.assertEqual(c.unrank(c.HIST-1),(512,0,0,0,0))
        self.assertRaises(ArithmeticError,c.rank,(300,300,0,0,0))
        self.assertRaises(ArithmeticError,c.unrank,c.HIST)

    def test_resolution(self):
        for model in c.models():
            layer = model.layer
            self.assertEqual(model.bits,(39,41)[model.id])
            self.assertEqual(model.first,75)
            self.assertEqual(model.bytes,9)
            self.assertFalse(model.decision((74,0,0,0,0)))
            self.assertTrue(model.decision((75,0,0,0,0)))
            self.assertEqual(model.slots,439)
            rng = Random(8)
            for j in range(200):
                n = rng.randrange(1,c.N+1)
                raw = tuple(rng.choice(model.alphabet) for _ in range(n))
                self.assertEqual(model.decision(tuple(raw.count(k) for k in model.alphabet)),
                                 layer.exact(tuple(raw.count(k) for k in range(7))))

    def test_valid(self):
        for model in c.models():
            h = (75,0,0,0,0)
            valid = c.pack(model,h,75)
            score = 75*model.maximum
            self.assertEqual(c.unpack(model,valid),(h,75))
            state = c.save_score(model,score,75,75)
            self.assertEqual(c.read_score(model,state),(score,75,75))
            self.assertRaises(ArithmeticError,c.pack,model,h,0)
            self.assertRaises(ArithmeticError,c.pack,model,h,76)
            self.assertRaises(ArithmeticError,c.unpack,model,b"\xff"*6)
            self.assertRaises(ArithmeticError,c.unpack,c.models()[1-model.id],valid)
            self.assertRaises(ArithmeticError,c.read_score,c.models()[1-model.id],state)
            self.assertRaises(ArithmeticError,c.read_score,model,b"\xff"*9)
            self.assertRaises(ArithmeticError,c.save_score,model,score+1,75,75)

    def test_prefix(self):
        truth = c.p.s.a.FACTORS
        for model in c.models():
            for raw in (bytes(c.N),bytes([6])*c.N,bytes(400)+bytes([6])*112):
                h = [0]*5
                num = den = 1
                first = 0
                for j,symbol in enumerate(raw,1):
                    num *= truth[symbol].numerator
                    den *= truth[symbol].denominator
                    if num>=960*den and not first:
                        first = j
                    h[model.alphabet.index(symbol)] += 1
                    self.assertEqual(c.unpack(model,c.pack(model,tuple(h),first)),(tuple(h),first))
