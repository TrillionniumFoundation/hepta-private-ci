"""Unit checks for inversion, blind query counts, activation transport and rejection."""
import unittest
from bench import (np, g, BASE, HERE, PINS, digest, sha256, json, DRAFT, table_error, deepcopy,
                   prompts, roots, reference_six, landing, hidden, peak, generators, rebuild,
                   tables, TOL, quotient, lift, Profile, response, renewal, gradient, scale_interval)
from inverse import first, cdf, CUTS, ANCHOR, GRID, guarded
from replay import check_minus, side_check, reconstruction


def data(name):
    return json.loads((HERE/(name+'.json')).read_bytes())


class IdentificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prompts=prompts()
        cls.design=roots(cls.prompts,BASE['network'])
        cls.six=reference_six(BASE)
        cls.truth=quotient(BASE['core']['raw'])
        cls.profile=Profile(cls.six)

    def test_pinned_results(self):
        for name in ('bench','replay','challenge','timing','hidden','matched','compare','certify'):
            report=data(name)
            self.assertEqual(report['pinned'],PINS)
            self.assertEqual(report['e6'],sha256(g.E6).hexdigest())
            for k,v in report['source'].items():
                self.assertEqual(digest(HERE/k),v)
        body=data('bench')
        for label in ('adaptive','hidden_only_7th','fixed','gradient4'):
            self.assertEqual(body['synthetic'][label]['success'],48)
        self.assertEqual(data('challenge')['smaller'],48)
        self.assertEqual(data('timing')['rounds'],11)

    def test_center_reflection_and_monotonicity(self):
        for fraction in (.44,.46,.5,.54,.56):
            sequence=[]
            for rate in (22.,38.,84.,144.,255.):
                lo,hi=first(rate,fraction)
                self.assertAlmostEqual(float(np.log(hi/lo)),float(16*np.log(fraction/(1-fraction))),places=11)
                sequence.append(lo+hi)
            self.assertTrue((np.diff(sequence)>0).all())
        self.assertTrue((np.diff([first(85,u)[1] for u in np.linspace(.2,.8,21)])>0).all())

    def test_scale_fiber_and_boundary(self):
        theta=self.truth
        lo,hi=scale_interval(theta)
        self.assertTrue(lo<hi)
        for b in (lo+.01,hi-.01):
            x=lift(theta,b)
            self.assertLess(peak(quotient(x)-theta),1e-11)
            other=rebuild(BASE,theta,b)
            self.assertLess(peak(generators(other)-generators(BASE)),1e-11)
            self.assertLess(peak(tables(other)-tables(BASE)),1e-11)
            self.assertGreater(peak(x-BASE['core']['raw']),.1)
        for b in (lo,hi):
            with self.assertRaises(ValueError):
                lift(theta,b)
        b=BASE['core']['physical']['boundary']
        self.assertLess(peak(lift(theta,b)-BASE['core']['raw']),1e-12)

    def test_six_equal_seven_distinct_and_saturation(self):
        selected,_=self.profile.select()
        alt=rebuild(BASE,self.profile.at(.068))
        self.assertLess(peak(reference_six(alt)-self.six),1e-12)
        self.assertGreater(abs(landing(alt,selected)-landing(BASE,selected)),.2)
        self.assertGreater(peak(tables(alt)-tables(BASE)),.01)
        for side in (0,1):
            for i in range(len(CUTS)):
                cut=side,i
                if i==ANCHOR[side]:
                    with self.assertRaises(ValueError):
                        self.profile.landing(cut,landing(BASE,cut))
                    continue
                values=[self.profile.row(cut,self.profile.at(w)) for w in GRID]
                # At extreme tail cuts, rounded CDFs may tie.
                diff=np.diff(values)
                self.assertTrue(np.all(diff>=-2e-14) or np.all(diff<=2e-14))
        bad=self.six.copy()
        bad[4]=cdf(CUTS[ANCHOR[0]],-.599,.0601)
        self.assertEqual(bad[4],1.)
        with self.assertRaises(ValueError):
            Profile(bad)

    def test_jacobians(self):
        cut,_=self.profile.select()
        for x in (self.truth,DRAFT):
            _,j=response(x,cut,True)
            _,_,dh,db=self.design.predict(x,True)
            bases=[renewal(x,d,True) for d in (-1,0,1)]
            for k,h in enumerate((.0002,1e-6,1e-6,2e-6,1e-6,1e-6,1e-6)):
                e=np.eye(7)[k]*h
                fd=(response(x+e,cut)-response(x-e,cut))/(2*h)
                self.assertLess(peak(j[:,k]-fd),1e-7)
                fd=(self.design.predict(x+e)-self.design.predict(x-e))/(2*h)
                self.assertLess(peak(fd-dh[:,:,k]),1e-6)
                for d in (-1,0,1):
                    fd=(renewal(x+e,d)-renewal(x-e,d))/(2*h)
                    self.assertLess(peak(bases[d+1][1][k]-fd),1e-7)
            self.assertTrue(np.isfinite(db).all())

    def test_numerical_local_geometry(self):
        h,bank,dh,db=self.design.predict(self.truth,True)
        for ix in (2,5,8,11):
            expected=7 if ix==11 else 6
            for j in (db[ix],dh[ix]):
                self.assertEqual(np.linalg.matrix_rank(j,tol=1e-9),expected)
        subset=data('bench')['geometry']['pivot_rows']
        actual=np.array([hidden(BASE,self.prompts,(11,j)) for j in subset])
        restored=np.linalg.solve(self.design.projection[subset],
                                 np.arctanh(actual)-self.design.base[11,subset])
        self.assertLess(peak(bank[11]-restored),1e-11)
        self.assertLess(peak(h[11,subset]-actual),1e-12)

    def test_direct_and_gradient_in_blind_design(self):
        history=[]
        def observation(ix):
            history.append(('landing',ix))
            return landing(BASE,ix)
        def challenge(ix):
            history.append(('hidden',ix))
            return hidden(BASE,self.prompts,ix)
        candidate,r=guarded(self.six,self.design,observation,challenge)
        self.assertEqual(r['status'],'consistent')
        self.assertEqual(history,[('landing',(1,17)),('hidden',(5,6))])
        self.assertLess(table_error(candidate,BASE),TOL)
        alternative=self.profile.solve(lambda t:self.design.predict(t)[5,6],challenge((5,6)))
        self.assertLess(table_error(alternative,BASE),TOL)
        y=np.r_[self.six,landing(BASE,(1,17))]
        tf,_=gradient(y,(1,17),DRAFT,1)
        self.assertLess(table_error(tf,BASE),TOL)

    def test_misleading_and_missing(self):
        alt=rebuild(BASE,self.profile.at(.068))
        read=lambda ix:landing(BASE,ix)
        check=lambda ix:hidden(BASE,self.prompts,ix)
        for obs,challenge,status in ((None,check,'insufficient_reference'),
                                     (read,None,'insufficient_reference'),
                                     (read,lambda ix:np.nan,'inconsistent'),
                                     (lambda ix:landing(alt,ix),check,'inconsistent'),
                                     (lambda ix:np.nan,check,'inadmissible')):
            x,report=guarded(self.six,self.design,obs,challenge)
            self.assertIsNone(x)
            self.assertEqual(report['status'],status)
        shifted=self.truth.copy()
        shifted[1]-=.003
        x,report=guarded(reference_six(rebuild(BASE,shifted)),self.design,read,check)
        self.assertEqual(report['status'],'consistent')
        self.assertGreater(abs(check_minus(x)-side_check(BASE)),.003)
        self.assertGreater(table_error(x,BASE),.02)

    def test_protected_copy_and_no_op(self):
        scaled=rebuild(BASE,self.truth,1.015)
        for original in (BASE,scaled):
            fixed,report=reconstruction(original,self.truth)
            self.assertIs(fixed,original)
            self.assertEqual(report['status'],'no_change')
        altered=deepcopy(BASE)
        altered['core']['physical']['gain']*=-1
        fixed,report=reconstruction(altered,self.truth)
        self.assertEqual(report['status'],'functional_copy')
        self.assertEqual(fixed['network'],BASE['network'])
        self.assertLess(peak(tables(fixed)-tables(BASE)),TOL)
        altered['core']['tables'][0]['matrix'][0][0]=np.nan
        with self.assertRaises(ValueError):
            reconstruction(altered,self.truth)

    def test_closed_loop(self):
        record=data('replay')
        self.assertFalse(record['adopted'])
        self.assertEqual(record['worlds'],256)
        for key in ('gradient','seven','six_and_hidden','scale','raw_only'):
            self.assertEqual(record['metrics'][key]['changed_plans'],0)
            self.assertLess(record['baseline_states'][key]['max_abs']['q'],TOL)
        for key in ('blind_active','profile_alias','mixed','active','stale_tables'):
            self.assertGreater(record['metrics'][key]['changed_plans'],0)
        self.assertFalse(record['reference_tests']['blind_activation']['ninth_consistent'])
        for key in ('coherent_active_shift','coherent_profile_shift'):
            self.assertTrue(record['reference_tests'][key]['ninth_consistent'])
            self.assertGreater(record['reference_tests'][key]['table_error'],.01)


    def test_activation_only_read_budget(self):
        import hidden as h
        queries=[]
        def read(index):
            queries.append(index)
            return hidden(BASE,self.prompts,divmod(index,48))
        result,solutions=h.recover(self.design,DRAFT,read)
        expected=data('hidden')['metrics']['far']['real']
        self.assertEqual(queries,expected['taps']+[expected_hold:=11*48+43])
        self.assertEqual(len(set(queries)),8)
        self.assertNotIn(expected_hold,result['taps'])
        self.assertLess(table_error(solutions['gradient2'][0],BASE),TOL)
        self.assertTrue(result['methods']['gradient2']['accepted'])
        self.assertFalse(result['methods']['broyden']['accepted'])
        self.assertFalse(result['methods']['linear']['accepted'])
        self.assertLess(data('hidden')['witness']['zero_drive'],TOL)
        self.assertGreater(data('hidden')['witness']['table'],.04)

    def test_matched_second_start(self):
        import matched
        queries=[]
        def read(index):
            queries.append(index)
            return hidden(BASE,self.prompts,divmod(index,48))
        rows,solutions,chosen=matched.compare(self.design,DRAFT,read,False)
        self.assertEqual(queries,chosen.tolist()+[matched.HOLD])
        expected=data('matched')['metrics']['far']['real']
        for key in rows:
            self.assertEqual(rows[key]['accepted'],expected[key]['accepted'])
            if solutions[key][0] is not None:
                self.assertAlmostEqual(table_error(solutions[key][0],BASE),expected[key]['table'],places=10)
        self.assertEqual(data('matched')['metrics']['fresh_far']['synthetic']['gradient2']['n'],12)


    def test_same_target_interface_contrast(self):
        r=data('compare')
        self.assertEqual(r['seed'],data('matched')['fresh_seed'])
        self.assertEqual(len(r['rows']),12)
        matched=data('matched')['metrics']['fresh_far']['synthetic']['gradient2']
        self.assertEqual(max(v['hidden_gradient_table'] for v in r['rows']),matched['table']['max'])
        self.assertEqual(sum(v['hidden_gradient_table']<TOL for v in r['rows']),matched['restored'])
        self.assertTrue(all(max(v['direct_table'],v['physical_gradient_table'])<TOL for v in r['rows']))


    def test_integer_enclosure_primitives(self):
        from enclosure import Interval,Ball,gaussian,F,S
        from math import factorial
        for z in (F(-1),F(0),F(1,2),F(1)):
            integ,density=gaussian(Interval.point(z))
            for bound,order in ((integ,1),(density,0)):
                sums=[]
                for n in (80,81):
                    if order:
                        y=sum((-z*z/2)**j*z/F(factorial(j)*(2*j+1)) for j in range(n))
                    else:
                        y=sum((-z*z/2)**j/F(factorial(j)) for j in range(n))
                    sums.append(y)
                self.assertLessEqual(F(bound.lo,S),min(sums))
                self.assertGreaterEqual(F(bound.hi,S),max(sums))
        # A signed non-dyadic decimal quotient represented by an enclosing ball.
        row=Ball.enclose([[Interval.point(1)/3,Interval.point(-1)/7]])
        col=Ball.enclose([[Interval.point(-1)/5],[Interval.point(1)/9]])
        entry=(row@col).entry(0)
        known=-F(1,15)-F(1,63)
        self.assertLessEqual(F(entry.lo,S),known)
        self.assertGreaterEqual(F(entry.hi,S),known)

    def test_second_preimage_bounds(self):
        cert=data('certify')
        self.assertTrue(cert['success'])
        self.assertEqual(cert['target_certificate']['orientation'],1)
        last=cert['second_preimage'][-1]
        self.assertEqual(last['orientation'],-1)
        self.assertLess(last['mapping_offset'],2**-97)
        self.assertLess(last['contraction'],.5)
        from certify import F,FIRST,SECOND
        u=F(6,5)
        w=F(7,100)
        self.assertLess(u/w**2+u**2/w**3,5000)
        self.assertLess(1/w**2+4*u/w**3+3*u*u/w**4,200000)
        self.assertGreater(FIRST,32*6*20000)
        self.assertGreater(SECOND,32*(6*400000000+36*20000**2))


if __name__=='__main__':
    unittest.main()
