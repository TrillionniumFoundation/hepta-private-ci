"""Scalar conditional estimates, exact alert borders and independent paired audits."""
from collections import defaultdict
from fractions import Fraction
import json
from math import fsum
import unittest
import numpy as np
import compare_heads as c
from compare_heads import guard, hist, Q, ROOT, RISK, WIDTH


def controls(row,warm):
    # One sequence only. Input and target are success bits.
    m = json.loads((RISK/"results/evaluation.json").read_bytes())["filter"]
    w = [x[0] for x in m["modes"]]
    encode = lambda p:int((3/8+p/16)*Q+.5)
    decode = lambda v:max(0.,min(1.,16*(v/Q-3/8)))
    q = [encode(x[3]) for x in m["modes"]]
    def after(j):
        return m["modes"][j][1]+(m["modes"][j][2]-m["modes"][j][1])*decode(q[j])
    for n, actual in enumerate(row[:-1],1):
        for j, (_,lo,hi,pi) in enumerate(m["modes"]):
            p = decode(q[j])
            a,b = (1-hi,1-lo) if actual else (hi,lo)
            likelihood = p*a+(1-p)*b
            w[j] *= likelihood
            q[j] = (3*encode(p*a/likelihood)+2)//4+int(.25*Q*(3/8+pi/16)+.5)
        if n >= warm:
            past = row[:n]
            follow = [y for x,y in zip(past,past[1:]) if x==actual]
            yield (1.-fsum(w[k]*after(k) for k in range(4))/fsum(w),
                   (.5+sum(follow))/(1+len(follow)),sum(past[-4:])/4)


def scalar_margins(a,b,cost,kind,full):
    if kind == "q24":
        source, side = int(a*Q+.5), int(b*Q+.5)
        first = (source+side+1)//2 if not full else side
        forecast = Fraction(source,Q)
        proposed = Fraction(first,Q)
    else:
        forecast = Fraction(float(np.float32(a)))
        aux = Fraction(float(np.float32(b)))
        proposed = aux if full else Fraction(float(np.float32(float((forecast+aux)/2))))
    t = Fraction(cost, cost+1)
    is_alarm = lambda p:p < t if cost == 1 else p <= t
    if is_alarm(forecast) == is_alarm(proposed):
        return float(proposed)
    if kind == "q24":
        u = (t*Q).__floor__()
        if cost == 1:
            u -= 1
        return (u+int(not is_alarm(forecast)))/Q
    # Enumerate the neighboring representable words without using vector projection.
    raw = int(np.float32(float(t)).view("<u4"))
    possible = [Fraction(float(np.uint32(word).view("<f4"))) for word in range(raw-2,raw+3)]
    legal = [p for p in possible if is_alarm(p) == is_alarm(forecast)]
    return float(min(legal,key=lambda x:abs(proposed-x)))


