from fractions import Fraction as F
import itertools
import unittest

from byte_cell import ALPHABET,STOP,contexts,events,prob,train
from byte_mix import EPS,INITIAL,Head,allowed,evaluate,step
from byte_trial import ROOT
from massive_data import checked


class Mixture(unittest.TestCase):
    def test_reachable_states_against_standard_decoder(self):
        samples=[b"",b"abc",b"\x00"]
        for char in ("\x80","\u07ff","\u0800","\ud7ff","\ue000","\uffff","\U00010000","\U0010ffff","🦀"):
            raw=char.encode()
            samples.extend(b"text"+raw[:n] for n in range(1,len(raw)+1))
        tails=[bytes(v) for k in range(4) for v in itertools.product((128,144,160),repeat=k)]
        for prefix in samples:
            valid=set()
            for s in ALPHABET:
                raw=prefix+(bytes([s]) if s!=STOP else b"")
                for tail in tails if s!=STOP else (b"",):
                    try:
                        (raw+tail).decode("utf-8",errors="strict")
                    except UnicodeDecodeError:
                        continue
                    valid.add(s)
                    break
            self.assertEqual(allowed(prefix),valid)

    def test_normalization_against_enumeration(self):
        h=Head(train(["a","ab","书","æ","🚌",""]))
        for keys,y in events("书🚌abcÿ"):
            valid=allowed(keys[-1])
            legal=sum(prob(h.table,keys,s) for s in valid)
            a,b,u,z,v=h.values(keys,valid,y)
            self.assertAlmostEqual(a/legal,b)
            self.assertGreaterEqual(min(u,z,v),1/23040)
            self.assertAlmostEqual((1-EPS)*b+EPS*u,v)
            for values in zip(*(h.values(keys,valid,s)[1:] for s in valid),strict=True):
                self.assertAlmostEqual(sum(values),1.)

    def test_mixture_product(self):
        p=INITIAL
        total=1.
        direct=list(map(F,p))
        for powers in itertools.permutations((1,2,3)):
            x=tuple(2.**-a for a in powers)
            score,p=step(p,x)
            total*=score
            direct=[n*F(a) for n,a in zip(direct,x,strict=True)]
            self.assertAlmostEqual(total,float(sum(direct)))
            for w,v in zip(p,direct,strict=True):
                self.assertAlmostEqual(w,float(v/sum(direct)))

    def test_underflow_long_incomparable_inputs(self):
        h=Head(train(["ab"]*40))
        row=evaluate("日"*1024,h)
        self.assertLessEqual(row["bits"]["mix"],row["bits"]["u"]+3+1.e-8)

    def test_multilingual_limits(self):
        report=checked(ROOT/"byte_mix_report.json","8a2c779b225a9f773ec4bd1523e434a52d81bb8d374f357160cb2945191f76dd")
        self.assertLess(report["maximum_gap"],1.e-8)
        self.assertEqual(report["strings"],16240)
        for mode in ("all","clean"):
            self.assertEqual(report["gates"][mode]["joint"],
                             dict(transfer=True,quality=True,decreasing=True,routing=False))
            for lang in ("zh-CN","ja-JP","ko-KR","ar-SA"):
                r=report["four"][mode]["languages"][lang]["rate"]
                self.assertGreater(r["mix"],r["u"])
        self.assertEqual(report["draws"]["finished"],report["draws"]["decoded"])


if __name__=="__main__":
    unittest.main()
