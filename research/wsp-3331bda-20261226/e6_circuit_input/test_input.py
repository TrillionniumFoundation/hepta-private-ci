"""Focused independent checks of exact arithmetic, attribution and scores."""
import unittest
from study_input import *
from exact import blocks,dyadic,D
import real_front as cont
from guard import Lifted
from envelope import contract


def doc(name):return json.loads((HERE_I/(name+'.json')).read_bytes())


def centers(net,x,pair):
    # Independent scalar.cpp reconstruction using arbitrary-size integers.
    unit=1<<54
    w=np.rint(joined(net)*unit).astype(np.int64).astype(object)
    a=np.rint(x*unit).astype(np.int64).astype(object)
    i,j=pair
    h=w@a.T//unit+((w[:,i]-w[:,j])[:,None]*(a[:,j]-a[:,i]))//unit
    step=(a[:,KEY].T*MUL[:,None])//32
    return h,step


class TestInput(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg=make_parent(0)[0]
        cls.p7=choose(cls.cfg,7)
        cls.p8=choose(cls.cfg,8)

    def test_seals(self):
        self.assertEqual(canonical(manifest()),canonical(doc('seal')))
        self.assertEqual(canonical(cont.make_manifest()),canonical(doc('real_seal')))
        pins=doc('diagnostics')
        self.assertEqual({pins[k]['basis']for k in NAMES},{doc('proof')['basis']})
        self.assertEqual(len({pins[k]['source']for k in NAMES}),7)

    def test_bins(self):
        rng=np.random.default_rng(202)
        for n in (2,11,88,211):
            a=rng.integers(-1,2,(n,2))
            got={tuple(sorted((i,j)))for l,r in blocks(a)for i,j in zip(l,r,strict=True)}
            ii,jj=np.where(np.triu((a[:,None,:]==a).all(-1),1))
            self.assertEqual(got,set(zip(ii,jj,strict=True)))
        for i,j in itertools.product(range(-36,37),repeat=2):
            if abs(i-j)<=7:self.assertTrue(any((i+k)//16==(j+k)//16 for k in (0,8)))

    def test_panel(self):
        for panel,x,meta in (self.p7,self.p8):
            np.testing.assert_array_equal(x[:,5],2*x[:,6])
            self.assertEqual(np.count_nonzero(x[:,4]*x[:,5]),0)
            D=x[:,15:36:4]
            self.assertEqual(D.shape[1],6)
            for i,j in itertools.combinations(range(6),2):
                self.assertEqual(sum(D[:,i]!=D[:,j]),4)
            self.assertEqual(sha256(canonical(panel)).hexdigest(),meta['digest'])
        X=self.p8[1]
        self.assertEqual(tuple(np.count_nonzero(X[:,4:6],axis=0)),(4,4))

    def test_truth_in_energy_contract(self):
        # Inclusion of actual binary64 measurement, before adding +/-1 code.
        for i in range(7):
            model=make_parent(i)[0]
            for mode in SCHEMA:
                raw,taps,p,_=variant(model,i,mode)
                for q,x,_ in ([self.p7,self.p8]if mode=='swap'else[self.p8]):
                    h,_=centers(raw['network'],x,p.bridge)
                    add=np.rint(x[:,p.col]*2.**54).astype(np.int64).astype(object)*p.numerator//32
                    h[p.row]+=add
                    z=(h**2).sum(0)
                    codes=encode(emit(model,q,x,taps)[-1],36).astype(object)
                    self.assertLess(max(abs(z-codes*(1<<72))),1<<72)

    def test_unpruned(self):
        # Direct enumeration within the claimed true bridge; decline every
        # other grid correction without using sorted quadratic anchors.
        q,x,_=self.p8
        for mode in ('base','joint','broken','lag'):
            raw,taps,p,_=variant(self.cfg,0,mode)
            h,step=centers(raw['network'],x,p.bridge)
            z=(h**2).sum(0)
            obs=record(emit(self.cfg,q,x,taps)[-1],0,36)[0]
            scale=1<<72
            y=obs.code.astype(object)*scale
            fits0=lambda u:np.count_nonzero((abs(u-y)>3*scale)&obs.kept,axis=-1)<=1
            answer=[Patch(p.bridge,0,0,0)]if fits0(z)else[]
            for j,row in enumerate(h):
                kept=np.flatnonzero(fits0(z-row**2+(row+step)**2))
                answer.extend(Patch(p.bridge,j,*WORDS[k])for k in kept)
            self.assertEqual(answer,[p])

    def test_scores(self):
        original=doc('scores')
        scores={k:original[k]for k in NAMES}
        self.assertEqual(aggregate(doc('diagnostics'),scores),doc('summary'))
        for v in [scores,doc('real_scores')]:
            for s in v.values():
                for a in s.values():
                    self.assertAlmostEqual(a['J'],a['mean']-.25*a['CVaR95']-.01*a['calls'])
                    self.assertAlmostEqual(a['mean'],2*a['correct']+a['fail']-1-a['fee'])
        for s in scores.values():
            for mode in SCHEMA:self.assertEqual(s[mode+'/combined']['plans'],0)
            for mode in ('double','offgrid'):self.assertEqual(s[mode+'/raw'],s[mode+'/combined'])
        for t in doc('real_scores').values():
            self.assertEqual(t['early128/24/ridge']['plans'],0)

    def test_collisions(self):
        rows=doc('floor')
        self.assertEqual(len(rows),17)
        logs=doc('diagnostics')
        q,x,_=self.p8
        for trial,v in rows.items():
            name,mode=trial.split('/')
            i=NAMES.index(name)
            cfg=make_parent(i)[0]
            faulty,slots,ans,clean=variant(cfg,i,mode)
            p,j,col,m=v['alternate']
            alt=Patch(tuple(p),j,col,m)
            self.assertNotEqual(alt,ans)
            trial=reload_cfg(dict(faulty,network=apply(faulty['network'],alt)))
            for choice in (cfg,trial):
                expected=encode(emit(choice,q,x,slots)[-1],20)
                self.assertLessEqual(np.count_nonzero((abs(expected-v['record'])>1)&v['kept']),1)
            self.assertEqual(logs[name]['modes'][mode]['20']['uniform'],2)
            self.assertFalse(v['output_screen'])

    def test_dual(self):
        # Coefficient envelope must retain a synthetic feasible row.
        rng=np.random.default_rng(5044)
        h=rng.normal(0,.04,(50,49))
        truth=rng.uniform(-1,1,49)
        perturb=rng.uniform(-1.e-5,1.e-5,(50,48))
        y=h@truth+perturb@truth[:48]
        bound,r=contract(h,y,np.full(50,1.e-9),abs(perturb))
        self.assertTrue(np.all(abs(truth)<=bound))
        self.assertTrue(np.all(abs(y-h@truth)<=r))
        self.assertIsNone(contract(h,y+3.,np.full(50,1.e-9),abs(perturb)))

    def test_ranks(self):
        cfg=self.cfg
        for n in (87,88):
            q=cont.panel(cont.ASEED,n)
            h,x=cont.columns(cfg,q)
            if n==88:h=cont.actual(x)
            cert=cont.certificate(h)
            self.assertTrue(cert['full'])
            self.assertEqual(cert['triples'],n*(n-1)*(n-2)//6)
        for name in ('guard','envelope'):
            for row in doc(name).values():self.assertEqual(row['36']['worlds'],96)


if __name__=='__main__':unittest.main(verbosity=2)
