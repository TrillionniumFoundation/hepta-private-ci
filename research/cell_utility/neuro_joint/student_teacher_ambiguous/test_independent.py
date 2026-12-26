from unittest import TestCase

from . import independent as a


class Exact(TestCase):
    def test_sum(self):
        row=[0]*(2*a.R+1)
        row[0]=row[-1]=a.T//2
        totals=[row]*4
        tails=a.read(totals)
        worst,values=a.full_precision(totals,tails,(a.TWICE,0,0,0),a.D//2)
        self.assertTrue(worst[0]<=a.G*15//16<=worst[1])
        for early,repeat,late in values:
            self.assertEqual(early,[0,0])
            self.assertEqual(repeat,[a.G,a.G])
            self.assertTrue(late[0]<=a.G*3//4<=late[1])

    def test_second_needed(self):
        row=[0]*(2*a.R+1)
        row[a.R]=row[-1]=a.T//2
        totals=[row]*4
        worst,values=a.full_precision(totals,a.read(totals),(a.WINDOW,1,-1,2),a.D//2)
        self.assertTrue(worst[0]<=a.G*15//16<=worst[1])
        for early,repeat,late in values:
            self.assertTrue(early[0]<=a.G//2<=early[1])
            self.assertTrue(repeat[0]<=a.G//2<=repeat[1])
            self.assertTrue(late[0]<=a.G//4<=late[1])
