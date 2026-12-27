"""Focused failure-report checks using synthetic files only; no model or arrays."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import compare_actual_matrices as comparison


class FinalizationTest(unittest.TestCase):
    def test_integrity_and_startup_fail_closed(self):
        with tempfile.TemporaryDirectory(prefix='pft-target-finalize-') as temporary:
            root = Path(temporary)
            source, model = root/'target_gram_margin', root/'model'
            prior = root/'output_margin'/'actual_run_v1'
            source.mkdir()
            model.mkdir()
            prior.mkdir(parents=True)
            source_file, input_file, model_file = source/'toy.py', source/'input.bin', model/'head.bin'
            for path in (source_file, input_file, model_file):
                path.write_bytes(b'synthetic')
            freeze_path = source/'SOURCE_FREEZE.json'
            freeze = {'files': {'toy.py': comparison.sha(source_file)},
                      'input_files': {'input.bin': comparison.sha(input_file)},
                      'model': {'head.bin': comparison.sha(model_file)}}
            freeze_path.write_text(json.dumps(freeze))
            freeze_sha = comparison.sha(freeze_path)
            good = {'complete': True}
            self.assertTrue(comparison.finalize_integrity(good, source, model, freeze, freeze_sha))
            self.assertTrue(good['complete'])
            self.assertEqual(good['integrity_errors'], [])

            # Every independent failure is retained; an earlier error is unchanged.
            source_file.write_bytes(b'changed')
            input_file.unlink()
            model_file.unlink()
            freeze_path.write_text('{}')
            bad = {'complete': True, 'error': "ValueError('original failure')"}
            self.assertFalse(comparison.finalize_integrity(bad, source, model, freeze, freeze_sha))
            self.assertFalse(bad['complete'])
            self.assertEqual(bad['error'], "ValueError('original failure')")
            for key in ('source_freeze_unchanged', 'sources_unchanged', 'inputs_unchanged', 'model_files_unchanged'):
                self.assertFalse(bad[key])
            self.assertEqual(len(bad['integrity_errors']), 4)

            # Missing required dependency is a startup error, but RESULTS persists.
            for path in (source_file, input_file, model_file):
                path.write_bytes(b'synthetic')
            freeze_path.write_text(json.dumps(freeze))
            protocol = {'id': 'synthetic-only', 'fixed_cases': [],
                        'parent_actual_source_commit': '0'*40}
            (source/'PROTOCOL.json').write_text(json.dumps(protocol))
            startup_output = root/'startup_error'
            argv = ['compare_actual_matrices.py', '--model', str(model),
                    '--output', str(startup_output), '--source-commit', '0'*40]
            with patch.object(comparison, '__file__', str(source/'compare_actual_matrices.py')), \
                    patch('sys.argv', argv), patch.object(comparison, 'head_bytes') as head_reader:
                with self.assertRaisesRegex(ValueError, 'required frozen margin_qp.py dependency'):
                    comparison.main()
                head_reader.assert_not_called()
            startup_result = json.loads((startup_output/'RESULTS.json').read_text())
            self.assertFalse(startup_result['complete'])
            self.assertIn('required frozen margin_qp.py dependency', startup_result['error'])

            # A successful synthetic empty run becomes nonzero when final hashes fail.
            dependency = root/'output_margin'/'margin_qp.py'
            dependency.write_bytes(b'synthetic dependency; never imported')
            head_file = model/'model.safetensors'
            head_file.write_bytes(b'synthetic checkpoint identity; never parsed')
            protocol.update(frozen_solver_path='../output_margin/margin_qp.py',
                            frozen_solver_sha256=comparison.sha(dependency),
                            model_safetensors_sha256=comparison.sha(head_file))
            (source/'PROTOCOL.json').write_text(json.dumps(protocol))
            for filename in ('compare_actual_matrices.py', 'target_gram_margin.py'):
                (source/filename).write_bytes(b'synthetic source identity; never imported')
            for filename in ('compare_actual_matrices.py', 'target_gram_margin.py', 'PROTOCOL.json'):
                freeze['files'][filename] = comparison.sha(source/filename)
            freeze['model']['model.safetensors'] = comparison.sha(head_file)
            old_results = prior/'RESULTS.json'
            old_receipt = prior/'EXECUTION_RECEIPT.json'
            old_results.write_text(json.dumps({'complete': True, 'final_parent_restored': True,
                                               'sources_unchanged': True, 'cases': []}))
            old_receipt.write_text(json.dumps({'returncode': 0, 'timed_out': False,
                                               'source_commit': '0'*40}))
            freeze['files']['../output_margin/margin_qp.py'] = comparison.sha(dependency)
            for path in (old_results, old_receipt):
                freeze['input_files']['../output_margin/actual_run_v1/'+path.name] = comparison.sha(path)
            freeze_path.write_text(json.dumps(freeze))
            terminal_output = root/'terminal_integrity_error'
            argv[4] = str(terminal_output)

            def synthetic_head(_path):
                source_file.write_bytes(b'changed during synthetic run')
                input_file.unlink()  # The final digest exception must not skip RESULTS.
                return np.zeros((0, 128), dtype=np.float32)

            with patch.object(comparison, '__file__', str(source/'compare_actual_matrices.py')), \
                    patch('sys.argv', argv), patch.object(comparison, 'head_bytes', side_effect=synthetic_head):
                with self.assertRaisesRegex(RuntimeError, 'final source/model/input integrity'):
                    comparison.main()
            terminal_result = json.loads((terminal_output/'RESULTS.json').read_text())
            self.assertFalse(terminal_result['complete'])
            self.assertFalse(terminal_result['sources_unchanged'])
            self.assertFalse(terminal_result['inputs_unchanged'])
            self.assertTrue(terminal_result['source_freeze_unchanged'])
            self.assertTrue(terminal_result['model_files_unchanged'])
            self.assertEqual(terminal_result['new_model_forwards'], 0)
            self.assertEqual(terminal_result['parent_f64_full_head_products'], 0)
            self.assertEqual(terminal_result['checkpoint_head_read_attempts'], 1)
            self.assertEqual(terminal_result['checkpoint_head_reads_completed'], 1)
            self.assertEqual(terminal_result['saved_candidate_npz_loads_completed'], 0)
            self.assertEqual(len(terminal_result['integrity_errors']), 2)


if __name__ == '__main__':
    unittest.main()
