import unittest
from fractions import Fraction as F
from itertools import product
from ..direct_queue.replay import calendar,ZERO
from ..direct_queue.test_queue import mock
from .sweep import HOUR,partition,clocks
from .metrics import describe,merge


def reference(times,tasks,d,prior,keyed):
    posted,path,arrivals = [],[],[]
    for j,(r,k,t,ends) in enumerate(times):
        seen = sorted((end,idx,key,trial,teacher) for end,idx,key,trial,teacher in posted if end+d<=r)
        for _,idx,key,trial,teacher in seen:
            if any(v[1]==idx for v in arrivals):
                continue
            z = tasks[key][teacher][trial]["reward_info"]["reward"]
            arrivals.append((j,idx,z))
        rates = []
        for i in range(3):
            m,s = (2,F(1)) if prior is None else (1,prior[i])
            for _,_,key,trial,teacher in seen:
                if teacher==i:
                    w = 2 if keyed and key==k else 1
                    m += w
                    s += w*tasks[key][teacher][trial]["reward_info"]["reward"]
            rates.append(s/m)
        leader = rates.index(max(rates))
        path.append(leader)
        posted.append((ends[leader],j,k,t,leader))
    return tuple(path),tuple(arrivals)


class Delays(unittest.TestCase):
    def test_real_grid(self):
        for vals in product((0,1),repeat=4):
            data = mock([(0,1),(1,1),(2,2),(3601,3602)],vals)
            dates = calendar(data,ZERO)
            for keyed in (False,True):
                for prior in (None,(F(1,4),F(1,3),F(1,2))):
                    pieces,points = partition(data,dates,prior,keyed)
                    self.assertIn(0,points)
                    self.assertEqual(pieces[0][0],0)
                    for p in points|{HOUR}:
                        for d in (F(p),p-F(1,2),p+F(1,2)):
                            if d<0 or d>HOUR:
                                continue
                            expected = reference(clocks(dates),data,d,prior,keyed)
                            actual = next(row[1:] for row in pieces if row[0]>=d)
                            self.assertEqual(actual,expected)

    def test_multiple_keys(self):
        tasks = mock([(0,4),(1,3),(3,6),(9,10)],(1,0,1,0))
        tasks["b"] = mock([(0,0),(2,4),(4,6),(11,12)],(0,0,0,1))["a"]
        tasks["b"][1][0]["end_time"] = tasks["b"][1][2]["end_time"]
        dates = calendar(tasks,ZERO)
        for keyed in (True,False):
            pieces,points = partition(tasks,dates,None,keyed)
            for p in points|{HOUR}:
                actual = next(row[1:] for row in pieces if row[0]>=p)
                self.assertEqual(reference(clocks(dates),tasks,F(p),None,keyed),actual)

    def test_combination(self):
        x = [(0,(0,),{"solved":1}),(3,(0,),{"solved":1}),(HOUR,(1,),{"solved":0})]
        y = [(1,(0,),{"solved":0}),(HOUR,(0,),{"solved":0})]
        rows = merge([x,y])
        self.assertEqual([v[0] for v in rows],[0,1,3,HOUR])
        info = describe(rows,{"constant":{"solved":0}})
        self.assertEqual(info["first_change_after"],3)
        self.assertEqual(info["fields"]["solved"]["benchmarks"]["constant"]["win_us"],3)


if __name__=="__main__":
    unittest.main()