class TestBlend(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records, cls.rows, _ = c.sources()

    def test_matched_forecasts(self):
        for tag,warm in (("short",4),("long",8)):
            fixed = c.experts(self.rows[tag],tag)
            actual = np.array([x for row in self.rows[tag] for x in controls(row,warm)])
            self.assertEqual(len(actual),len(fixed["four"]))
            self.assertLess(abs(actual-np.column_stack([fixed[k] for k in c.EXPERTS])).max(),2e-14)

    def test_adjacent_thresholds(self):
        for kind in c.DTYPES:
            for cost in (1,5):
                u,v = c.bounds(cost,kind)
                numbers = c.decode(np.array([u,v]),kind)
                self.assertEqual(hist.alerts(numbers,cost).tolist(),[True,False])
                points = [0.,.1,.5,5/6, .9,1.,*numbers]
                pairs = np.array([(x,y) for x in points for y in points])
                x,y = [c.encode(side,kind) for side in pairs.T]
                for full in (False,True):
                    q = c.project(x,c.blend(x,y,kind,full),kind,cost)
                    oracle = [scalar_margins(a,b,cost,kind,full) for a,b in pairs.tolist()]
                    self.assertEqual(c.decode(q,kind).tolist(),oracle)
                    self.assertTrue(np.array_equal(c.project(x,q,kind,cost),q))

    def test_separate_quantization(self):
        p = np.array([np.nextafter(np.float32(.5),np.float32(0))])
        self.assertTrue(hist.alerts(c.decode(c.encode(p,"fp32"),"fp32"),1)[0])
        self.assertFalse(hist.alerts(c.decode(c.encode(p,"q24"),"q24"),1)[0])
        for invalid in (np.inf, np.nan, -.001, 1.01):
            for kind in c.DTYPES:
                with self.assertRaises(ValueError):
                    c.encode(np.array([invalid]),kind)
        with self.assertRaises(ValueError):
            c.bounds(2,"fp32")
        with self.assertRaises(ValueError):
            c.blend(np.zeros(3), np.zeros(2), "q24", False)

    def test_full_replacement_uses_only_decision(self):
        for kind in c.DTYPES:
            for cost in (1,5):
                v = c.encode(np.array([0.,.125,.875,1.]),kind)
                parent = c.encode(np.array([0.,0.,1.,1.]),kind)
                child = c.encode(np.array([1.,1.,0.,0.]),kind)
                for item in (parent,v):
                    merged = c.blend(item,child,kind,True)
                    self.assertTrue(np.array_equal(merged,child))
                self.assertTrue(np.array_equal(c.project(parent,child,kind,cost),
                                                c.project(v,child,kind,cost)))

    def test_scores(self):
        saved = json.loads((ROOT/"RESULTS.json").read_bytes())
        native = json.loads((ROOT/"NATIVE.json").read_bytes())
        self.assertEqual(native["recorded_pairs"],6*3*3174)
        for kind in c.DTYPES:
            for tag in ("short","long"):
                cost, spans, y, _ = self.records[tag,"0.1B"]
                sides = c.experts(self.rows[tag],tag)
                models = saved["results"][kind][tag]["models"]
                for size in WIDTH:
                    x = self.records[tag,size][3] if (tag,size) in self.records else c.supplement(size)
                    p = c.encode(x,kind)
                    for method, q, raw in c.cases(p,sides,kind,cost):
                        report = models[size]["methods"][method]
                        z = c.decode(q,kind)
                        by = defaultdict(list)
                        start = 0
                        for group,length in spans:
                            errors = [(int(y[i])-float(z[i]))**2 for i in range(start,start+length)]
                            by[group].append(fsum(errors)/length)
                            start += length
                        repo = [fsum(by[g])/len(by[g]) for g in sorted(by)]
                        self.assertAlmostEqual(fsum(repo)/len(repo),report["brier"],places=14)
                        delta = [a-b for a,b in zip(repo,models[size]["methods"]["parent"]["by_repo"],strict=True)]
                        omitted = [fsum(delta[:i]+delta[i+1:])/(len(delta)-1) for i in range(len(delta))]
                        self.assertAlmostEqual(report["loo_range"][0],min(omitted),places=14)
                        self.assertAlmostEqual(report["loo_range"][1],max(omitted),places=14)
                        flags = [v < .5 if cost == 1 else v <= 5/6 for v in z]
                        self.assertEqual(report["fn"],sum(not f and not v for f,v in zip(flags,y)))
                        self.assertEqual(report["fp"],sum(f and int(v) for f,v in zip(flags,y)))
                        if raw is not None:
                            self.assertEqual(report["alarm_flips"],0)
                            if kind == "q24":
                                entry = native["results"][tag][size][method]
                                pairs = np.column_stack((raw,q)).astype("<i8")
                                self.assertEqual(entry["pair_sha256"],c.sha(pairs.tobytes()))
                                self.assertEqual(entry["brier"],report["brier"])


if __name__ == "__main__":
    unittest.main()
