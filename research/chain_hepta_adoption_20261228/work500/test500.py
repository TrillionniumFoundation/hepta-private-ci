"""Compare separable optimizer to independent exhaustive enumeration on small inputs."""
from fractions import Fraction as Q
from itertools import product
from pathlib import Path
import runpy
import unittest
P=Path(__file__).resolve().parent
v=runpy.run_path(str(P/'verify500.py'))
x=v['x']

def manual(data,plan,ps):
    pay=0
    read=Q(68)
    for row,action,p in zip(data,plan,ps):
        c=row.c;d=row.d;w=row.raw+42
        if action=='X':
            pay+=2*(c+d+148)
            read+=70+42+p*d+(1-p)*c
        else:
            pay+=2*((d if action=='D' else c)+74)
            read+=35+42+(d+(1-p)*w if action=='D' else c)
    return pay,read

def brute(data,ps):
    return {''.join(a):manual(data,a,ps) for a in product('CDX',repeat=len(data))}
def nondominated(points):
    return {(a,b) for a,b in points if not any(c<=a and d<=b and (c,d)!=(a,b) for c,d in points)}
class Tests(unittest.TestCase):
    def setUp(self):
        data,_=v['evidence']()
        self.data=[data[i] for i in (0,8,13,24)]
    def test_all_known(self):
        for mask in product((0,1),repeat=4):
            entries=brute(self.data,mask)
            points=x['deterministic_pareto'](self.data,mask)
            self.assertEqual(nondominated(set(entries.values())),{(e['publish'],e['reader']) for e in points})
            for r in (0,1,3,11,100):
                for ok in (True,False):
                    reach=[a+r*b for plan,(a,b) in entries.items() if ok or all(
                        m or k!='D' for m,k in zip(mask,plan))]
                    got=x['choose'](self.data,mask,r,True,ok)
                    self.assertEqual(min(reach),got['publish']+r*got['reader'])
    def test_affine(self):
        for ps in [(Q(1,2),)*4,(Q(1,3),Q(4,5),Q(3,10),Q(1,11))]:
            entries=brute(self.data,ps)
            trace=x['population_switches'](self.data,ps)
            for i,segment in enumerate(trace):
                start=segment['from_r']
                stop=trace[i+1]['from_r'] if i+1<len(trace) else start+100000
                for r in (start,stop,(start+stop)/2):
                    self.assertEqual(min(a+r*b for a,b in entries.values()),segment['publish']+r*segment['reader'])
            self.assertEqual(trace[-1]['reader'],min(b for a,b in entries.values()))
    def test_intercepts(self):
        for part in self.data:
            for r in (1,3,17,109,None):
                for p in (Q(i,20) for i in range(21)):
                    lines=x['lines'](part,p,True); cuts=x['warm_thresholds'](part,r)
                    c,d,t=[x['weight'](lines[k],r)[0] for k in 'CDX']
                    self.assertEqual(d<c,p>cuts['d_after_c'])
                    self.assertEqual(t<min(c,d),cuts['x_after_c']<p<cuts['x_before_d'])
    def test_equal_hit_counts(self):
        data,_=v['evidence']()
        warm=v['cases'](data)
        self.assertEqual(warm['twenty_full']['only_delta'],93847)
        self.assertEqual(warm['nineteen_full_and_tail']['only_delta'],95895)
        self.assertEqual(warm['low_eight_full']['held_bytes'],warm['high_eight']['held_bytes'])
        self.assertEqual(warm['low_eight_full']['min_reader']['reader']-warm['high_eight']['min_reader']['reader'],11447)
    def test_observed_tie_break(self):
        t=x['parse']([[4096,3900,3900,2000,2000]])[0]
        self.assertEqual((t.c_id,t.d_id),(1,3))
        self.assertEqual(x['choose']([t],[1])['reader'],2145)
    def test_extremal_counts(self):
        # Each test law is a mixture of two uniform subsets of sizes i and j.
        # Enumerate all count supports and check both sharp inequalities.
        for m in [Q(i,4) for i in range(97)]:
            possible=[]
            for i,j in product(range(25),repeat=2):
                if i<=m<=j and i<j:
                    a=(j-m)/(j-i)
                    possible.append(a*(i<=4)+(1-a)*(j<=4))
            self.assertEqual((min(possible),max(possible)),v['dependence'](1-m/24))
        self.assertEqual(v['dependence'](Q(95,96))[0],Q(95,100))
    def test_tails(self):
        p=Q(914115,10**6)
        self.assertTrue(v['probability'](p)>Q(95,100)>v['probability'](p-Q(1,10**6)))
if __name__=='__main__':unittest.main()
