from pathlib import Path
import os
from unittest import TestCase,skipUnless

from . import measure as f

v,n,np,m=f.v,f.n,f.np,f.m
TOOLS = ("CHAIN","HEPTA","COMPILER")


class Native(TestCase):
    def test_stream(self):
        layer,weights,curves = n.layer()
        self.assertEqual(len(layer),7760)
        self.assertEqual(int(weights[0].max()),0)
        self.assertEqual(int(curves[0].max()),0)
        events = np.zeros((m.P,f.LENGTH),dtype=np.uint8)
        tickets = np.zeros(m.P,dtype=np.int64)
        for arm in range(m.K):
            bound = int(weights[arm+1,0]+curves[arm+1,f.LENGTH])
            tickets[arm] = v.encode(arm,bound)
            tickets[arm+7] = v.encode(arm,bound+1)
        expected,_ = f.reference(weights,curves,tickets,events)
        self.assertTrue((expected[:7,0]==1).all())
        self.assertTrue((expected[7:,0]==0).all())
        self.assertTrue((expected[14:]==0).all())
        self.assertRaises(ArithmeticError,f.import_data,bytes(489612),bytes(11309760))

    @skipUnless(all(os.environ.get(t) for t in TOOLS),"pinned compiler environment not supplied")
    def test_native(self):
        paths = tuple(Path(os.environ[t]) for t in TOOLS)
        model = np.zeros((v.N,m.P),dtype="<u4")
        model[0] = [v.encode(j%m.K,j*20+10) for j in range(m.P)]
        model[-1] = model[0,::-1]
        packed,_ = v.construct(model)
        layer,weights,curves = n.layer()
        with n.build(*paths,"lookup",len(packed)) as query,n.build(*paths,"stream",len(layer)) as step:
            self.assertEqual(f.invalid(query,step,packed,layer),dict(lookup=10,stream=16))
            rows = [(v.N-1,0),(0,47),(0,3),(4,46)]
            body = n.query(packed,b"".join(n.QUERY.pack(*r) for r in rows))
            status,out = query.direct(body,4*len(rows))
            self.assertEqual(status,0)
            self.assertEqual(out,b"".join(v.WORD.pack(model[r]) for r in rows))
            rng = np.random.default_rng(2145)
            events = rng.integers(0,5,(m.P,f.LENGTH),dtype=np.uint8)
            tickets = model[0].astype(np.int64)
            tickets[-1] = 0
            tickets[0] = v.encode(6,(1<<17)-1)
            events[0] = 4
            events[1] = 0
            expected,totals = f.reference(weights,curves,tickets,events)
            for k in (31,113,f.LENGTH):
                outcome,score,first = f.replay(step,layer,tickets,events,k)
                self.assertEqual(outcome,expected.tobytes())
                self.assertTrue(np.array_equal(score,totals))
                self.assertTrue(np.array_equal(first,np.where(expected.any(axis=1),expected.argmax(axis=1)+33,0)))
