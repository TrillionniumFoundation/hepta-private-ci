import unittest
from math import fsum,log2
from random import Random
from utf8_content import LETTERS,STOP,encode,train
from utf8_content_checks import STARTS
from utf8_guard import Head,PRIOR,Reader,score


class PrefixTest(unittest.TestCase):
    def setUp(self):
        self.table=train(encode(["", "hello", "música", "中文", "👩🏽"]))
        self.head=Head(self.table)

    def test_mass(self):
        for prefix in ["","hello  there","a你𐎤","世界🐎🐎","ℝ","سلام"]:
            for start in STARTS:
                r=Reader(self.head)
                for y in [*prefix.encode(),*start]:
                    r.step(y)
                s,_=r.prefix.slot()
                p=[r.values(y) for y in LETTERS[s] if y!=STOP]
                for dist in zip(*p,strict=True):
                    self.assertGreater(min(dist),0)
                    self.assertAlmostEqual(fsum(dist),1.,places=13)
                self.assertAlmostEqual(fsum(r.weights),1.,places=13)
                self.assertRaises(ValueError,r.step,STOP)

    def test_empty(self):
        self.assertEqual(set(score(self.head,"")["loss"].values()),{0.})
        r=Reader(Head(train([])))
        for x in "xĀㅤ😂".encode():
            p=r.values(x)
            self.assertEqual(p[1],p[2])
            r.step(x)

    def test_prefix_only(self):
        r=Reader(self.head)
        s=Reader(self.head)
        self.assertEqual(r.weights,PRIOR)
        for x in "opaque 🖋".encode():
            for y in LETTERS[s.prefix.slot()[0]]:
                if y!=STOP:
                    s.values(y)
            self.assertEqual(r.step(x),s.step(x))
            self.assertEqual(r.weights,s.weights)

    def test_untrained_independence(self):
        z=Head(train([]))
        for w in ("", "a", "ß🐟", "عالم", "one two / 三"):
            a=score(self.head,w)["loss"]
            b=score(z,w)["loss"]
            for k in ("local","range","untrained"):
                self.assertEqual(a[k],b[k])
            self.assertLessEqual(a["mix"],a["untrained"]+1+1e-10)

    def test_telescoping(self):
        rng=Random(1127)
        for _ in range(28):
            w="".join(rng.choice("Abß🖋 哇🇦") for _ in range(36))
            r=score(self.head,w)
            for k,c in zip(("local","native","global","range","hybrid"),PRIOR,strict=True):
                self.assertLessEqual(r["loss"]["mix"],r["loss"][k]-log2(c)+1e-10)
            self.assertLess(r["error"],1e-10)


if __name__=="__main__":
    unittest.main()
