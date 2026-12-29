"""Causal release, center algebra, mismatch and immutable-row regressions."""
import sys
from fractions import Fraction
from itertools import product
import unittest
from delay import *

REPO=Path(sys.argv.pop(1)).resolve()
sys.path.insert(0,str(REPO))


class DelayTests(unittest.TestCase):
    def test_release_protocol(self):
        stream=Source(REPO)
        with self.assertRaises(ValueError):
            stream.release(1)
        for j in range(32):
            stream.release(j)
        with self.assertRaises(ValueError):
            stream.release(32)
        with self.assertRaises(ValueError):
            stream.seal(32,{})
        issued={key:np.full(92,.5) for key in ARMS+SIMPLE+EXPERTS}
        issued['counter'][3]=np.nan
        with self.assertRaises(ValueError):
            stream.seal(32,issued)
        issued['counter'][3]=.5
        stream.seal(32,issued)
        with self.assertRaises(ValueError):
            stream.seal(32,issued)
        stream.release(32)
        with self.assertRaises(ValueError):
            stream.release(32)

    def test_inputs_use_only_current_bit(self):
        from tools.hcsn.rust_consume_20261228.exercise import panel_input
        y=np.array([0,1])
        for j in range(47):
            expected=[]
            for value in y.tolist():
                prefix=[1-value]*16
                prefix[j%16]=value
                expected.append(panel_input([prefix]*8)[0][0,j%16])
            self.assertTrue(np.array_equal(q24(np.stack(expected)),q24(causal_input(y,j)[:,0])))

    def test_centred_rule(self):
        for n in range(13):
            for n0 in range(n+1):
                for m0,m1 in product(range(n0+1),range(n-n0+1)):
                    data=np.asarray([[n0,n-n0],[m0,m1]],dtype='<i8')
                    p,f=probabilities(data,'paired')
                    for j in (0,1):
                        nr,mr=map(int,data[:,j])
                        rate=Fraction(1+2*(m0+m1),2*(n+1))
                        if nr>=2:
                            avg=Fraction(m0+m1,n)
                            estimate=(mr+2*avg)/(nr+2)
                            exact=(n*estimate+Fraction(1,2))/(n+1)
                        else:
                            exact=rate
                        self.assertAlmostEqual(float(exact),p[j],places=14)
                        self.assertTrue(0<p[j]<1)
                    if f['zero'].all():
                        self.assertTrue(np.all(p==float(rate)))

    def test_invalid_state(self):
        y=np.array([1,1,0,0,1])
        values=np.array([Q,0,Q,-Q,-Q])
        self.assertEqual(status(y,values).tolist(),[True,False,False,True,False])
        self.assertFalse(bool(status(np.array([1]),np.array([Q*65//64+1]))[0]))
        outcomes=np.array([1,0,1,1,0,0])
        actions=np.array([1,0,-1,1,0,0])
        terms,_,snapshot=plan(actions,outcomes,None)
        self.assertEqual(snapshot[0].sum(),4)
        self.assertEqual(snapshot[1].sum(),1)
        self.assertEqual(len(terms),6)

    def test_frozen_is_frozen(self):
        initial=np.asarray([0,1,0,1,0,1,0,1,0,1])
        p,_,table0=plan(initial,initial,None)
        self.assertTrue(np.array_equal(p[0],p[-1]))
        enlarged=np.append(initial,[1,1,1])
        later,_,_=plan(enlarged,enlarged,table0)
        self.assertTrue(np.array_equal(later[-1],p[0]))
        self.assertFalse(np.array_equal(later[0],p[0]))

    def test_output_and_fallback_accounting(self):
        data=json.loads((OUT/'RESULT.json').read_bytes())
        cross=json.loads((OUT/'CROSS.json').read_bytes())
        self.assertEqual(cross['source_sha256'],sha((HERE/'delayed.cpp').read_bytes()))
        self.assertEqual(cross['reference_sha256'],sha((OUT/'RESULT.json').read_bytes()))
        self.assertEqual(16,len(data['fallback_by_target']))
        for i,entry in enumerate(data['fallback_by_target']):
            self.assertEqual((entry['target'],entry['last_visible']),(32+i,31+i))
            self.assertEqual(entry['closed_pairs'],(31+i)*92)
            for s in entry['groups'].values():
                self.assertEqual(s['insufficient']+s['zero_contrast']-s['both_reasons'],
                                 s['fall_back_states'])
                self.assertEqual(s['changed_rows']+s['unchanged_rows'],92)
        self.assertEqual(0,sum(data['physical']['invalid_by_position']))
        self.assertEqual(data['fallback_totals']['paired']['unchanged_rows'],0)
        self.assertEqual(data['fallback_totals']['frozen']['changed_rows'],92)
        self.assertEqual(cross['q24_successors'],1472*6)
        self.assertFalse(data['evaluation']['primary_pass'])
        self.assertTrue(data['evaluation']['use_of_later_feedback_pass'])
        self.assertFalse(data['evaluation']['extra_value_pass'])


if __name__=='__main__':
    unittest.main()
