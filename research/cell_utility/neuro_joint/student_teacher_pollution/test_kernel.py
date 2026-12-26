from unittest import TestCase

from . import kernel as k


class Limits(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.session=k.compiled()
        cls.fn,_=cls.session.__enter__()
        cls.policy=bytes([0]*k.K+[1]+[2]*k.K)*16+bytes([0]*(k.K+1)+[2]*k.K)

    @classmethod
    def tearDownClass(cls):
        cls.session.__exit__(None,None,None)

    def row(self,j):
        vals=[0]*(4*k.K+1)
        vals[2*k.K+j]=k.S
        return k.pack(vals)

    def test_known(self):
        bad=(self.row(-2*k.K),)*2
        good=(self.row(2*k.K),)*2
        for q in (0,1,k.D//3,k.D-1,k.D):
            high=k.run(self.fn,self.policy,good,False,q)
            low=k.run(self.fn,self.policy,bad,False,q)
            self.assertEqual(high[0],k.S)
            self.assertEqual(low[0],k.S*q//k.D)
        self.assertEqual(k.run(self.fn,self.policy,(bad[0],good[0]),False,1)[1][-k.K-1],1)

    def test_persistent(self):
        bad=(self.row(-2*k.K),)*2
        for q in (0,11,k.D//4,k.D):
            value,_=k.run(self.fn,self.policy,bad,True,q)
            expected=0
            for _ in range(63):
                expected=k.S+expected*q//k.D
            self.assertEqual(value,expected)
        self.assertEqual(k.run(self.fn,self.policy,(self.row(-23),)*2,True,0)[0],25*k.S)
        self.assertEqual(k.run(self.fn,self.policy,(self.row(0),)*2,True,0)[0],63*k.S)

    def test_bad(self):
        with self.assertRaises(ArithmeticError):
            k.run(self.fn,self.policy,(self.row(1),)*2,True,k.D+1)
        with self.assertRaises(ArithmeticError):
            k.run(self.fn,self.policy[:-1],(self.row(1),)*2,True,k.D)
        with self.assertRaises(ArithmeticError):
            k.pack([k.S]*(4*k.K+1))
