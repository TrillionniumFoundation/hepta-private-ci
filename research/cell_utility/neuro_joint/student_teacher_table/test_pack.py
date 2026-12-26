from unittest import TestCase

from . import pack as v

np,m,k = v.np,v.m,v.k


class Packing(TestCase):
    def test_all(self):
        matrix = np.zeros((6,m.P),dtype="<u4")
        matrix[1,:] = v.encode(6,131071)
        matrix[2,:] = [v.encode(i%m.K,14+i) for i in range(m.P)]
        matrix[3,:] = matrix[2]
        matrix[4,:] = matrix[2,::-1]
        data,info = v.construct(matrix)
        self.assertEqual(info["max_runs"],48)
        self.assertEqual(info["unique"],4)
        for j,row in enumerate(matrix):
            for t,expected in enumerate(row):
                self.assertEqual(v.decode(data,j,t,len(matrix)),expected)
        self.assertRaises(ArithmeticError,v.decode,data,6,0,6)
        self.assertRaises(ArithmeticError,v.decode,data,0,48,6)
        self.assertRaises(ArithmeticError,v.decode,b"\xff"*4+data[4:],0,0,6)
        self.assertRaises(ArithmeticError,v.encode,7,1)
        self.assertRaises(ArithmeticError,v.encode,2,131072)

    def test_same_output(self):
        rng = np.random.default_rng(127)
        model = rng.random((48,96)).astype(k.F)
        answers = rng.integers(0,v.b.l.SHORT*v.g.a.VALUES,size=(21,96),dtype=np.uint32)
        table = v.b.Curves(None,[np.arange(v.N)%21]*m.K,[np.arange(21)+7000]*m.K,
                           [np.roll(answers,j,axis=0) for j in range(m.K)])
        for word in (0,53,600,43001,v.N-1):
            h = v.b.q.c.unpack(word.to_bytes(2,"little"))
            prices,_,arms,_ = v.i.compute([h]*48,table,np.arange(48),model)
            self.assertEqual(v.row(word,model,table),
                             [v.encode(int(arm),int(prices[j,arm])) for j,arm in enumerate(arms)])
