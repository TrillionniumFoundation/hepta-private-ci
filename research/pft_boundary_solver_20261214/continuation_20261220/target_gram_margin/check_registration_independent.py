"""Synthetic registration/NPZ binding checks; never read real candidate arrays."""
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

import numpy as np

import compare_actual_matrices as comparison


def main():
    root = Path(__file__).resolve().parent
    records = []
    scenarios = ['valid_empty_synthetic_control', 'missing_comparator', 'missing_core',
                 'missing_protocol', 'missing_checkpoint', 'different_checkpoint_identity',
                 'different_solver_identity', 'changed_checkpoint_bytes', 'missing_candidate_npz']
    for scenario in scenarios:
        with tempfile.TemporaryDirectory(prefix='independent_binding_', dir=root) as temp:
            base = Path(temp)
            source, model, prior = base/'target_gram_margin', base/'model', base/'output_margin/actual_run_v1'
            source.mkdir()
            model.mkdir()
            prior.mkdir(parents=True)
            dependency = base/'output_margin/margin_qp.py'
            dependency.write_bytes(b'synthetic dependency identity, never imported')
            checkpoint = model/'model.safetensors'
            checkpoint.write_bytes(b'synthetic checkpoint identity, never parsed')
            for name in ['compare_actual_matrices.py', 'target_gram_margin.py']:
                (source/name).write_bytes(b'synthetic source identity, never imported')
            protocol = {'id': 'independent-synthetic-only', 'fixed_cases': [],
                        'frozen_solver_path': '../output_margin/margin_qp.py',
                        'frozen_solver_sha256': comparison.sha(dependency),
                        'model_safetensors_sha256': comparison.sha(checkpoint),
                        'parent_actual_source_commit': '0'*40}
            if scenario == 'missing_candidate_npz':
                protocol['fixed_cases'] = ['case_00']
            (source/'PROTOCOL.json').write_text(json.dumps(protocol))
            (prior/'RESULTS.json').write_text(json.dumps({'complete': True, 'final_parent_restored': True,
                                                         'sources_unchanged': True, 'cases': []}))
            (prior/'EXECUTION_RECEIPT.json').write_text(json.dumps({'returncode': 0, 'timed_out': False,
                                                                 'source_commit': '0'*40}))
            freeze = {'files': {name: comparison.sha(source/name) for name in [
                          'compare_actual_matrices.py', 'target_gram_margin.py', 'PROTOCOL.json',
                          '../output_margin/margin_qp.py']},
                      'input_files': {f'../output_margin/actual_run_v1/{name}': comparison.sha(prior/name)
                                      for name in ['RESULTS.json', 'EXECUTION_RECEIPT.json']},
                      'model': {'model.safetensors': comparison.sha(checkpoint)}}
            omit = {'missing_comparator': 'compare_actual_matrices.py',
                    'missing_core': 'target_gram_margin.py', 'missing_protocol': 'PROTOCOL.json'}
            if scenario in omit:
                del freeze['files'][omit[scenario]]
            elif scenario == 'missing_checkpoint':
                del freeze['model']['model.safetensors']
            elif scenario == 'different_checkpoint_identity':
                freeze['model']['model.safetensors'] = '1'*64
            elif scenario == 'different_solver_identity':
                freeze['files']['../output_margin/margin_qp.py'] = '2'*64
            elif scenario == 'changed_checkpoint_bytes':
                checkpoint.write_bytes(b'different synthetic bytes')
            (source/'SOURCE_FREEZE.json').write_text(json.dumps(freeze))
            output = base/'result'
            argv = ['comparison', '--model', str(model), '--output', str(output), '--source-commit', '0'*40]
            failure = None
            with patch.object(comparison, '__file__', str(source/'compare_actual_matrices.py')), \
                    patch('sys.argv', argv), patch.object(comparison, 'head_bytes',
                        return_value=np.zeros((0, 128), dtype=np.float32)) as head_reader:
                try:
                    comparison.main()
                except ValueError as error:
                    failure = str(error)
                if scenario == 'valid_empty_synthetic_control':
                    assert failure is None
                    head_reader.assert_called_once()
                else:
                    assert failure is not None
                    head_reader.assert_not_called()
            result = json.loads((output/'RESULTS.json').read_text())
            assert result['complete'] is (scenario == 'valid_empty_synthetic_control')
            assert result['new_model_loads'] == result['new_model_forwards'] == 0
            assert result['saved_candidate_npz_load_attempts'] == result['saved_candidate_npz_loads_completed'] == 0
            records.append({'case': scenario, 'complete': result['complete'], 'error': failure,
                            'head_reader_is_synthetic_callback': True,
                            'head_callback_attempts': result['checkpoint_head_read_attempts'],
                            'candidate_npz_read_attempts': result['saved_candidate_npz_load_attempts']})
    assert 'torch' not in sys.modules and 'transformers' not in sys.modules
    report = {'schema': 'pft.target-gram-independent-registration.v1', 'passed': True,
              'records': records, 'record_count': len(records),
              'source_sha256': {name: hashlib.sha256((root/name).read_bytes()).hexdigest()
                  for name in ['compare_actual_matrices.py', 'target_gram_margin.py', 'PROTOCOL.json',
                               'test_comparison_finalization.py', 'check_registration_independent.py']},
              'actual_checkpoint_head_reads': 0, 'actual_saved_candidate_npz_reads': 0,
              'actual_model_forwards': 0, 'core_synthetic_suite_repeated': False,
              'scope': 'Tiny synthetic bytes and a fake empty head callback only; every invalid registration rejected before head or candidate loading.'}
    (root/'INDEPENDENT_REGISTRATION_CHECKS.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    print(json.dumps({'passed': True, 'records': len(records), 'actual_head_or_model_calls': 0}))


if __name__ == '__main__':
    main()
