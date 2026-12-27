import itertools,json,random,unittest
import numpy as np
from twins import info,select,orbit
from strict import certified,weak
from score import audited,sha,SEAL,HERE,bag,diff
class Checks(unittest.TestCase):
    def test_weak_promise(self):
        a,strong,other=weak()
        self.assertTrue(info(a)[0]['unique'])
        self.assertIsNone(certified(a))
        self.assertTrue(np.array_equal(certified(a,complete_orbit_contract=True),strong))
        orig=np.column_stack((a['W1'],a['b1']))
        def fun(w,x):return np.maximum(0,w[:,:2]@x+w[:,2]).sum()
        for w,i in [(strong,1),(other,0)]:
            self.assertEqual(np.flatnonzero((w!=orig).any(1)).tolist(),[i])
            for x in itertools.product(range(-3,4),repeat=2):
                self.assertEqual(fun(w,x),fun(w,x[::-1]))
        self.assertEqual([fun(w,[0,0]) for w in [strong,other]],[2,4])
    def test_duplicate(self):
        a,_,_=weak()
        a['W1'][1]=a['W1'][0];a['b1'][1]=a['b1'][0]
        self.assertEqual(info(a)[0]['ways'],2)
        self.assertIsNone(certified(a,complete_orbit_contract=True))
    def test_absent_orbit(self):
        a,_,_=weak()
        a['W1'][0]=[1,1]
        t=info(a)[0]
        self.assertEqual(t['keep'],1);self.assertIsNone(t['full'])
        self.assertIsNone(certified(a,complete_orbit_contract=True))
    def test_sign(self):
        a,_,_=weak();a['W2'][0,0]=-1
        self.assertIsNone(certified(a,complete_orbit_contract=True))
    def test_nonpermutation(self):
        a,_,_=weak();a['gens'][0,0,1]=.9
        with self.assertRaises(AssertionError):certified(a,complete_orbit_contract=True)
    def test_rescale(self):
        a,_,_=weak();a['W2'][0,1]=2
        c=certified(a,complete_orbit_contract=True)
        np.testing.assert_array_equal(c[1],[0,.5,.5])
    def test_orbit_nonabelian(self):
        self.assertEqual(len(orbit((2,3,4,5),[(1,2,0),(1,0,2)])),6)
    def test_dp_against_enumeration(self):
        rng=random.Random(55419)
        for _ in range(500):
            cap=rng.randint(1,5),rng.randint(1,5);items=[];idx=0
            for i in range(rng.randint(1,6)):
                z=rng.randint(1,5);d={}
                for s in (-1,1):
                    if rng.random()<.75:
                        d[s]=rng.randint(1,z),rng.randint(1,3),1<<idx;idx+=1
                items.append((z,d))
            best,full=select(items,*cap)
            for require,result in [(False,best),(True,full)]:
                opts=[]
                for c in itertools.product(*[[0,*d] for z,d in items]):
                    cost=tuple(sum(z for (z,d),s in zip(items,c) if s==j) for j in [1,-1])
                    if (require and cost!=cap) or any(a>b for a,b in zip(cost,cap)):continue
                    n=mask=0;w=1
                    for (z,d),s in zip(items,c):
                        if s:
                            n+=d[s][0];w*=d[s][1];mask|=d[s][2]
                    opts.append((n,w,mask))
                if not opts:self.assertIsNone(result);continue
                k=max(opts)[0];mult=mask=0
                for n,w,m in opts:
                    if n==k:mult+=w;mask|=m
                self.assertEqual((result.keep,result.count,result.mask),(k,mult,mask))
    def test_pin(self):
        with self.assertRaises(ValueError):audited(b'',sha(b'different'),{})
    def test_receipt(self):
        d=json.loads((HERE/'report.json').read_bytes())
        self.assertEqual(d['seal'],sha((HERE/'sealed.json').read_bytes()))
        self.assertEqual(d['seal'],SEAL)
        self.assertEqual(d['source'],sha((HERE/'score.py').read_bytes()))
        g=d['groups']['distinct']
        self.assertEqual((g['n'],g['damaged'],g['grades']['direct']['original_numbers']),(23,122,2))
        for arm in ['step64','direct']:
            self.assertEqual(g['grades'][arm]['ok'],23);self.assertEqual(g['grades'][arm]['bag'],23)
if __name__=='__main__':unittest.main()
