"""Sixteen all-zero fixtures, hand-set templates and a fail-closed check before latent scoring."""
from hashlib import sha256
import os
from pathlib import Path
from unittest import TestCase,mock

from . import score as s

u,x,a=s.u,s.x,s.a


class TestTransfer(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env=u.environment(Path(os.environ["TAU_REPO"]))

    def test_sequential(self):
        q,m=u.generate(u.DRY,0,self.env)
        sid=m.identifiers["D"]
        text=f"Please identify line {sid}."
        reader=u.Session(q,text)
        self.assertEqual(reader.mentions,(True,False,False,False))
        with self.assertRaises(ArithmeticError):
            reader.take(1)
        self.assertTrue(reader.take(0).mentioned)
        with self.assertRaises(ArithmeticError):
            reader.finish((1,),3)
        reader.finish((0,),3)
        with self.assertRaises(ArithmeticError):
            reader.take(1)
        out=x.call(q,text,"template",3,{})
        self.assertEqual((out.used,out.selected),((0,),(0,)))

    def test_trace(self):
        methods=(*s.MAINS,*s.SINGLES,*a.RULES,"template")
        heads={k:(0,)*85 for k in (*s.MAINS,*s.SINGLES)}
        records=[]
        raw=u.draw
        def guard(seed,index,kind):
            self.assertNotEqual(kind,"private-intent")
            return raw(seed,index,kind)
        profiles=details=0
        with mock.patch.object(u,"draw",guard):
            for i in range(16):
                q,m=u.generate(u.DRY,i,self.env)
                row,_,usage=x.act(q,m,methods,heads)
                profiles+=usage[0]
                details+=usage[1]
                records.append(row)
                self.assertEqual(q.canonical,u.restore(q.literal))
        lock=dict(seed=sha256((u.DRY+"\n").encode()).hexdigest(),samples=16,methods=methods,
                  usage=dict(profiles=profiles,details=details),predictions=16*len(methods)*6)
        report=s.evaluate(lock,records,u.DRY)
        self.assertFalse(report["passed"])
        self.assertEqual(report["drift"]["template"]["changed"],0)
        self.assertEqual(set(report["counts"]),set(u.KINDS)-{"id"})
        for r in report["primary"].values():
            self.assertEqual(r["ties"],16)

    def test_all_roles(self):
        q,m=u.generate(u.DRY,0,self.env)
        handles=m.identifiers
        first,last=handles["B"],handles["A"]
        text=f"Please identify {first}, do not include {last}."
        codes,_,_,_=x.projected(q,text)
        correct=codes.index(first)
        selected=x.call(q,text,"template",3,{})
        reversed_text=f"Please identify {last}, do not include {first}."
        self.assertEqual(selected.selected,(correct,))
        self.assertEqual(x.projected(q,text),x.projected(q,reversed_text))
        self.assertNotEqual(x.call(q,reversed_text,"template",3,{}).selected,selected.selected)
        fake=x.Record("hidden","ABCD","A","B",False,b"")
        with mock.patch.object(u,"draw") as fixed:
            fixed.return_value.choice.return_value="A"
            left=s.target(fake,u.DRY,0)
            fixed.return_value.choice.return_value="B"
            right=s.target(fake,u.DRY,0)
            self.assertNotEqual(left,right)

    def test_mismatch(self):
        with mock.patch.object(x,"run",return_value=({"wrong":True},[],{})),mock.patch.object(
                Path,"read_bytes",return_value=b"{}"),mock.patch.object(s,"evaluate") as score:
            with self.assertRaises(ArithmeticError):
                s.run(Path("."),True)
            score.assert_not_called()
