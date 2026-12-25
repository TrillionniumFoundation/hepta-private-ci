"""Synthetic transport test with mocked solvers; no real checkpoint/NPZ reads."""
import hashlib
import importlib.util
import os
from pathlib import Path
import shutil
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import numpy as np
from original_space_dual import original_space_dual


class RetentionChecks(unittest.TestCase):
    def test_both_solver_dispositions_get_independent_original_space_diagnostics(self):
        source_py = Path(__file__).with_name('case03_array_runner.py')
        spec = importlib.util.spec_from_file_location('case03_array_runner_test', source_py)
        runner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(runner)
        h, p = np.eye(128)[:33], np.eye(128)[112:]
        y = np.concatenate((np.arange(28), np.zeros(5, dtype=np.int64)))
        tokens, z = np.arange(28, dtype=np.int64), np.zeros((33, 50304))
        candidate = np.zeros((128, 28)); candidate[np.arange(33), y] = 100.
        reference = candidate*1.2
        for accepted in (False, True):
            with self.subTest(accepted=accepted), tempfile.TemporaryDirectory(dir='/dev/shm') as directory:
                root = Path(directory); source = root/'synthetic_input.npz'
                np.savez_compressed(source, hidden=h, protection=p, logits=z, targets=y, writable=tokens,
                                    parent_rows=np.zeros((28, 128), dtype=np.float32), offline_update=candidate)
                run = root/'run'; run.mkdir()
                shutil.copyfile(source_py, run/'case03_array_runner.py')
                calls = []
                def fake_solve(*args, **kwargs):
                    calls.append('floor')
                    return (candidate.copy() if accepted else None), {
                        'accepted': accepted, 'status': 'synthetic_transport_only',
                        'counts': {'network_forward_calls': 0, 'network_backprop_calls': 0}, 'multiplier': 1.,
                        'terminal_candidate_audit': {'available': True, 'accepted': accepted,
                            'update': candidate.tolist(), 'reduced_coordinates': candidate[:33].tolist()}}
                baseline = SimpleNamespace(
                    token_probability_boundary=lambda *args, **kwargs: SimpleNamespace(logit_target=h@reference),
                    decompose_protected=lambda *args, **kwargs: SimpleNamespace(solve=lambda _: {'increment': reference}))
                modules = {'path_probability_floor': SimpleNamespace(solve_probability_floor=fake_solve),
                           'probability_boundary': baseline, 'newton_cg_refinement': SimpleNamespace(),
                           'original_space_dual': SimpleNamespace(original_space_dual=original_space_dual)}
                protocol = {'id': 'synthetic-retention-transport-only', 'scope': 'synthetic mocked solvers',
                            'rho': .95, 'soft_stop_seconds': 20, 'solver_options': {'retain_candidate': True},
                            'source_sha256': {'case03_array_runner.py': hashlib.sha256(source_py.read_bytes()).hexdigest()},
                            'input_url': source.as_uri(), 'input_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
                            'input_bytes': source.stat().st_size, 'input_download_max_bytes': 33554432,
                            'input_expanded_max_bytes': 33554432}
                old = Path.cwd()
                try:
                    os.chdir(run)
                    with patch.object(runner, 'load_bound', side_effect=lambda name, _: modules[name]):
                        result = runner.main(protocol)
                finally:
                    os.chdir(old)
                self.assertTrue(result['complete'], result)
                self.assertEqual(result['scientific_success'], accepted)
                self.assertEqual(calls, ['floor'])
                self.assertIsNotNone(result['original_space_dual'])
                self.assertTrue(result['floor_independent_checks']['strict_path_floor_passed'])
                self.assertEqual(result['array_candidate_accepted'], accepted)
                self.assertTrue(result['source_and_input_unchanged'])
                self.assertEqual(result['new_model_loads'], 0)
                with np.load(run/'PROPOSALS.npz', allow_pickle=False) as arrays:
                    self.assertIn('terminal_floor_candidate', arrays.files)
                    self.assertEqual('floor_update' in arrays.files, accepted)
                    np.testing.assert_array_equal(arrays['terminal_floor_candidate'], candidate)


if __name__ == '__main__':
    unittest.main()
