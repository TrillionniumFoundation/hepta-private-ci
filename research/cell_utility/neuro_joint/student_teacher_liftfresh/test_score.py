"""The formal seed never enters a unit test."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import os
from unittest import TestCase, mock

from . import score as s
from . import act as x

p,y,a,l=s.p,s.y,s.a,s.l


class TestScore(TestCase):
    def test_interval(self):
        result=s.interval(Counter({0:4096}))
        self.assertAlmostEqual(result["upper"],0.042440672366,places=4)
        self.assertEqual(result["lower"],-result["upper"])
        self.assertTrue(s.interval(Counter({1:4096}))["pass_primary"])
        self.assertFalse(s.interval(Counter({-1:4096}))["pass_primary"])

    def test_inputs(self):
        for raw in (b"bad", (y.DRY+"\n").encode(),b"a"*64,b"Z"*64+b"\n"):
            with self.assertRaises(ArithmeticError):
                y.parse(raw)
        self.assertEqual(y.parse(b"a"*64+b"\n"),"a"*64)
        with self.assertRaises(ArithmeticError):
            s.evaluate({"accounts":0,"methods":tuple(range(49)),"seed":"wrong"},[],y.DRY)

    def test_dry_replay(self):
        repo=Path(os.environ["TAU_REPO"])
        env=x.g.environment(repo)
        routes=y.schedule(env)
        tables,_=l.certify()
        records=[]
        methods=a.RULES+("retail",)+tuple(f"air_{k}" for k in range(20))+tuple(
            f"anchor_{k}" for k in range(20))+l.MODES
        heads={k:(0,)*85 for k in methods}
        calls=Counter()
        old=y.draw
        def guarded(seed,index,stream):
            self.assertNotEqual(stream,"latent")
            return old(seed,index,stream)
        with mock.patch.object(y,"draw",guarded):
            for index in range(16):
                q,m=y.generate(y.DRY,index,env,routes)
                observed=y.verify_projection(q,m)
                codes=bytearray()
                for b in a.BUDGET:
                    control=p.finite(methods,heads,tables,b,observed)
                    for name in methods:
                        out=x.request(q,name,heads,tables,b)
                        calls.update(profiles=out.profile,details=len(out.used))
                        codes.append(p.pack(out,b))
                    self.assertEqual(bytes(codes[-len(methods):]),control)
                records.append(x.record(q,m,bytes(codes)))
        row=dict(methods=methods,accounts=16,seed=sha256((y.DRY+"\n").encode()).hexdigest(),**calls)
        result=s.evaluate(row,records,y.DRY)
        self.assertEqual(result["primary"]["ties"],16)
        self.assertEqual(set(result["counts"]),set(l.KINDS))

    def test_mismatch(self):
        with mock.patch.object(x,"run",return_value=({"wrong":True},[],{})),mock.patch.object(
                Path,"read_bytes",return_value=b"{}"),mock.patch.object(s,"evaluate") as score:
            with self.assertRaises(ArithmeticError):
                s.run(Path("."),True)
            score.assert_not_called()
