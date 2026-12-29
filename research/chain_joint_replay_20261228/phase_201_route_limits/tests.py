from pathlib import Path
import sys,itertools,unittest,random
sys.path.insert(0,str(Path(__file__).resolve().parent))
from strong import *
from route201 import enumerate_costs
class Test(unittest.TestCase):
    def test_cloud(self):
        self.assertEqual(verify_cloud(),obj('colab.json')['digest'])
    def test_historical(self):self.assertEqual(pack(run()),raw('extra.json'))
    def test_choices(self):
        a=obj('sample.json')['first']
        for k in ['row','file']:
            p=summarize(a,k,3,[2,4]);q=summarize(a,k,3,[1,2,4])
            self.assertEqual(p['ceilings'],q['ceilings'])
    def test_inputs(self):
        for a in [[(1,2)],[(0,0)],[(1,-1)],[(2,True)],[(1,0.0)]]:
            self.assertRaises(ValueError,exact,a,1)
        self.assertRaises(ValueError,exact,[],-1)
    def test_zero(self):
        self.assertEqual(exact([],0),[0])
        self.assertEqual(exact([(3,2)],1),[0,0,0,0])
    def test_admission(self):
        x=obj('sample.json')
        x['latest_independent_streams_observed']=1
        self.assertRaises(ValueError,calculate,x)
    def test_selection(self):
        rng=random.Random(410201)
        for j in range(64):
            a=[]
            for _ in range(1+j%10):
                n=rng.randint(1,13);a.append((n,rng.randint(0,n)))
            v=states(a)
            for r in range(3):
                self.assertEqual(exact(a,r),v[r])
                self.assertEqual(enumerate_costs(a,r),v[r])
                self.assertEqual(exact(a[::-1],r),v[r])
    def test_ties(self):
        a=[(1,1),(2,2),(3,2),(4,2)]
        self.assertEqual(exact(a,2)[-1],3)
    def test_prior(self):
        x=obj('result.json')['profiles']
        for k,v in [('last_file',438),('last_crate',436),('pair_file',126),('experts_file',128)]:
            self.assertEqual(x[k]['ceilings'][0]['correct'],v)
if __name__=='__main__':unittest.main()
