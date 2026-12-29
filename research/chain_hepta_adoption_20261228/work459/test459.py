"""Small exact arithmetic tests. No scoring receipts or scientific code are loaded."""
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import runpy
import unittest

V=runpy.run_path(str(Path(__file__).with_name('verify459.py')))

def intersection_tv(d):
    # Minimize TV along d.w=0 by enumerating simplex boundaries and breakpoints.
    possibilities=[]
    for i in range(3):
        j,k=(i+1)%3,(i+2)%3
        if d[j]==d[k]:
            continue
        for a in (F(),F(1,3),F(1)):
            b=(-a*d[i]-(1-a)*d[k])/(d[j]-d[k])
            c=1-a-b
            if min(a,b,c)>=0:
                possibilities.append(sum(abs(t-F(1,3)) for t in (a,b,c))/2)
    if len(set(d))==1:
        return F(0) if d[0]==0 else None
    return min(possibilities,default=None)

class TestArithmetic(unittest.TestCase):
    def test_radius(self):
        for d in product(range(-5,6),repeat=3):
            self.assertEqual(V['radius'](d),intersection_tv(d),d)
    def test_centres(self):
        rows=[[i,100000,'0'*64,100,100+j] for i,j in enumerate([32769,32770,32771,32772])]
        self.assertEqual([V['segment_geometry'](r) for r in rows],
                         [(0,100,32869),(1,100,32869),(2,101,32870),(3,101,32870)])
    def test_same_book_ties(self):
        a=[]
        for rate in (3,3,10,10):
            a.append({'milli':rate,'validation':list(zip(V['STEPS'],[3,2,1,1,2]))})
        self.assertEqual(V['choose_step'](a[0]['validation']),(200,1))
        self.assertEqual(V['choose_rates'](a),(0,1))
        a[2]['validation'][-1]=(400,.75)
        self.assertEqual(V['choose_rates'](a),(2,1))
    def test_counts(self):
        x=V['denominators']()
        self.assertEqual(x['training_65B_positions'],103557)
        self.assertEqual(x['train_target_visits_per_arm'],204800)
        self.assertEqual(x['validation_each'],dict(targets=26149,blocks=410,batches=53,tail_targets=[31,6]))
        self.assertEqual(x['test_each'],dict(targets=23638,blocks=370,batches=48,tail_targets=[33,53]))
        self.assertEqual((x['paired_batches_per_comparison'],x['saved_sums']),(192,960))
    def test_pair_deletes(self):
        samples={j:V['per_book']([[512]*64,[512]*63+[512*(1+j)],[0]*64,[0]*64,[1]*64]) for j in (1,2,3)}
        c=V['pair'](samples,1,0)
        self.assertEqual(c['mean'],F(2,64))
        self.assertEqual(c['drop_book_means_in_id_order'],[F(5,128),F(4,128),F(3,128)])
        self.assertEqual(c['drop_one_batch_per_book_bounds'],[F(0),F(2,63)])
        self.assertEqual(c['batch_signs'],dict(positive=3,negative=0,zero=189))
        self.assertFalse(c['zero_reachable'])
    def test_incomplete(self):
        d=dict(V['PIN'],stage='fit-1',runs=[{}],books=[],schema='P458-v1')
        r=V['audit'](d,[[12],[1342],[84]],{})
        self.assertFalse(r['complete_comparison'])
        self.assertEqual((r['observed_runs'],r['observed_books']),(1,0))

if __name__=='__main__':
    unittest.main()
