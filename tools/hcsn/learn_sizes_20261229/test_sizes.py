"""Dimension adaptation, aggregate budget and cross-size drift checks."""
from copy import deepcopy
import json
import unittest
from audit import audit, read, OUT, PINS
from sizes import change


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records=read()

    def invalid(self,*path):
        obj=deepcopy(self.records)
        node=obj
        for k in path[:-1]:
            node=node[k]
        node[path[-1]]=None
        with self.assertRaises((ValueError,TypeError)):
            audit(obj)

    def test_all_shapes(self):
        result=audit(self.records)
        self.assertEqual(result,json.loads((OUT/'CHECK.json').read_bytes()))
        self.assertEqual(result['totals']['tensors'],784)
        self.assertEqual(result['totals']['scalar_positions'],1472*6*(1025+2049+2561))

    def test_immutable_source_edits(self):
        self.assertEqual(change('W=2;','2','1'),'W=1;')
        for sample in ['W=3;','W=2; 2']:
            with self.assertRaises(ValueError):
                change(sample,'2','1')

    def test_late_truncation(self):
        for field in ('patch_bytes_all_arms','whole_steps','prediction_slots'):
            self.invalid('1B','replay','physical',field)

    def test_same_history_required(self):
        self.invalid('0.5B','replay','physical','input')
        self.invalid('1B','replay','panels')

    def test_no_scalar_count_inflation(self):
        self.invalid('0.5B','matched_parameters')
        self.invalid('1B','checked_tensors')

    def test_cheap_comparisons(self):
        for k in ('ideal','compact','six','counter'):
            self.invalid('1B','replay','evaluation','scores',k,'brier')

    def test_criteria(self):
        for size in PINS:
            self.invalid(size,'replay','evaluation','primary_pass')
            self.invalid(size,'replay','evaluation','extra_value_pass')
            self.invalid(size,'replay','evaluation','use_of_later_feedback_pass')


if __name__=='__main__':
    unittest.main()
