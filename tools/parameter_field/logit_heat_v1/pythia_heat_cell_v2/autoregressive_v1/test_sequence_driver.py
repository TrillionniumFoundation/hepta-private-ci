"""Stub-only guard against teacher-forcing leakage into claimed generation."""
import unittest
import numpy as np
from sequence_driver import drive, matching_prefix


class SequenceTests(unittest.TestCase):
    def test_actual_own_prefix_after_divergence(self):
        prompt = np.arange(64, dtype='<i8')
        solution = np.arange(101, 109, dtype='<i8')
        calls, records = [], []
        def call(phase, step, prefix, residual):
            calls.append((phase, step, prefix.copy(), residual))
            offset = {'teacher_forced': 101, 'parent_greedy': 201, 'candidate_greedy': 301}[phase]
            return {'chosen_token': offset+step}
        outputs = drive(prompt, solution, call, lambda *args: records.append(args))
        self.assertEqual(len(calls), 24)
        self.assertEqual(sum(len(row[2]) for row in calls), 1620)
        for phase, step, prefix, residual in calls:
            expected = solution[:step] if phase == 'teacher_forced' else outputs[phase][:step]
            np.testing.assert_array_equal(prefix[64:], expected)
            self.assertEqual(residual, phase != 'parent_greedy')
        self.assertEqual(outputs['candidate_greedy'], list(range(301, 309)))
        self.assertEqual(matching_prefix(outputs['candidate_greedy'], solution), 0)
        self.assertTrue(all(row[3] for row in records[:8]))
        self.assertTrue(records[16][3])
        self.assertFalse(records[17][3])


if __name__ == '__main__':
    unittest.main()
