from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import os
import json
import numpy as np
import calc_peer as c


class TrialTest(unittest.TestCase):
    def test_frame(self):
        s = c.a.Moments()
        x = np.arange(c.a.D).reshape((1,-1))*0.03
        s.add(x,np.ones((1,4)))
        message = c.packet(s)
        self.assertEqual(len(message),273448)
        t = c.recover(message)
        np.testing.assert_array_equal(t.g,s.g)
        np.testing.assert_array_equal(t.h,s.h)
        self.assertRaises(ValueError,c.recover,message[:-1])
        self.assertRaises(ValueError,c.recover,np.float64(float("nan")).tobytes()+message[8:])
        s.g[0,1] += 1
        self.assertRaises(ValueError,c.packet,s)

    def test_causal_ties(self):
        trial = c.Trial(0,"online",-1)
        for b,expected in enumerate([[],[1],[2],[3],[1],[2]]):
            r = trial.choose(b)
            self.assertEqual(r,expected)
            trial.observe(r,np.asarray([int(b in (1,2))]),np.asarray([int(b==4)]))
        self.assertRaises(ValueError,trial.observe,[0],np.array([1]),np.array([0]))

    def test_nocontact(self):
        t = c.Trial(1,"online",2)
        for b in range(8):
            sources = t.choose(b)
            self.assertNotIn(2,sources)
            if b>=4:
                self.assertEqual(sources,[])
            t.observe(sources,np.array([1]),np.array([1]))

    def test_data(self):
        j = json.loads(Path(__file__).with_name("calc_peer.json").read_bytes())
        self.assertFalse(j["passed"] or j["production"] or j["settlement"])
        s = j["metrics"]
        self.assertEqual([s[k]["positive"] for k in ["ring","all","online"]],[29,28,25])
        self.assertEqual(s["online"]["all_safe"],0)
        self.assertEqual(s["online"]["received"],587)
        self.assertEqual(s["all"]["floor"],"-2630/1491")
        for key,b in j["panels"].items():
            self.assertEqual(len(b["seals"]),8)
            for kind,drop in j["frames"]:
                z = b["runs"][kind+str(drop)]
                self.assertEqual(z["hits"],b["runs"]["local-1"]["hits"]+z["new"]-z["lost"])
                for k,t in enumerate(z["owners"]):
                    self.assertEqual(t["edges"][0],0)
                    for e in t["edges"]:
                        self.assertFalse(e&(1<<k))
                        if drop!=-1:
                            self.assertFalse(e&(1<<drop))
                        if kind!="all":
                            self.assertLessEqual(e.bit_count(),1)
                    self.assertEqual(t["bytes"],sum(e.bit_count() for e in t["edges"])*j["size"])

    def test_first_decision_before_feedback(self):
        with TemporaryDirectory() as tmp:
            dest = Path(tmp)
            seen = []
            def label(i):
                self.assertTrue((dest/("b%d.json"%(i//4))).is_file())
                self.assertFalse((dest/("b%d.json"%(i//4+1))).exists())
                seen.append(i)
                return [0,1,0,0]
            r = c.episode(list(range(32)),np.ones((32,c.a.D)),label,dest,"b")
            self.assertEqual(seen,list(range(32)))
            self.assertEqual(r["runs"]["local-1"]["hits"],28)
            self.assertEqual(r["runs"]["online-1"]["cents"],-12)

    @unittest.skipUnless(os.getenv("COG175"),"raw public archives")
    def test_raw(self):
        out = c.report(*(Path(os.environ[k]) for k in ("ARITHMETIC_ROOT","TRANSFER_INPUT","COG175")))
        self.assertEqual(c.p.canonical(out)+"\n",Path(__file__).with_name("calc_peer.json").read_text())
