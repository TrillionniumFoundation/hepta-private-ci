import unittest
from prior import (HERE,sys,BASE_WORDS,certify,addition,np,F,tag,json,sha256,
                   baseline,retime,singleton)
sys.path.insert(0,str(HERE))
from capsule import verify,package,read,exact_l2,parent_unchanged,SIZE,MAGIC
from bp import propose
from joint import Game,Expanded,build,direct_bound,SMALL,WIDE,M
from tariffs import mean_tail,guaranteed,observed
from study import versions,METHODS,UNIT


class Refine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src=addition.source(True)['iid']
        cls.p=cls.src[0]
        old,plans,v,summary=build(cls.p)
        cls.tree=plans['chosen'][0][1]
        assert cls.tree!=old
        cls.d,_=propose(cls.p,cls.tree,'direct')

    def test_saved_l2(self):
        rng=np.random.default_rng(284)
        for k in range(5):
            x=BASE_WORDS+rng.normal(size=(4,49))*2**(-k)
            x[0,k]=np.nextafter(0.,1.)
            goal=sum((F(y)-F(z))**2 for y,z in zip(x.flat,BASE_WORDS.flat))
            self.assertEqual(goal,exact_l2(x))

    def test_packet_rejection(self):
        packet=package(self.p,self.tree,self.d)
        self.assertEqual(len(packet),1669)
        valid=sha256(packet).digest()
        bad=packet[:-1]+bytes([packet[-1]^1])
        with self.assertRaisesRegex(ValueError,'content'):
            read(self.p,self.tree,bad,valid)
        for payload in (packet[:-1],b'X'+packet[1:]):
            with self.assertRaisesRegex(ValueError,'binding'):
                read(self.p,self.tree,payload,sha256(payload).digest())
        with self.assertRaisesRegex(ValueError,'binding'):
            read(self.src[1],self.tree,packet,valid)
        with self.assertRaisesRegex(ValueError,'binding'):
            read(self.p,baseline(self.p)[0],packet,valid)
        for val,reason in ((float('nan'),'nonfinite'),(1.e6,'radius')):
            modified=packet[:-SIZE]+np.full(196,val,dtype='<f8').tobytes()
            with self.assertRaisesRegex(ValueError,reason):
                read(self.p,self.tree,modified,sha256(modified).digest())
        parent_unchanged()

    def test_reload_same(self):
        for method in ('direct','fixed','carry','first'):
            d,receipt=propose(self.p,self.tree,method)
            self.assertLessEqual(receipt.get('calls',0),2048)
            full,gz=certify(self.p,self.tree,d)
            light,raw=verify(self.p,self.tree,d)
            self.assertTrue(full and light)
            for key in ('l2','nodes','gap','words'):
                self.assertEqual(gz[key],raw[key])
        parent_unchanged()

    def test_old_exact(self):
        # Wider post-hoc ledger must agree with the prior exact kernel when B=E6.
        tested=0
        for p in self.src:
            old=baseline(p)[0]
            if retime(p,old)!=old or len(old)==1:
                continue
            g=Game(p,old)
            h=Expanded(g,True)
            a,lo,hi,_=h.solve(h.box)
            plan=h.mixture(a,M)
            self.assertEqual(lo,direct_bound(g,old,plan,SMALL))
            self.assertLessEqual(direct_bound(g,old,plan,WIDE),lo)
            tested+=1
        self.assertGreater(tested,3)

    def test_new_fee_critical(self):
        rejects=changed=0
        for p in self.src:
            _,_,v,o=build(p)
            self.assertEqual(v['chosen'],max(v.values()))
            self.assertGreaterEqual(v['wide'],F(o['wide_vs_B']))
            rejects+=int(v['small']<0)
            changed+=int(v['wide']>F(o['wide_vs_B']))
        self.assertGreater(min(rejects,changed),0)

    def test_tariffs(self):
        # With constant costs the 1.25x marginal penalty in J is exact.
        same=[(np.array([1.,0.,1.,1.,0.]),{-1.:1.})]*10
        test=observed([10**9]*10,same,0.)
        ref=guaranteed([10**9]*10,[F(124,100)]*10)
        self.assertAlmostEqual(test['inside'],1.24/1.25)
        self.assertAlmostEqual(ref['inside'],test['inside'])
        self.assertEqual(mean_tail([9,8]+[0]*28)[1],F(26,3))
        # One costly aborted run in 100 schedules shifts the 5% tail,
        # even though this schedule itself produced zero gain.
        fees=[10**9]+[1000]*99
        g=guaranteed(fees,[F(0)]+[F(1,10)]*99)
        self.assertLess(g['inside'],g['outside'])
        self.assertGreaterEqual(g['inside'],g['crude'])
        self.assertLess(g['inside'],2.)

    def test_previous_failures(self):
        failures=json.loads((HERE/'failure.json').read_text())
        self.assertEqual([t['index'] for t in failures],[333,371])
        for row in failures:
            f=row['logs']
            old=f['fixed']['training']
            self.assertEqual(old['stages'][-1]['denied'],513)
            self.assertLess(old['calls'],2048)
            self.assertLess(f['first']['training']['calls'],old['calls'])
            self.assertTrue(f['carry']['ok'] and f['first']['ok'])
        for panel in json.loads((HERE/'recovery.json').read_text()).values():
            for m in ('carry','first'):
                self.assertEqual(panel[m]['passed'],panel['targets'])

    def test_pins(self):
        if not (HERE/'pricing.json').is_file():
            self.skipTest('pending confirmation')
        def load(k):
            return json.loads((HERE/(k+'.json')).read_text())
        self.assertEqual(versions(),load('frozen'))
        self.assertEqual(load('plans')['environment'],tag(load('frozen')))
        self.assertEqual(load('results')['plan'],tag(load('plans')))
        self.assertEqual(load('pricing')['results'],tag(load('results')))
        for n,ledger in load('pricing')['pricing'].items():
            self.assertEqual(ledger['meter'],tag(load('meter_'+n)))
            for m in METHODS:
                e=ledger['rates'][m]
                self.assertLessEqual(e['bound']['inside'],e['observed']['inside']+1e-9)
                self.assertLessEqual(e['bound']['inside'],e['bound']['outside'])
        for f in HERE.iterdir():
            if f.is_file():
                self.assertLess(f.stat().st_size,85000)


if __name__=='__main__':
    unittest.main()
