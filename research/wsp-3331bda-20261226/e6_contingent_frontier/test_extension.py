"""Additional atomic checks on the post hoc bounds and two independent confirmations."""
import unittest
from front import read,tag,digest,OUT,M,F,np
from transfer import fresh,pin
from pilot import challenge2,EPS,lock
from panels import signature,challenge
from test_frontier import panels
from tight import minimize
from branch import solve_game

class Extension(unittest.TestCase):
    def test_primal_dual(self):
        # x+y=1, y>=1/4, maximize -2y.  The exact optimal loss is 1/2.
        hidden=[(np.array([0,-2],dtype=object),1)]
        service=[(np.array([-1,3],dtype=object),4)]
        bound,x=minimize(hidden,service,[0,1])
        self.assertEqual(bound,F(1,2))
        self.assertEqual(x,[3*M//4,M//4])
        relaxed,y=solve_game(service+hidden)
        self.assertGreaterEqual(relaxed,-F(1,6))
        self.assertLess(relaxed,-F(1,7))
        self.assertEqual(sum(y),M)

    def test_necessity(self):
        detail=panels('new')
        sharpen=read('branch.json')
        self.assertEqual(len(detail),12)
        for code,row in detail.items():
            main=row['dual']
            if row['menu'][0]['grid']==32:
                self.assertEqual(main['achieved'],0)
            else:
                bound=max(main['lower'],sharpen.get(code,{}).get('lower',0))
                self.assertGreater(bound,0)
                self.assertLessEqual(bound,main['achieved'])
        self.assertGreater(read('refinement.json')[-1]['proof']['minimum'],0)
        for code,row in read('tight.json').items():
            for guard in ('point','shared'):
                for kind in ('cached','relaxed'):
                    a=row[guard+'_'+kind]
                    lo,hi=a['envelope']
                    self.assertEqual(float(F(lo)),a['lower'])
                    if hi!='None':
                        self.assertLessEqual(F(lo),F(hi))
                        self.assertEqual(float(F(hi)),a['upper'])
                        p=a['witness']
                        self.assertLessEqual(len(p['ids']),row['cap'])
                        self.assertEqual(sum(n for _,n in p['ids']),M)

    def test_bounds(self):
        d=read('scope.json')
        self.assertGreater(min(d['iid450']['gain']),0)
        self.assertGreater(max(d['iid450']['S']),0)
        self.assertLess(F(d['67-3_25']['bounds'][1]),F(1,1000))
        self.assertGreater(F(d['67-3_26']['bounds'][0]),F(1,1000))
        self.assertEqual(d['67-3_25']['verified']['writes'],0)
        self.assertGreater(F(read('tight.json')['92-0']['shared_cached']['envelope'][0]),EPS)
        for key in ('92-0','92-0_all'):
            hit=d[key] if key=='92-0' else d[key]['verified']
            self.assertLess(max(hit['S']),float(EPS))
            self.assertGreater(hit['advance'],0)
            for method in ('edit','bp'):
                self.assertTrue(all(q[0] for i,q in hit[method]))

    def test_stress(self):
        data=read('stress.json')
        self.assertEqual(sum(d['hit'] for d in data['lp'].values()),5)
        for arm,groups in data['conditions'].items():
            for key in ('none','both05'):
                for line in groups[key].values():
                    self.assertEqual(line['missed'],0)
            self.assertGreater(groups['invert']['risk']['base'],0)
            self.assertLess(groups['both05']['risk']['base'],0)

    def test_seals(self):
        self.assertEqual(lock(),read('pilot_lock.json'))
        self.assertEqual(pin(),read('transport_lock.json'))
        base=[p for _,p in challenge()+challenge2()+fresh()]
        self.assertEqual(len(signature(base)),28)
        for key,group in [('pilot',challenge2()),('transport',fresh())]:
            a=read(key+'_plans.json')
            z=read(key+'_results.json')
            self.assertEqual(tag(group),a['panel'])
            self.assertEqual(tag(a),z['plans'])
            self.assertEqual(digest(OUT/(key+'_time.json')),z['time' if key=='pilot' else 'timing'])
            self.assertEqual(len(z['details']),8)

    def test_transfer(self):
        plan=read('transport_plans.json')
        self.assertEqual(plan['models'],read('transport_source.json'))
        data=read('transport_results.json')
        for mode,bank in plan['models'].items():
            self.assertEqual(sum(b['weight'] for b in bank),M)
            for b in bank:
                meta=b['info']
                self.assertEqual(meta['first'],0)
                self.assertLessEqual(meta['n'],196)
                self.assertLessEqual(meta['norm'],.625)
                self.assertEqual(len(b['body']),64)
        for code,d in plan['decisions'].items():
            for mode,pieces in d['measure'].items():
                self.assertEqual(len(pieces),3)
                for r in pieces:
                    if r['ok']:
                        self.assertGreaterEqual(r['info']['gap'],2**-15)
            result=data['details'][code]
            if result.get('certified_advantage'):
                self.assertLessEqual(F(result['public']['S']),EPS)
                self.assertGreater(F(result['lower']),EPS)
                self.assertGreater(F(d['advance']),0)
                self.assertLessEqual(d['public']['writes'],3)
                self.assertTrue(d['public']['pass_cap'])
                self.assertLessEqual(F(d['public']['cost']),EPS)
                self.assertTrue(all(z['ok'] and z['same'] for group in d['measure'].values() for z in group))
        for scen,values in data['results'].items():
            self.assertGreaterEqual(values['veto']['change'],-float(EPS)-1e-10)

if __name__=='__main__':
    unittest.main()
