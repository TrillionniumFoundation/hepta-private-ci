"""Pure helper checks only: no subprocess, native driver, prepare or cloud call."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('sdd_transport_v2', Path(__file__).with_name('kaggle_sdd_worker.py'))
WORKER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(WORKER)


class TransportHelperChecks(unittest.TestCase):
    def test_driver_failure_with_null_validation_keeps_available_returncodes(self):
        failure = {'passed':False, 'validation':None,
                   'runs':{'baseline':{'returncode':1}}, 'failure':'retained original failure'}
        self.assertEqual(WORKER.qualification_summary(failure), {
            'fixture_returncodes':{'baseline':1}, 'checks':None, 'candidate_head_digest':None})
        self.assertEqual(failure['failure'], 'retained original failure')

    def test_before_driver_or_unexpected_record_has_safe_empty_summary(self):
        expected = {'fixture_returncodes':None, 'checks':None, 'candidate_head_digest':None}
        self.assertEqual(WORKER.qualification_summary(None),expected)
        self.assertEqual(WORKER.qualification_summary([]),expected)

    def test_successful_scientific_fields_are_unchanged(self):
        validation = {'checks':{'frozen_gate':True}, 'candidate_head_digest':'fixed-digest'}
        record = {'validation':validation,'runs':{'baseline':{'returncode':0},'negative':{'returncode':1}}}
        self.assertEqual(WORKER.qualification_summary(record),{
            'fixture_returncodes':{'baseline':0,'negative':1},
            'checks':validation['checks'],'candidate_head_digest':'fixed-digest'})

    def test_shared_elapsed_budget_reserves_thirty_seconds(self):
        start = 100.0
        with patch.object(WORKER.time,'perf_counter',return_value=start):
            self.assertEqual(WORKER.remaining_timeout(start,240),240)
        with patch.object(WORKER.time,'perf_counter',return_value=start+250):
            self.assertEqual(WORKER.remaining_timeout(start,240),20)
            self.assertEqual(WORKER.remaining_timeout(start,30),20)
        with patch.object(WORKER.time,'perf_counter',return_value=start+270):
            with self.assertRaises(TimeoutError):
                WORKER.remaining_timeout(start,240)


if __name__ == '__main__':
    unittest.main()
