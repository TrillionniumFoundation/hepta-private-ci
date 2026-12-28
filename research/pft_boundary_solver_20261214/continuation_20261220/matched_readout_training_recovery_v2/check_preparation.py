"""Preparation-only synthetic fixtures; no saved real arrays or optimization."""
from __future__ import annotations

import contextlib
import copy
import io
import json
from pathlib import Path
import sys
import tempfile
import time
from unittest.mock import patch

import numpy as np


def run_checks(prep):
    started_wall, started_cpu = time.perf_counter(), time.process_time()
    records, reads = [], []
    commit = '1'*40
    registration = {'source_commit': commit, 'freeze_sha256': '2'*64,
                    'source_files': {'prepare_registered_inputs.py': prep.sha256_file(Path(prep.__file__))}}
    original_load, original_build = np.load, prep.build_copies

    def check(name, passed):
        records.append({'name': name, 'passed': bool(passed)})
        if not passed:
            raise AssertionError(name)

    def rejected(function):
        try:
            function()
        except Exception as exc:
            return f'{type(exc).__name__}: {exc}'
        raise AssertionError('expected rejection')

    with tempfile.TemporaryDirectory(prefix='matched_prepare_synthetic_') as temporary:
        root = Path(temporary)
        model = root/'synthetic_model_never_opened'

        def isolated_load(path, *args, **kwargs):
            resolved = Path(path).resolve()
            if not resolved.is_relative_to(root):
                raise AssertionError('attempted non-fixture NPZ read')
            reads.append(str(resolved))
            return original_load(path, *args, **kwargs)

        def arrays_for(case_id):
            n = prep.CASE_LENGTHS[case_id]
            targets = np.concatenate((np.arange(1, n, dtype=np.int64), np.array([0], dtype=np.int64)))
            return {'hidden': np.arange(n*128, dtype=np.float64).reshape(n, 128)/4096.0,
                    'protection_hidden': np.eye(16, 128, dtype=np.float32),
                    'logodds_boundary': np.arange(n*n, dtype=np.float64).reshape(n, n)/8192.0,
                    'targets': targets, 'writable': np.unique(targets),
                    'update': np.array([987654321.0]), 'parent_rows': np.array([-1.0]),
                    'installed_rows': np.array([-2.0])}

        def selection(arrays):
            return {'target_tokens': arrays['targets'].tolist(), 'writable_tokens': arrays['writable'].tolist(),
                    'target_length': len(arrays['targets'])}

        def fixture(label):
            directory = root/label
            directory.mkdir()
            marker = directory/'provenance.txt'
            marker.write_text('fixed synthetic provenance\n')
            value = {'cases': {}, 'bindings': {str(marker): prep.sha256_file(marker)},
                     'parent_state_digest': '3'*64, 'upstream_probability_input_sha256': '4'*64,
                     'upstream_source_commit': prep.UPSTREAM_COMMIT,
                     'upstream_source_freeze_sha256': prep.UPSTREAM_FREEZE_SHA,
                     'model_file_sha256': {'synthetic_unopened_model': '5'*64}, 'model_directory': str(model)}
            for case_id in prep.CASE_LENGTHS:
                arrays, path = arrays_for(case_id), directory/(case_id+'.npz')
                np.savez(path, **arrays)
                digest = prep.sha256_file(path)
                value['bindings'][str(path)] = digest
                value['cases'][case_id] = {'candidate_path': str(path), 'candidate_sha256': digest,
                                           'selection': selection(arrays), 'recorded_cost_and_quality': {}}
            return value, marker

        def invoke(label, upstream, source_failure=None, build_effect=None, validation_failure=False):
            output, source_calls = root/(label+'_output'), []
            def source_check(received):
                source_calls.append(received)
                if received != commit:
                    raise AssertionError('unexpected source identity')
                if source_failure == 'before' or (source_failure == 'after' and len(source_calls) > 1):
                    raise ValueError('injected_source_identity_change')
                return copy.deepcopy(registration)
            def upstream_check(received_model):
                if received_model != model:
                    raise AssertionError('unexpected model identity')
                prep.verify_binding_map(upstream['bindings'])
                return copy.deepcopy(upstream)
            error = None
            with contextlib.ExitStack() as stack:
                stack.enter_context(patch.object(prep, 'verify_registration', side_effect=source_check))
                stack.enter_context(patch.object(prep, 'verify_upstream', side_effect=upstream_check))
                stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
                if build_effect is not None:
                    stack.enter_context(patch.object(prep, 'build_copies', side_effect=build_effect))
                if validation_failure:
                    stack.enter_context(patch.object(prep, 'validate_manifest', side_effect=ValueError('injected_manifest_failure')))
                try:
                    prep.prepare(commit, model, output)
                except Exception as exc:
                    error = f'{type(exc).__name__}: {exc}'
            report = json.loads((output/'PREPARATION_RESULT.json').read_text())
            if any(report[name] != 0 for name in ('model_loads', 'model_forwards', 'optimizer_calls')):
                raise AssertionError('preparation used a model or optimizer')
            if report['old_candidate_update_read'] is not False:
                raise AssertionError('preparation read an old update')
            return output, report, error, source_calls

        with patch.object(np, 'load', side_effect=isolated_load):
            upstream, _ = fixture('good')
            case_id, accesses = 'case_01', []
            source_case = upstream['cases'][case_id]
            permitted = ('hidden', 'protection_hidden', 'logodds_boundary', 'targets', 'writable')

            class GuardedArchive:
                def __init__(self, path, *args, **kwargs):
                    self.archive = isolated_load(path, *args, **kwargs)
                def __enter__(self):
                    return self
                def __exit__(self, *args):
                    self.archive.close()
                def __getitem__(self, name):
                    if name not in permitted:
                        raise AssertionError('forbidden prior candidate member: '+name)
                    accesses.append(name)
                    return self.archive[name]

            with patch.object(np, 'load', side_effect=GuardedArchive):
                copied, hashes = prep.copy_candidate(Path(source_case['candidate_path']), case_id, source_case['selection'])
            check('copies_only_five_allowed_members_never_prior_update',
                  accesses == list(permitted) and set(hashes) == set(permitted)
                  and copied['P'].dtype == np.float64
                  and np.array_equal(copied['P'], arrays_for(case_id)['protection_hidden'].astype(np.float64)))
            for name, dtype in (('hidden', np.float32), ('protection_hidden', np.float64),
                                ('logodds_boundary', np.float32), ('targets', np.int32), ('writable', np.int32)):
                changed = arrays_for(case_id)
                changed[name] = changed[name].astype(dtype)
                path = root/('wrong_dtype_'+name+'.npz')
                np.savez(path, **changed)
                message = rejected(lambda: prep.copy_candidate(path, case_id, selection(changed)))
                check('rejects_wrong_dtype_'+name, 'dtype differs' in message)
            for fault in ('wrong_target_selection', 'missing_final_eos', 'wrong_boundary_shape', 'nonfinite_hidden'):
                changed = arrays_for(case_id)
                selected = selection(changed)
                if fault == 'wrong_target_selection':
                    selected['target_tokens'][0] += 100
                elif fault == 'missing_final_eos':
                    changed['targets'][-1] = 100
                    changed['writable'] = np.unique(changed['targets'])
                    selected = selection(changed)
                elif fault == 'wrong_boundary_shape':
                    changed['logodds_boundary'] = changed['logodds_boundary'][:-1]
                else:
                    changed['hidden'][0, 0] = np.nan
                path = root/(fault+'.npz')
                np.savez(path, **changed)
                message = rejected(lambda: prep.copy_candidate(path, case_id, selected))
                check('rejects_'+fault, 'shape/value/finite identity differs' in message)
            output, report, error, calls = invoke('success', upstream)
            manifest = prep.validate_manifest(output/'REGISTERED_INPUTS.json', report['input_manifest_sha256'], registration)
            check('full_preparation_builds_and_validates_three_synthetic_archives',
                  error is None and report['complete'] and report['integrity_errors'] == []
                  and report['source_candidate_archives_opened'] == 3 and report['copied_array_count'] == 15
                  and report['prepared_archives_reopened_for_validation'] == 3 and len(calls) == 2
                  and set(manifest['cases']) == set(prep.CASE_LENGTHS))
            for when in ('before', 'after'):
                current, _ = fixture('source_'+when)
                output, report, error, _ = invoke('source_'+when, current, source_failure=when)
                check('rejects_source_identity_change_'+when, error is not None and not report['complete']
                      and not (output/'REGISTERED_INPUTS.json').exists()
                      and (report['source_candidate_archives_opened'] == 0 if when == 'before'
                           else bool(report['integrity_errors'])))
            current, changed_marker = fixture('binding_before')
            changed_marker.write_text('changed before preparation\n')
            output, report, error, _ = invoke('binding_before', current)
            check('rejects_changed_input_binding_before_copy', error is not None and not report['complete']
                  and report['source_candidate_archives_opened'] == 0 and not (output/'REGISTERED_INPUTS.json').exists())
            current, changed_marker = fixture('binding_after')
            def change_binding_after(*args):
                original_build(*args)
                changed_marker.write_text('changed after copy\n')
            output, report, error, _ = invoke('binding_after', current, build_effect=change_binding_after)
            check('rejects_changed_input_binding_after_copy', error is not None and not report['complete']
                  and bool(report['integrity_errors']) and not (output/'REGISTERED_INPUTS.json').exists())
            current, _ = fixture('different_P')
            path = Path(current['cases']['case_03']['candidate_path'])
            changed = arrays_for('case_03')
            changed['protection_hidden'][0, 0] = 2.0
            np.savez(path, **changed)
            current['bindings'][str(path)] = prep.sha256_file(path)
            current['cases']['case_03']['candidate_sha256'] = prep.sha256_file(path)
            output, report, error, _ = invoke('different_P', current)
            check('rejects_different_protected_parent_rows', error is not None
                  and 'identical protected parent rows' in error and not report['complete']
                  and not (output/'REGISTERED_INPUTS.json').exists())
            current, _ = fixture('copied_archive_changed')
            def change_copy_after(*args):
                original_build(*args)
                with (args[0]/'case_01_arrays.npz').open('ab') as stream:
                    stream.write(b'changed synthetic copy')
            output, report, error, _ = invoke('copied_archive_changed', current, build_effect=change_copy_after)
            check('rejects_changed_copied_archive_before_manifest', error is not None and not report['complete']
                  and bool(report['integrity_errors']) and not (output/'REGISTERED_INPUTS.json').exists())
            current, _ = fixture('manifest_failure')
            output, report, error, _ = invoke('manifest_failure', current, validation_failure=True)
            check('quarantines_manifest_if_final_validation_fails', error is not None and not report['complete']
                  and not (output/'REGISTERED_INPUTS.json').exists()
                  and report.get('unpublished_failed_manifest') == 'FAILED_INPUTS.json'
                  and (output/'FAILED_INPUTS.json').is_file())
            occupied = root/'existing_output'
            occupied.mkdir()
            sentinel = occupied/'keep.txt'
            sentinel.write_text('unchanged\n')
            with patch.object(prep, 'verify_registration', side_effect=AssertionError('must not validate')):
                message = rejected(lambda: prep.prepare(commit, model, occupied))
            check('refuses_existing_output_without_modification', 'FileExistsError' in message
                  and sentinel.read_text() == 'unchanged\n' and list(occupied.iterdir()) == [sentinel])
            for fault, files in (('missing', {}), ('wrong_digest', {'prepare_registered_inputs.py': '0'*64})):
                with patch.object(prep, 'validate_source', return_value={'source_files': files}):
                    message = rejected(lambda: prep.verify_registration(commit))
                check('source_freeze_requires_exact_preparer_'+fault, bool(message))

            selected = source_case['selection']
            arm = {'method': prep.METHOD, 'accepted': True, 'evaluated': True, 'parent_restored': True,
                   'strict_path_probability_at_least_rho': False}
            result = {'schema': 'pft.probability-resume-model-results.v2',
                      'protocol': 'pft-probability-real-model-resume-20261220-v2',
                      'source_freeze_sha256': prep.UPSTREAM_FREEZE_SHA, 'parent_state_sha256': prep.PARENT_STATE,
                      'integrity_errors': [], 'error': None,
                      'cases': [{'id': case_id, 'arms': [arm], 'target_tokens': selected['target_tokens'],
                                 'writable_tokens': selected['writable_tokens']}]}
            for name in ('complete', 'final_parent_restored', 'sources_unchanged',
                         'model_files_unchanged', 'output_size_within_budget'):
                result[name] = True
            receipt = {'schema': 'pft.probability-resume-execution.v2', 'source_commit': prep.UPSTREAM_COMMIT,
                       'source_freeze_sha256': prep.UPSTREAM_FREEZE_SHA, 'returncode': 0, 'timed_out': False,
                       'argv': [sys.executable, str(prep.ORIGINAL_UPSTREAM_IDENTITY/'run_model_experiment.py'),
                                '--case-id', case_id, '--model', str(prep.ORIGINAL_MODEL_IDENTITY),
                                '--output', str(prep.ORIGINAL_UPSTREAM_IDENTITY/(case_id+'_run_v1'))]}
            detail = prep.terminal_metadata(case_id, result, receipt, arm, selected, model)
            check('terminal_metadata_keeps_negative_probability_without_selection',
                  detail['original_quality_observation']['strict_path_probability_at_least_rho'] is False)
            for fault in ('model', 'output', 'script', 'duplicate_case_flag'):
                changed = copy.deepcopy(receipt)
                argv = changed['argv']
                if fault in ('model', 'output'):
                    argv[argv.index('--'+fault)+1] = str(root/('wrong_'+fault))
                elif fault == 'script':
                    argv[1] = str(root/'run_model_experiment.py')
                else:
                    argv.extend(['--case-id', case_id])
                message = rejected(lambda: prep.terminal_metadata(case_id, result, changed, arm, selected, model))
                check('terminal_metadata_keeps_exact_absolute_identity_'+fault, bool(message))
            captured, before = io.StringIO(), len(reads)
            with patch.object(sys, 'argv', ['prepare', '--source-commit', commit, '--model', str(model), '--check-only']), \
                 patch.object(prep, 'verify_registration', return_value=registration), \
                 patch.object(prep, 'verify_upstream', return_value=upstream), contextlib.redirect_stdout(captured):
                prep.main()
            control = json.loads(captured.getvalue())
            check('check_only_dispatch_opens_no_npz_or_model', len(reads) == before
                  and control['npz_members_opened'] == control['model_loads'] == 0
                  and control['torch_imported'] is False)
        check('synthetic_check_has_no_torch_or_non_fixture_npz', 'torch' not in sys.modules
              and all(Path(path).is_relative_to(root) for path in reads))
        report = {'schema': 'pft.matched-readout-preparation-synthetic.v1',
                  'all_passed': all(record['passed'] for record in records), 'count': len(records),
                  'records': records, 'actual_saved_case_arrays_read': 0, 'checkpoint_reads': 0,
                  'actual_model_calls': 0, 'actual_registered_workers_launched': 0,
                  'torch_imported': 'torch' in sys.modules, 'synthetic_npz_opens': len(reads),
                  'wall_seconds': time.perf_counter()-started_wall,
                  'cpu_seconds': time.process_time()-started_cpu,
                  'source_sha256': {name: prep.sha256_file(Path(prep.__file__).parent/name)
                                    for name in ('prepare_registered_inputs.py', 'check_preparation.py')},
                  'scope': 'New synthetic NPZ fixtures and mocked registration/upstream metadata; no real input or optimization.'}
    print(json.dumps(report, ensure_ascii=False, allow_nan=False))
    return report


if __name__ == '__main__':
    import prepare_registered_inputs
    run_checks(prepare_registered_inputs)
