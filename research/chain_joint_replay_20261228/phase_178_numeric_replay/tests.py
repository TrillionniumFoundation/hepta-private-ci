"""Audit logic only. Mutations are confined to in-memory copies of the frozen observations."""
import json
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
import verify as v


class Audit(unittest.TestCase):
    def setUp(self):
        self.source=json.loads(v.read('sources.json'))
        self.raw=v.read_outputs()

    def test_ordered_reference(self):
        r=v.check()
        self.assertEqual(r['r3']['overall']['different'],712)
        self.assertEqual(r['r3']['adaptive']['outside'],355)
        self.assertEqual(r['decision'],'HOLD')
        self.assertFalse(r['prospective_multigeneration'])

    def test_receipt_link_is_shared(self):
        self.source['root_manifest']['shared_public_execution_receipt']['sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'shared receipt'):
            v.bind(self.source,self.raw)

    def test_omitted_image_remains_missing(self):
        self.source['metadata'][sorted(v.IMAGES)[0]]=dict(bytes=0,sha256=v.H(b''))
        with self.assertRaisesRegex(ValueError,'29 of 31'):
            v.bind(self.source,self.raw)

    def test_changed_dependency_order(self):
        self.source['dependency_map'][next(iter(self.source['dependency_map']))]['position']=2
        with self.assertRaisesRegex(ValueError,'ordered dependency'):
            v.bind(self.source,self.raw)

    def test_job_success_cannot_mask_inner_failure(self):
        self.source['joint']['steps'][1]['exit_code']=1
        with self.assertRaisesRegex(ValueError,'entry status'):
            v.joint(self.source)

    def test_gradient_and_loss_indices(self):
        a,b,c=v.qualification(self.source,self.raw)
        result=v.compare(a,b,c)['trace_rows']
        self.assertEqual([x['gradient']['first_different']['update'] for x in result],
                         [1,1,1,7,2,10,18,14])
        for kind,expected in [('gradient',[14,23,8,14]),('loss',[16,24,10,16])]:
            self.assertEqual([r[kind]['first_outside']['update'] for r in result[:4]],expected)
            self.assertTrue(all(r[kind]['first_outside'] is None for r in result[4:]))

    def test_relative_tolerance_not_absolute_only(self):
        a,b,c=v.qualification(self.source,self.raw)
        rows=[q for q in c['scientific_field_differences']if not q['path'].startswith('.training')]
        d=max(rows,key=lambda r:abs(r['local']-r['colab']))
        self.assertGreater(abs(d['local']-d['colab']),v.EPS)
        self.assertTrue(v.near(d['local'],d['colab']))

    def test_difference_positions_and_values(self):
        a,b,c=v.qualification(self.source,self.raw)
        rows=c['scientific_field_differences']
        rows[0],rows[1]=rows[1],rows[0]
        with self.assertRaisesRegex(ValueError,'ordered differences'):
            v.compare(a,b,c)

    def test_missing_trace_value(self):
        a,b,c=v.qualification(self.source,self.raw)
        a['training']['runs'][1]['gradient_trace'].pop()
        with self.assertRaisesRegex(ValueError,'length drift'):
            v.compare(a,b,c)

    def test_single_update(self):
        self.source['hcsn_readback']['actual_four_step_update']['sample_count']=512
        with self.assertRaisesRegex(ValueError,'single recorded'):
            v.hcsn(self.source,self.raw)

    def test_nonfinite_is_not_a_pass(self):
        a,b,c=v.qualification(self.source,self.raw)
        a['training']['runs'][0]['exact_loss_trace'][0]=float('nan')
        with self.assertRaisesRegex(ValueError,'finite numbers'):
            v.compare(a,b,c)


if __name__=='__main__':
    unittest.main()
