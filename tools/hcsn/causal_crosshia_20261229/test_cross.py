"""No receiving-repository bodies or labels required."""
import random
import unittest
from selection import select,HOLD,ARMS,load,HERE,similarity
from receiver import Receiver,train_data,INDEX,np
from screen import bound,Pattern,closest


class Cross(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.receiver=Receiver(None)

    def test_objects(self):
        groups=select()
        self.assertEqual(groups,load(HERE/'selection.json'))
        self.assertEqual(groups[HOLD]['untouched'],14)
        self.assertEqual(groups[HOLD]['files'],[])
        ids=[b for g in ARMS for p,b,n in groups[g]['files'] if n>65536]
        self.assertEqual(len(set(ids)),128)

    def test_bound(self):
        r=random.Random(12345)
        seq=[bytes(r.randrange(5) for _ in range(20+r.randrange(40))) for _ in range(30)]
        seq+=[b'\x01'*8,b'\x01'*50,seq[0][1:25],seq[0][:28],seq[2]*3]
        for f in seq:
            for g in seq:
                for threshold in (-1.,.2,.60,.80,.95):
                    self.assertGreaterEqual(bound(Pattern(f),Pattern(g),threshold),similarity(f,g))

    def test_nearest(self):
        r=random.Random(114)
        bank={str(k):Pattern([r.randrange(6) for _ in range(20+r.randrange(30))]) for k in range(40)}
        for _ in range(15):
            p=Pattern([r.randrange(6) for _ in range(55)])
            exact=max((similarity(p.keys,v.keys),k) for k,v in bank.items())
            got=closest(p,bank)
            self.assertEqual((got['score'],got['closest']),exact)

    def test_independent_resets(self):
        _,source=train_data()
        rows,x=source[0]
        m=self.receiver
        m.reset_repository()
        a,va=m.replay(rows,x)
        b,vb=m.replay(rows,x)
        self.assertEqual(a['receipt']['after'],b['receipt']['before'])
        self.assertEqual(a['receipt']['before'],m.identity['final'])
        np.testing.assert_array_equal(va[0][:,INDEX['endpoint']],vb[0][:,INDEX['endpoint']])
        m.reset_repository()
        c,vc=m.replay([[i+200,j,y] for i,j,y in rows],x)
        self.assertEqual(a,c)
        np.testing.assert_array_equal(va[0],vc[0])


if __name__=='__main__':
    unittest.main()
