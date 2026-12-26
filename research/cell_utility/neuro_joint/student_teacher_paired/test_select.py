from unittest import TestCase
from . import select as s


class Commitment(TestCase):
    def test_order(self):
        records=[dict(rows=s.d.ROWS,changed=j,ties=0) for j in range(s.d.BATCHES)]
        frozen=s.combine(records)
        self.assertEqual(frozen["total"],1572864)
        self.assertEqual(frozen["changed"],255*128)
        self.assertNotEqual(frozen["digest"],s.combine(records[::-1])["digest"])

    def test_role(self):
        n=s.d.np
        solo=n.full(48,-1,dtype=n.int8)
        data=n.arange(48,dtype=n.uint16)
        q=n.ones((48,96),dtype=s.d.l.F)
        values=n.zeros((48,7,96),dtype=n.int64)
        values[:,3]=1
        pairs=s.d.choose((q,q,values,solo),data,data[::-1])
        self.assertTrue((pairs[:,0]==3).all())
        self.assertTrue((pairs[:,1]==-1).all())
