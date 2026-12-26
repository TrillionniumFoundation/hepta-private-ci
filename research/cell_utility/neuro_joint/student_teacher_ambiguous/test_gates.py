from unittest import TestCase
from . import gates as a


class Table(TestCase):
    def test_discrete(self):
        row=[0]*a.N
        row[0]=a.S//4
        row[-1]=a.S*3//4
        col=a.column(a.suffix(row))
        outcomes=a.rates(row,col)
        self.assertEqual(outcomes[0],a.S)
        self.assertEqual(outcomes[1],a.S*15//16)
        self.assertEqual(outcomes[2*a.R],a.S*15//16)
        self.assertEqual(outcomes[2*a.R+1],a.S*9//16)
        self.assertEqual(outcomes[-1],a.S*9//16)
        worst=a.adverse([col,col],a.D)
        self.assertEqual(a.rates(row,worst)[-1],a.S*3//4)
        self.assertEqual(worst[-1],0)

    def test_interval(self):
        row=[0]*a.N
        row[a.R-3]=row[a.R+3]=a.S//2
        col=a.column(a.suffix(row))
        cum=a.partial(row,col,0)
        self.assertEqual(cum[a.R],a.S*a.S//4)
        self.assertEqual(cum[-1],3*a.S*a.S//4)
        self.assertTrue(a.limit(a.Gate(a.WINDOW),14))
        self.assertFalse(a.limit(a.Gate(a.TWICE),15))
        self.assertTrue(a.limit(a.Gate(a.ONCE),15))
        self.assertFalse(a.limit(a.Gate(a.ONCE),16))

    def test_wait(self):
        installed=a.Gate(a.WINDOW,0,-1,2)
        a1=a.immediate(installed)
        table={installed:((7,8),[a.Flow((2,3),(4,5),(6,7))]),a1:((8,9),[a.Flow((4,5),(0,0),(0,0))])}
        risk,results=a.replay_rate(a.delay(installed),table,a.D//100)
        self.assertEqual(results,[a.Flow((2,3),(4,5),(1,3))])
        self.assertEqual(risk,(8,9))
