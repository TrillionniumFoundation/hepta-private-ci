"""Independent negative and metamorphic controls. No Rust compiler or network needed."""
from copy import deepcopy
import json
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from audit import (DIMS,F,HERE,I,Q,Ledger,Mirror,assets,carry,coefficients,control_scope,
                   events,evidence,matrices,peak,recurrence,rest,simulate,sources,validate_reference)


class TestAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=TemporaryDirectory(dir=HERE)
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.c=Mirror(cls.tmp.name)
        cls.fixture=sources()
        cls.case=cls.fixture['models'][0]
        cls.example=simulate('0.1B',cls.c,None)

    def test_first_tensor_mutation(self):
        book,_,_,meta=assets('0.1B')
        p,_=matrices(book,DIMS['0.1B'][1])
        ledger=Ledger(meta)
        p[0,1]=np.nextafter(p[0,1],F(1.))
        with self.assertRaisesRegex(ValueError,'matrix input'):
            ledger.add('input',p)

    def test_reject_ledger_or_reference_mutations(self):
        validate_reference('0.1B',self.example,self.case)
        for key in ('hia_state','original','candidate','base','size_bytes'):
            changed=deepcopy(self.case)
            changed[key]=''
            with self.assertRaises(ValueError):
                validate_reference('0.1B',self.example,changed)
        for key in ('events','targets','reset','unchanged','tensors'):
            changed=deepcopy(self.case)
            changed[key][0][1]+=1
            with self.assertRaises(ValueError):
                validate_reference('0.1B',self.example,changed)

    def test_legal_event_and_label_separation(self):
        x=events()
        expected=(x*Q).astype(I).tolist()
        for case in self.fixture['models']:
            self.assertEqual(case['events'],expected)
            lane=np.asarray(case['targets'])
            self.assertTrue(np.any(abs(lane[:,:8])>1))
            self.assertFalse(np.any(abs(carry(lane)[1])>Q))
        self.assertTrue(np.all(abs(x)<=1) and np.all((x[:,4:8]>0)|(x[:,:4]==0)))
        self.assertTrue(control_scope()['reference_reads_after_commit'])

    def test_fixture_host_ranges_and_sizes(self):
        # Signed drive/prediction fields in the host use an eight-unit envelope.
        all_cases=json.loads((HERE/'result.json').read_bytes())['models']
        self.assertEqual(set(all_cases),set(DIMS))
        for case in self.fixture['models']:
            current=all_cases[case['size']]
            d=case['d']
            layers=case['layers']
            self.assertEqual(current['parameters'],32*d+4*layers*d*(d+1)+28*(d+1))
            self.assertEqual(current['bytes'],case['size_bytes'])
            self.assertEqual(current['host']['v1_state_bytes'],16*d*layers)
            self.assertEqual(current['sha256'],case['base'])
            for field in ('drive_max_word','lagged_max_word'):
                self.assertLessEqual(current['host'][field],8*Q)
            self.assertLessEqual(np.abs(case['events']).max(),Q)
            self.assertLessEqual(np.abs(carry(np.asarray(case['targets']))[0]).max(),8*Q)

    def test_mixed_generation_bridge(self):
        r=evidence('0.1B',self.example,self.case)
        self.assertEqual(r['host']['child_visible_only_at'],[[3,0]])
        self.assertFalse(r['host']['drive_changed_by_child'])
        self.assertGreater(r['counterfactual']['serial_child'],.01)
        self.assertEqual(r['counterfactual']['change_earlier'],0.)

    def test_state_shift_order_and_clipping(self):
        d=np.array([-.9,.824999,.825,.82501,1.,-5.,8.,100.,-90.],F)
        drive=np.repeat(d[None],5,axis=0)
        clock=np.tile(np.array([-55.,-50.,0.,50.,55.],F)[:,None],(1,len(d)))
        gate=clock.copy()
        k,h,y=self.c.update(rest(),[drive,clock,gate],False)
        self.assertTrue(np.array_equal(h,recurrence(rest(),k,False)))
        self.assertTrue(np.array_equal(k[0],k[1]))
        self.assertTrue(np.array_equal(k[-2],k[-1]))
        raw=coefficients(drive.astype(float),clock.astype(float))
        self.assertLessEqual(peak(np.floor(raw*Q)-k),1.)
        self.assertTrue(np.isfinite(y).all())
        _,cold,_=self.c.update(rest(),[drive,clock,gate],True)
        self.assertTrue(np.array_equal(cold[0],h[0]))
        self.assertGreater(peak(h[1:]-cold[1:]),1000.)

    def test_q24_round_half_up_inside_and_signed_round_away_at_receipt(self):
        p=np.array([[[Q//2,0,0,Q//2,0]]],I)
        np.testing.assert_array_equal(recurrence(np.array([1,3],I),p,False)[0,0],[1,2])
        y=np.zeros((2,28))
        y[0,:2]=[.5/Q,-.5/Q]
        np.testing.assert_array_equal(carry(y)[0][0,:2],[1,-1])

    def test_serial_f32_accumulation(self):
        x=np.ones((1,3),dtype=F)
        w=np.array([[2**25,1,-2**25],[2**25,-2**25,1]],dtype=F)
        np.testing.assert_array_equal(self.c.mat(x,w,None),[[0,1]])
        with self.assertRaisesRegex(ValueError,'dot input'):
            self.c.mat(x,w[:,:2],None)


if __name__=='__main__':
    unittest.main()
