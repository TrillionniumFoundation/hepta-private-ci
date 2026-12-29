"""Pinned normal-path observations. Neither generates nor submits any native object."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from verify import evidence, read_native, verify
from binding import files, registered, doc, raw, MAIN
from capture import SINGLE
from model import audit
from reference import compare


class Original(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=doc('order.json')
        cls.receipts=doc('native.json')
        cls.control,cls.details=evidence(cls.rows,cls.receipts,files())
        cls.p,_=registered()

    def test_exact_summary(self):
        self.assertEqual(doc('verified.json'),verify())

    def test_equal_between_runs(self):
        direct=read_native(raw('order2.log'),MAIN,SINGLE,4,self.details['listed'])
        self.assertEqual(self.rows,direct)
        result=audit(direct,self.p)
        self.assertEqual(result['distinct_projected_views'],4)

    def test_independent_full_control(self):
        evidence=compare(self.control,self.rows,self.p)
        self.assertEqual(evidence['reference_generations'],[2,3,4,4,5,5])
        self.assertEqual(evidence['change_to_receiver'],1000)
        self.assertEqual(evidence['matching_complete_projections'],16)

    def test_reference_reversed_rows(self):
        copy=deepcopy(self.control)
        copy['samples'][1]['reverse'].reverse()
        with self.assertRaisesRegex(ValueError,'reverse query'):
            compare(copy,self.rows,self.p)

    def test_separate_reopen_equality(self):
        copy=deepcopy(self.control)
        copy['samples'][5]['nonces']=[3]
        with self.assertRaisesRegex(ValueError,'final reopen'):
            compare(copy,self.rows,self.p)

    def test_independent_local_generation(self):
        copy=deepcopy(self.control)
        copy['samples'][0]['batch']['observations'][0]['active_generation']=1
        copy['samples'][0]['reverse'][1]['active_generation']=1
        with self.assertRaisesRegex(ValueError,'reference generation'):
            compare(copy,self.rows,self.p)

    def test_suite_not_single_output(self):
        native=deepcopy(self.receipts)
        native['resume']['tests'][0][0]=4
        with self.assertRaisesRegex(ValueError,'native totals'):
            evidence(self.rows,native,files())

    def test_skips_are_tracked(self):
        self.assertEqual(self.details['first_two_wrapper_exits'],[1,1])
        self.assertEqual(self.receipts['initial']['tests'][-1], [4,0,1,0,1705])
        self.assertEqual(self.receipts['skipped']['tests'], [[0,0,1,0,1709]])
        self.assertEqual(self.receipts['resume']['tests'], [[5,0,0,0,1705]])
        self.assertNotIn('lint',self.receipts['initial']['commands'])

    def test_wrong_contained_exit(self):
        native=deepcopy(self.receipts)
        native['independent']['commands']['twice_selected']['rc']=1
        with self.assertRaisesRegex(ValueError,'contained exits'):
            evidence(self.rows,native,files())

    def test_hold(self):
        result=verify()['registry']
        self.assertEqual((result['qualification'],result['unknown_parameters'],
                          result['open_obligations']),('HOLD_NO_GO',18,13))
        self.assertEqual(result['native_to_model']['status'],'open')
        self.assertEqual(result['common_prefix']['status'],'open')


if __name__=='__main__':
    unittest.main()
