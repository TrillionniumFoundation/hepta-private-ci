import json
import os
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
import unittest
from limit_native import ASK,POST,build,invoke,frame,Local
from limit_execute import gather,HERE


@unittest.skipUnless(os.getenv("CC_HIA") and os.getenv("HIA"),"pinned HIA compiler")
class NativeLimit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.pair,cls.meta = build(Path(os.environ["HIA"]),Path(os.environ["CC_HIA"]),Path(cls.tmp.name))
        cls.ask,cls.post = cls.pair
        cls.prior = json.loads((HERE/"limit_priors.json").read_bytes())["transfer_verified"]["32"]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_real(self):
        log = json.loads((HERE/"limit_execute.json").read_bytes())
        self.assertEqual(log["compiler"],self.meta)
        if os.getenv("MATRIX"):
            self.assertEqual(gather(self.pair,os.environ["MATRIX"])[0],log["comparisons"])

    def test_reserve(self):
        for h in range(33):
            for x in (-1,0,1):
                avail = 776-20*h+x
                a = [ASK,1,0,1,avail,h]+[42,0,0]*10
                self.assertEqual(invoke(self.ask,a,2),(1,1 if x>=0 else 10))
                b = [POST,1,1,1,1,0,32,0,0,avail,15]+[h]*15
                if x<0:
                    self.assertRaises(ValueError,invoke,self.post,b,18)
                else:
                    self.assertEqual(invoke(self.post,b,18),(1,0,x,32,*([h]*14)))

    def test_reject(self):
        cases = [(self.ask,[ASK,1,1,1,12016,0]+[34,0,0]*10,8,
                  [(0,POST),(1,0),(1,501),(2,10),(3,0),(3,266001),(4,408017),(5,33),
                   (6,232),(7,126),(8,1)]),
                 (self.post,[POST,1,1,0,0,1,1,0,0,12016,15]+[0]*15,72,
                  [(0,ASK),(1,0),(2,2),(3,1),(4,1),(5,2),(6,0),(6,33),(7,1),(8,1),
                   (9,408017),(10,16),(10,25),(11,33),(12,1)])]
        for program,words,n,edits in cases:
            for i,z in edits:
                x = words.copy()
                x[i] = z
                self.assertNotEqual(program.call(frame(x),n)[0],0)
            for payload,cap in ((frame(words)[:-1],n),(frame(words)+bytes(1),n),
                                (frame(words),n-1),(frame(words),n+1)):
                self.assertNotEqual(program.call(payload,cap)[0],0)

    def test_random_feedback(self):
        rng = Random(298)
        for k in (15,25):
            for _ in range(500):
                y,c = rng.randint(0,1),rng.randint(1,32)
                loss = sorted([rng.randint(0,32) for _ in range(k)],reverse=True)
                load = rng.randrange(k)
                s = rng.randint(0,231*load)
                cash = rng.randint(776,200000)
                n = rng.randint(4*load+1,20*k)
                pkt = [POST,n,n,2,2,y,c,load,s,cash,k]+loss
                observed = invoke(self.post,pkt,k+3)
                update = sorted(loss+[c*(1-y)],reverse=True)[:k]
                self.assertEqual(observed,(load+1,s+200*y+32-c,
                                 cash+4*(200*y-c)-8-20*(sum(update)-sum(loss)),*update))

    def test_pending(self):
        a = Local(self.pair,[[1,[43]*10] for _ in range(50)],300)
        self.assertEqual(a.request(0,2),1)
        self.assertRaises(ValueError,a.request,0,0)
        for tail in [(2,1,1,1),(1,0,1,1),(1,1,1,33)]:
            self.assertRaises(ValueError,a.reply,*tail)
            self.assertEqual((a.pending,a.n,a.balance,sum(a.load)),(1,1,12016,0))
        a.reply(1,1,0,32)
        self.assertRaises(ValueError,a.reply,1,1,0,32)
        self.assertEqual((a.pending,a.n,a.balance,sum(a.load)),(-1,1,11240,1))
