"""Evaluate derivatives, initialization, tuning, assignment and the separation of test inputs."""
from dataclasses import replace
from pathlib import Path
import copy
import json
import unittest
import numpy as np

from massive_cell import demonstrations,respond
from massive_data import FRONT,N,ROOT,dataset
from massive_match import (calibration,evaluate,select,third,verify_timing)
from massive_match_fit import BP,choose,fixed_steps,scoring,spectrum
from massive_panel import body


def cost(scores,labels):
    a = scores-scores.max(axis=1,keepdims=True)
    return np.mean(np.log(np.exp(a).sum(axis=1))-np.sum(labels*a,axis=1))


class Match(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.task,bank = dataset()
        cls.demo = demonstrations(cls.task,bank)["center"]
        cls.d = third(cls.task)
        cls.args = calibration(cls.task,cls.d,cls.demo)
        cls.reports,cls.fits,cls.trace = select(cls.args)

    def test_derivatives(self):
        rng = np.random.default_rng(227)
        z,y,p = self.args[:3]
        labels = np.eye(60)[y]
        initial = z@(4*p)
        for kind in ("B","L"):
            net = BP(kind,64)
            self.assertTrue(np.array_equal(net.scores(z,initial),initial))
            net.reach(z,initial,labels,4)
            grads = net.gradients(z,initial,labels)
            for w,g in zip(net.params,grads,strict=True):
                self.assertGreater(np.max(abs(g)),1e-7)
                original = w.copy()
                for trial in range(4):
                    v = rng.normal(size=g.shape)
                    v/=np.linalg.norm(v)
                    eps = 1e-5
                    w[:]=original+v*eps
                    plus = cost(net.scores(z,initial),labels)
                    w[:]=original-v*eps
                    minus = cost(net.scores(z,initial),labels)
                    w[:]=original
                    self.assertAlmostEqual((plus-minus)/(2*eps),float((g*v).sum()),delta=4e-9)

    def test_steps(self):
        z,y,p = self.args[:3]
        pair = self.reports["R"]["chosen"]
        a,b,eta,mu,L = spectrum(z,y,pair[0])
        result = self.fits["R"][0]
        self.assertLess(np.max(abs(a@result-b-pair[0]*pair[1]*p)),1e-10)
        first = pair[1]*p
        g = z.T@(z@first-np.eye(60)[y])
        self.assertLess(np.max(abs(first-eta*g-self.fits["G1"][0])),1e-12)
        for offset in (-1,0):
            w,_ = fixed_steps(z,y,p,pair,self.trace["steps"]+offset)
            self.assertEqual(np.max(abs(result-w))<=1e-8,offset==0)
        self.assertAlmostEqual(np.linalg.norm(np.eye(len(a))-eta*a,2),self.trace["contraction"],places=12)

    def test_development(self):
        for key,r in self.reports.items():
            self.assertEqual(len({tuple(row[:2]) for row in r["table"]}),16)
            self.assertEqual(r["chosen"],min(r["table"],key=lambda t:(-t[2],-t[3],t[0],t[1]))[:2])
        self.assertEqual(choose({"L":{"score":[1,1]},"B":{"score":[1,1]}}),"L")
        d = replace(self.d,examples=None,y=None,description=None,language=None,earlier=None,exact=None)
        task = replace(self.task,action=self.task.action[:FRONT])
        report,fits,trace = select(calibration(task,d,self.demo))
        self.assertEqual(report,self.reports)
        self.assertEqual(trace,self.trace)
        for k,f in fits.items():
            self.assertTrue(np.array_equal(scoring(f,self.d.x),scoring(self.fits[k],self.d.x)))

    def test_reproduction(self):
        clock = json.loads((ROOT/"massive_match_clock.json").read_bytes())
        record,changes,raw = evaluate(clock)
        self.assertEqual(body(record)+b"\n",(ROOT/"massive_match.json").read_bytes())
        self.assertEqual(body(changes)+b"\n",(ROOT/"massive_match_pairs.json").read_bytes())
        self.assertEqual(record["results"]["G"]["disagreements"],0)
        for k,items in changes.items():
            gain = sum(u.bit_count()-v.bit_count() for _,u,v in items)
            self.assertEqual(gain,record["results"]["R"]["score"]["all"][1]-
                             record["results"][k]["score"]["all"][1])
        altered = copy.deepcopy(raw)
        altered["median"]["R"][0]+=1
        with self.assertRaises(ValueError):
            verify_timing(altered)
        altered = copy.deepcopy(raw)
        altered["order"][0].reverse()
        with self.assertRaises(ValueError):
            verify_timing(altered)


if __name__=="__main__":
    unittest.main()
