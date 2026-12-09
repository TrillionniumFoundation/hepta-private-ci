"""Adversarial tests for telemetry and paired analysis; no NumPy/model import."""
from pathlib import Path
import importlib.util, json, math, tempfile, unittest

spec = importlib.util.spec_from_file_location('interleaved', Path(__file__).with_name('run_interleaved.py'))
subject = importlib.util.module_from_spec(spec); spec.loader.exec_module(subject)

class Contracts(unittest.TestCase):
    def rows(self):
        return [{'position': i + 1, 'program': label, 'passed': True,
                 'driver_update_s': 20.0 if label == 'A' else 10.0,
                 'timing': {'run_update_wall_seconds': 30.0 if label == 'A' else 10.0,
                            'cgroup_cpu_seconds': {'usage_seconds': 40.0 if label == 'A' else 10.0}}}
                for i, label in enumerate(subject.ORDER)]

    def test_reversed_pairs_still_A_over_B(self):
        result = subject.paired_analysis(self.rows())
        self.assertEqual([p['A_position'] for p in result['pairs']], [1, 4, 5, 8])
        self.assertEqual([p['B_position'] for p in result['pairs']], [2, 3, 6, 7])
        self.assertEqual([p['driver_update_seconds']['A_over_B'] for p in result['pairs']], [2.0] * 4)
        self.assertAlmostEqual(result['geometric_mean_A_over_B']['run_update_cgroup_cpu_seconds'], 4.0)

    def test_failed_or_missing_observation_never_aggregate(self):
        rows = self.rows(); rows[3]['passed'] = False
        with self.assertRaises(ValueError): subject.paired_analysis(rows)
        with self.assertRaises(ValueError): subject.paired_analysis(self.rows()[:-1])

    def test_nonfinite_or_zero_cost_rejected(self):
        for value in (0.0, float('inf'), float('nan'), -1.0):
            rows = self.rows(); rows[1]['driver_update_s'] = value
            with self.assertRaises(ValueError): subject.paired_analysis(rows)

    def test_exact_cgroup_deltas_and_return_object(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); counter = root / 'cpu.stat'
            counter.write_text('usage_usec 1000000\nuser_usec 800000\nsystem_usec 200000\n')
            sentinel = object()
            def call():
                counter.write_text('usage_usec 4000000\nuser_usec 3000000\nsystem_usec 1000000\n')
                return sentinel
            value, error, obs = subject.timed_update(call, root)
            self.assertIs(value, sentinel); self.assertIsNone(error)
            self.assertEqual(obs['cgroup_cpu_seconds'], {'usage_seconds': 3.0, 'user_seconds': 2.2, 'system_seconds': 0.8})

    def test_failure_is_one_call_and_original_exception(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); (root / 'cpu.stat').write_text('usage_usec 1\nuser_usec 1\nsystem_usec 0\n')
            sentinel = RuntimeError('failure must survive'); calls = []
            def call():
                calls.append(True); raise sentinel
            value, error, obs = subject.timed_update(call, root)
            self.assertEqual(len(calls), 1); self.assertIs(error, sentinel); self.assertIsNone(value)
            self.assertEqual(obs['cgroup_cpu_seconds']['usage_seconds'], 0.0)

if __name__ == '__main__': unittest.main()
