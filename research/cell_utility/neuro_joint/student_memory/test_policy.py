"""Visibility constraints, delayed memory, compressed states and frozen model inventory."""
from hashlib import sha256
import json
import unittest

import numpy as np

from student import retail as env
from . import train,policy as p


class MemoryTest(unittest.TestCase):
    def test_hidden_text(self):
        cancel=[env.View(j,"cancel this order",True,False,"pending" if j==2 else "") for j in range(3)]
        change=[p.replace(v,text="change the address") for v in cancel]
        a,b=train.project([cancel,change],"handoff")
        self.assertNotEqual(a[0],b[0])
        self.assertEqual(a[1:],b[1:])
        self.assertFalse(any(a[2][9:13]))
        held=train.project([cancel],"retained")[0]
        self.assertNotEqual(held[2],a[2])
        self.assertEqual(a[0],held[0])
        for name in ("lag","now","first","bits","first_cross","ema_cross"):
            view=p.represent([a,b],p.vector(name))
            z=p.features(view,name)
            self.assertEqual(z.shape,(2,p.dimensions(name)))
            self.assertEqual(np.array_equal(*z),name in ("lag","now"))

    def test_no_cross_episode(self):
        a=tuple([tuple(int(i==k) for i in range(64)) for k in (0,12,3)])
        b=(a[1],)
        now,lag=p.represent([a,b],"lag")
        self.assertEqual(lag[1].sum(),0)
        _,ema=p.represent([a,b],"ema")
        np.testing.assert_array_equal(ema[1],now[1]*.5)
        np.testing.assert_array_equal(ema[0,[0,12,3]],[.125,.25,.5])
        paths,inv=p.unique([a,b,a,b,a])
        self.assertEqual([paths[i] for i in inv],[a,b,a,b,a])

    def test_zero_abstains(self):
        seq=((0,)*64,)
        student=p.Student(np.zeros((3,65,8)),"now",[],None)
        self.assertEqual(student.next([seq,seq],0),([-1,-1],1))
        with self.assertRaises(ArithmeticError):
            student.next([seq],1)

    def test_lock(self):
        path=train.HERE/"lock.json"
        if not path.exists():
            self.skipTest("not frozen")
        record=json.loads(path.read_bytes())
        self.assertEqual(record["training"]["examples"],3234)
        for file,h in record["sources"].items():
            self.assertEqual(h,sha256((train.HERE/file).read_bytes()).hexdigest())
        for condition,stats in record["training"]["conditions"].items():
            self.assertIn(condition,p.CONDITIONS)
            self.assertEqual(set(stats["models"]),set(p.METHODS))
            for name,summary in stats["models"].items():
                self.assertEqual(summary["scalars"],p.dimensions(name)*3*8)
