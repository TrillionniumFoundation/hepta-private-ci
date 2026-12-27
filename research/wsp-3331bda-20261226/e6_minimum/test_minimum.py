import unittest
from core import *
from search import solve_hidden
from certify_lower import verify_states,omitted,STATES,rays,tasks
from upper import public_witness
from runpy import run_path
_local=run_path(str(HERE/"replay.py"))
bracket,B=_local["bracket"],_local["B"]
from fresh import sign_screen


class Minimum(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p,cls.t,cls.c=get()
        cls.facts=json.loads((HERE/'upper.json').read_bytes())
        cls.slots=[i*86+j for i,j in cls.facts['receipt']['locations']]

    def test_exact_receipt(self):
        x,*_=solve_hidden(self.c,self.slots,self.facts['delta'])
        result=public_witness(self.p,self.t,x)
        self.assertEqual(result,self.facts['receipt'])
        self.assertEqual(result['nodes'],30)
        self.assertEqual(result['words'],202)
        self.assertGreaterEqual(result['gap'],LIMIT)
        self.assertLess(F(result['cost']),F(25,64))

    def test_unedited_decisions_fail(self):
        self.assertNotEqual(present(self.p),self.t)
        lower,m=sign_screen(self.p,self.t)
        self.assertGreater(lower,F(25,64))
        self.assertEqual([j for j,w in m],[3,8])

    def test_drop_one(self):
        x,*_=solve_hidden(self.c,self.slots,self.facts['delta'])
        for j in self.slots:
            y=x.copy()
            y[j+196]=0.
            self.assertIsNone(public_witness(self.p,self.t,y))

    def test_analytic_action_jacobian(self):
        c=self.c
        coeff=self.facts['receipt']['locations']
        x,*_=solve_hidden(c,self.slots,self.facts['delta'])
        pos=ids(coeff)
        v=np.random.default_rng(9032).normal(size=len(pos))
        eps=1.e-7
        a=x.copy();a[pos]+=v*eps
        b=x.copy();b[pos]-=v*eps
        change=(forward(c,a)[0]-forward(c,b)[0])/(2*eps)
        self.assertLess(np.max(abs(change-derivative(c,x,np.asarray(coeff))[1]@v)),1.e-7)

    def test_stored_proof(self):
        ref=json.loads((HERE/'lower.json').read_bytes())
        self.assertEqual(ref['excluded_through'],5)
        verify_states(self.p,self.t,self.c)
        for key,far in [('small',False),('large',True)]:
            r=ref['branches'][key]
            mats,rows,stats=tasks(self.c,far)
            self.assertEqual(stats['ceilings'],r['ceilings'])
            self.assertEqual(len(rows),4*48+16)
            self.assertLess(max(stats['ceilings']),-1.e-4)
            self.assertEqual(sum(v['neurons'] for v in r['cost'].values()),len(rows))

    def test_equivalence_of_completion(self):
        c=self.c
        rng=np.random.default_rng(903)
        for far in (True,False):
            mult,rhs,caps=rays(far)
            for _ in range(32):
                hidden=np.zeros_like(H)
                hidden.flat[rng.choice(hidden.size,5,replace=False)]=rng.uniform(-.15,.15,5)
                readout=rng.uniform(-.02,.02,O.shape)
                x=np.r_[readout.ravel(),hidden.ravel()]
                h=forward(c,x)[2][STATES]
                V=mult.T@h
                original=2*((V*(O+readout)).sum()-rhs)+R**2-x@x
                expanded=(2*O*V+V**2).sum()-((V-readout)**2).sum()+R**2-rhs*2-(hidden**2).sum()
                self.assertAlmostEqual(original,expanded,places=12)

    def test_omitted_feature_bound(self):
        rng=np.random.default_rng(3935)
        X=self.c.features[STATES]
        Z=self.c.pre[STATES]
        for far in (True,False):
            y,*_=rays(far)
            for k in range(1,6):
                limit=omitted(X,Z,y,k)
                for _ in range(16):
                    u=np.zeros(86)
                    u[rng.choice(86,k,replace=False)]=rng.normal(size=k)
                    u*=R/np.linalg.norm(u)
                    slopes=1-np.tanh(Z+(X@u)[:,None])**2
                    computed=np.einsum('sq,si,sj->iqj',y,slopes,X)
                    self.assertLess(np.max((computed**2).sum(1)-limit),1.e-12)

    def test_gross_tanh_table(self):
        from decimal import Decimal,localcontext
        with localcontext() as active:
            active.prec=100
            for k in (0,1,9,1023,1769,8192,14000,16384):
                lo,hi=bracket(k)
                ratio=(Decimal(k)/512).exp()
                value=(ratio-1)/(ratio+1)
                self.assertTrue(Decimal(lo)/B<=value<=Decimal(hi)/B)


    def test_all_source_receipts(self):
        for name in ('audit','extra','first','fresh','localize','lower','rehearsal','relax','replay','upper'):
            result=json.loads((HERE/(name+'.json')).read_bytes())
            for f,h in result['source'].items():
                self.assertEqual(digest(HERE/f),h)
        self.assertEqual(json.loads((HERE/'fresh.json').read_bytes())['source'],
                         json.loads((HERE/'frozen.json').read_bytes()))

    def test_weaker_tasks_and_failure_paths(self):
        data=json.loads((HERE/'localize.json').read_bytes())
        rr=json.loads((HERE/'relax.json').read_bytes())['result']
        for key,start in [('627',2),('10',1)]:
            for task,minimum in [('sign',start),('submit',start+1),('except_repair3',start+1)]:
                if task!='except_repair3':
                    cert=rr[key]['proofs'][task]
                    self.assertEqual(cert['excluded'],minimum-1)
                    self.assertLess(cert['audit']['ceiling'],-1e-4)
                for method in ('direct','sqp'):
                    r=data[key][task][method]
                    self.assertEqual(r['model_words'],minimum)
                    self.assertTrue(r['passed_subset'])
                    self.assertFalse(r['full'])
                    if task=='except_repair3':
                        self.assertEqual([v[:3] for v in r['lost']],[[3,3,5]])
            self.assertLess(rr[key]['learned']['submit_direct']['delta']['J'],0.)
            self.assertGreater(rr[key]['independent']['submit_direct']['delta']['J'],0.)
            for law in ('learned','independent'):
                self.assertLess(rr[key][law]['except_repair3_direct']['delta']['accuracy'],0.)

    def test_first_unseen_receipt(self):
        from first import first
        index,p,t,c=first()
        doc=json.loads((HERE/'first.json').read_bytes())
        trial=doc['construct'][-1]
        self.assertEqual(doc['index'],index)
        self.assertEqual(trial['n'],5)
        self.assertEqual(trial['direct']['words'],201)
        slots=[i*86+j for i,j in trial['direct']['locations']]
        x,*_=solve_hidden(c,slots,trial['values'])
        self.assertEqual(public_witness(p,t,x),trial['direct'])
        extra=json.loads((HERE/'extra.json').read_bytes())
        self.assertEqual(extra['index'],index)
        for row in extra['branches'].values():
            self.assertEqual(row['excluded'],4)
            self.assertLess(max(row['bound']),-1e-4)

    def test_changed_multipliers_are_rejected(self):
        verify=run_path(str(HERE/'audit.py'))['witness_check']
        y,b,_=rays(False)
        y=[[F(w) for w in row] for row in y]
        verify(y,F(b))
        y[0][3]=-y[0][2]
        with self.assertRaises(AssertionError):
            verify(y,F(b))

    def test_rehearsal_rollback(self):
        rows=json.loads((HERE/'rehearsal.json').read_bytes())
        for key in ('627','10'):
            self.assertEqual(len(rows[key]),7)
            for name,rec in rows[key].items():
                self.assertTrue(rec['original_intact'])
                self.assertEqual(rec['used_original'],name!='approved')
            self.assertEqual(rows[key]['float16']['reason'],'action_or_margin_mismatch')
            self.assertEqual(rows[key]['float32']['reason'],'unapproved_bytes')

    def test_paired_panel(self):
        report=json.loads((HERE/'fresh.json').read_bytes())
        self.assertEqual(report['common'],0)
        primary=report['results']['near']
        self.assertEqual(len(primary['cases']),27)
        self.assertEqual(len(report['results']['late']['cases']),0)
        for item in primary['cases']:
            self.assertTrue(item['same'])
            self.assertGreater(item['lower'],R)
            self.assertNotIn('old_ok',item)
            self.assertNotIn('random_ok',item)
            self.assertEqual(item.get('direct_ok'),item.get('gradient_ok'))
            self.assertTrue(item['wide_direct_ok'] and item['wide_gradient_ok'])
        for mode in ('learned','independent'):
            table=primary[mode]
            self.assertEqual(table['wide_direct'],table['M'])
            self.assertEqual(table['wide_gradient'],table['M'])
            self.assertEqual(table['direct'],table['gradient'])
            self.assertLess(abs(table['direct']['delta']['accuracy']),1.e-12)


if __name__=='__main__':
    unittest.main()
