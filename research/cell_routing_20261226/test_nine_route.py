import json
from fractions import Fraction as Q
from pathlib import Path
import struct
import unittest

from nine_marginal import pin
from nine_side import MENU,dispatch
from nine_route import Surface,direct,crosscheck,rank,criterion,DEVELOPMENT


def point(u,n=1):
    return Q(u),Q(n),((Q(u),Q(1)),)


class Callback:
    def __init__(self,action,p):
        self.rows = []
        self.action = action
        self.p = p

    def __call__(self,label,*args):
        h = struct.pack("<9d",*([0.]*7+[self.p,0.])).hex()
        self.rows.append(dict(label=label,action=self.action,prediction_f64le_hex={"bank":h}))
        return self.action


class Tests(unittest.TestCase):
    def test_terminal(self):
        for p,trg in ((0.,4),(.5,4),(.5001,5),(1.,5)):
            for a in range(7):
                cb = Callback(a,p)
                r = dispatch(cb,"e6_side",{},None,[True]*7,None)
                self.assertEqual(r,trg if a in (4,5) else a)
                self.assertEqual(len(cb.rows),1)
                self.assertEqual(dispatch(cb,"e6",{},None,[True]*7,None),a)
        for p,mask in ((float("nan"),[True]*7),(1.1,[True]*7),(1.,[True]*5+[False]*2)):
            with self.assertRaises(ValueError):
                dispatch(Callback(4,p),"e6_side",{},None,mask,None)

    def test_tail_after_mixing(self):
        x,y = [point(-2,4)],[point(0,2)]
        s = Surface(dict(e6=x,y=y))
        # One in sixteen > the five percent tail, so the rare loss consumes it all.
        self.assertEqual(s.point("e6","y",15)[1],(2,2))
        self.assertEqual(s.gain("e6","y",15)[1],(0,0))
        self.assertEqual(s.gain("y","y",0),((2,2),(2,2),(2,2),(Q(63,25),)*2))
        for k in (-1,17):
            with self.assertRaises(ValueError):
                s.point("e6","y",k)

    def test_rounding(self):
        x = [point(i-3,4) for i in range(7)]
        y = [(Q(1,3),Q(3),((Q(-1),Q(1,3)),(Q(1),Q(2,3))))]*7
        z = [point(0) for _ in x]
        s = Surface(dict(e6=z,x=x,y=y))
        for k in range(17):
            v = s.point("x","y",k)
            crosscheck(v,direct(x,y,k))
            self.assertEqual(v,s.point("y","x",16-k))
            self.assertLessEqual(v[0][0],Q(k,48))
            self.assertGreaterEqual(v[0][1],Q(k,48))

    def test_menu_ties_and_strictness(self):
        s = Surface({a:[point(1)] for a in MENU})
        w,n,m = rank({0:s})
        self.assertEqual((len(w),n,m),(136,1816,0))
        self.assertEqual((w[0][1]["first"],w[0][1]["second"]),(min(MENU),min(MENU)))
        g = [(Q(x),Q(x)) for x in (1,1,0,1)]
        self.assertEqual(criterion([g])[0],0)
        g[2] = (Q(-1),Q(-1))
        self.assertEqual(criterion([g])[0],-40)

    def test_published(self):
        root = Path(__file__).resolve().parent
        raw = (root/"nine_route.json").read_bytes()
        self.assertEqual(pin(raw)["sha256"],"7f7da57b151c4edfc88ca0d5bdf83579fe18825d6f27691aa2df9bda615a92c2")
        d = json.loads(raw)
        a = json.loads((root/"nine_side.json").read_bytes())
        self.assertEqual((a["artifact"]["sha256"],d["raw"]),(DEVELOPMENT,DEVELOPMENT))
        self.assertEqual((d["routes"],d["viable"],len(d["ranking"])),(1816,195,136))
        self.assertEqual(sum(r["eligible"] for r in d["ranking"]),195)
        self.assertEqual(d["eligible_singles"],["naive_q46_b17_side"])
        u = d["ranking"][0]
        self.assertEqual((u["first"],u["second"],u["n"]),
                         ("full_mlp_adam_side","naive_q46_b17_side",11))
        self.assertEqual(len(d["leading_gains"]),6)
        self.assertTrue(all(0<l<=h<=l+1 for row in d["leading_gains"] for l,h in row))


if __name__=="__main__":
    unittest.main()
