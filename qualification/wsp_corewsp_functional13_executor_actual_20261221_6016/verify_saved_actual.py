"""Byte/record verification only. Does not import or call any scientific target."""
from pathlib import Path
import hashlib
import json
import math
import struct
import zipfile

ROOT = Path('/home/agent/neuron_native_recovery_v51')
PREP = ROOT / 'corewsp_adam_functional13_executor_preparation_v1'
ACTUAL = ROOT / 'corewsp_adam_functional13_executor_execution_v1'
KEY = 'wsp601614-corewsp-adam-qual13-executor-20261221-v1'
SCI = ACTUAL / 'work' / KEY / 'scientific'
OUT = ROOT / 'corewsp_functional13_actual_retention_v1/public'

def pin(p):
    b = p.read_bytes()
    return {'path': str(p), 'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}

def read(p):
    return json.loads(p.read_bytes())

def match(p, v):
    a = pin(p)
    assert (a['bytes'], a['sha256']) == (v['bytes'], v['sha256']), str(p)
    return a

def main():
    result = read(SCI / 'RESULT.json')
    process = read(ACTUAL / 'PROCESS_RECEIPT.json')
    entry = read(SCI.parent / 'ENTRY_RESULT.json')
    before, after = [read(SCI / n) for n in ('RUNTIME_BEFORE.json', 'RUNTIME_AFTER.json')]
    assert process['key'] == entry['key'] == KEY
    assert process['success'] and process['scientific_completed'] and process['collection_complete']
    assert process['child_exit_code'] == 0 and process['child_wait4_returned']
    assert not process['timeout'] and not process['errors'] and not process['signals']
    assert process['all_original_preparation_bytes_unchanged']
    assert entry['entry_completed'] and entry['scientific_completed'] and entry['body_completed']
    assert not entry['errors'] and entry['denied'] == {'count': 0, 'events': []}
    assert entry['closeout']['all_evidence_closed_and_readback'] and not entry['closeout']['poisoned']
    assert result['science_body_completed'] and not result['errors']
    assert result['status'] == 'SYNTHETIC13_BODY_PASSED'
    assert not entry['real_control_training_admitted'] and not process['real_control_training_admitted']
    records = [match(SCI / v['name'], v) for v in entry['closeout']['records']]
    manifest = read(SCI / 'MANIFEST.json')
    for v in manifest['files']:
        match(SCI / v['name'], v)
    assert sum(v['bytes'] for v in records) == entry['closeout']['actual_observed_total_bytes']
    zip_rows = []
    with zipfile.ZipFile(ACTUAL / 'OUTPUTS.zip') as z:
        assert z.testzip() is None
        assert len(z.namelist()) == len(set(z.namelist())) == 14
        for name in z.namelist():
            b = z.read(name)
            if name != 'ARCHIVE_MANIFEST.json':
                assert b == (ACTUAL / name).read_bytes()
                zip_rows.append({'name': name, 'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()})
    assert len(zip_rows) == process['archive']['original_file_count'] == 13
    assert sum(v['bytes'] for v in zip_rows) == process['archive']['original_bytes'] == 62099
    match(ACTUAL / 'OUTPUTS.zip', process['archive']['ZIP'])

    words = []
    def visit(x, path):
        if isinstance(x, dict):
            if set(x) == {'decimal', 'f64le_hex'}:
                assert isinstance(x['decimal'], (int, float)) and not isinstance(x['decimal'], bool)
                assert math.isfinite(float(x['decimal']))
                assert struct.pack('<d', x['decimal']).hex() == x['f64le_hex'], path
                words.append(path)
            else:
                for k, v in x.items():
                    visit(v, path + '/' + k)
        elif isinstance(x, list):
            for i, v in enumerate(x):
                visit(v, path + '/' + str(i))
    visit(result, '')
    stages = result['stages']
    assert all(stages[k]['passed'] for k in ('gradient', 'Adam_one_update', 'standardizer', 'export'))
    gradient = stages['gradient']
    assert [v['coordinate'] for v in gradient['rows']] == list(range(13))
    assert [v['name'] for v in gradient['rows']] == gradient['parameter_order']
    assert all(v['passed'] for v in gradient['rows'])
    assert len(stages['Adam_one_update']['rows']) == 13
    adam_equal = 0
    for v in stages['Adam_one_update']['rows']:
        assert v['passed']
        for field in ('parameter', 'm', 'v'):
            assert v['actual_' + field]['f64le_hex'] == v['reference_' + field]['f64le_hex']
            adam_equal += 1
    export = stages['export']
    assert len(export['actual_13_parameters']) == len(export['reference_13_parameters']) == 13
    assert export['actual_13_parameters'] == export['reference_13_parameters']
    score_word_steps = []
    for a, b in zip(export['exported_scores'], export['internal_scores']):
        # Both stored scores are positive: unsigned word distance equals ULP steps here.
        wa, wb = [int.from_bytes(bytes.fromhex(v['f64le_hex']), 'little') for v in (a, b)]
        assert (wa >> 63) == (wb >> 63) == 0
        score_word_steps.append(wa - wb)
    assert len(score_word_steps) == 2
    assert stages['standardizer']['computed_zero_variance'] == [True, False]
    assert stages['standardizer']['heldout_was_not_used_to_fit']

    counts = result['target_counts']
    exact_counts = {
        'adam_coordinate_updates':13, 'adam_step_kernel_completed':1,
        'backward_completed':1, 'bce_loss_evaluations_completed':1,
        'bce_logaddexp_elements':4, 'sigmoid_exp_elements':4,
        'train_gradient_forward_completed':1, 'train_gradient_forward_rows':4,
        'heldout_internal_forward_completed':2, 'heldout_internal_forward_rows':4,
        'exports_completed':1, 'first_layer_export_matvec_completed':1,
        'standardizer_fits_completed':1, 'standardizer_applications_completed':1,
        'standardizer_training_rows':4, 'standardizer_heldout_rows':2,
        'computed_zero_variance_columns':1,
    }
    for k, v in exact_counts.items(): assert counts[k] == v, k
    for k, v in counts.items():
        if k.endswith('_started'):
            completed = k[:-8] + '_completed'
            assert completed in counts and counts[completed] == v, k
    assert result['reference_counts'] == {
        'reference_forward_loss_completed':27, 'reference_forward_loss_started':27,
        'reference_rows':108, 'scalar_Adam_coordinates':13}
    assert all(result['scope'][k] == 0 for k in ('AUC_calls','RNG_draw_calls',
        'explicit_RNG_initializations','official_run_build_calls','real_fixture_reads',
        'train_fixed_calls','training_fits'))
    assert not result['scope']['fresh6_access']
    images = before['base']['observed_images']
    assert len(images) == 19 and images == after['observed_images_after']
    assert before['threadpools'] == after['threadpools']
    assert before['base']['fegetround'] == after['base']['fegetround'] == 0
    assert before['libc_cache_integration'] == after['libc_cache_integration']
    assert before['libc_cache_integration']['seeded_once']
    assert before['libc_cache_integration']['find_library_calls'] == 0
    assert all(v['num_threads'] == 1 for v in before['threadpools'])
    summary = {
        'schema':'saved-functional13-byte-word-review-v1',
        'verification_scope':'only original bytes, stored JSON scalar encodings, stored counters and relations; no scientific target imported or called',
        'target_calls_in_this_review':0,
        'original_actual_status':'SYNTHETIC13_BODY_PASSED',
        'complete_process_success':True,
        'actual_13_raw_files_bytes':62099,
        'all_14_ZIP_members_CRC_and_13_original_bytes_verified':True,
        'actual_files':zip_rows,
        'all_decimal_float_word_pairs_verified':len(words),
        'stored_gradient_max_scaled_error':max(v['scaled_absolute_error']['decimal'] for v in gradient['rows']),
        'stored_gradient_tolerance':gradient['scaled_tolerance']['decimal'],
        'gradient_coordinates':13,
        'stored_Adam_parameter_m_v_word_equalities':adam_equal,
        'stored_export_parameter_word_equalities':13,
        'stored_export_positive_score_ULP_differences':score_word_steps,
        'stored_export_max_scaled_error':max(v['decimal'] for v in export['score_scaled_errors']),
        'target_counts':counts,
        'reference_counts':result['reference_counts'],
        'science_scope':result['scope'],
        'selected_runtime_image_count':len(images),
        'selected_runtime_before_after_equal':True,
        'before_after_threadpool_info_calls':2,
        'libc_cache_path_changed_process_locally':True,
        'installed_library_source_changed':False,
        'source_pins':{n:pin(p) for n,p in [('result',SCI/'RESULT.json'),('entry',SCI.parent/'ENTRY_RESULT.json'),('process',ACTUAL/'PROCESS_RECEIPT.json'),('protocol',PREP/'PROTOCOL_FROZEN.json'),('review_source',Path(__file__))]},
        'costs_as_original_observed':{
            'body_cpu_ns':result['cpu_ns'], 'body_wall_ns':result['wall_ns'],
            'entry_cpu_seconds_before_receipt':entry['entry_cpu_seconds_before_final_receipt'],
            'entry_wall_seconds_before_receipt':entry['entry_wall_seconds_before_final_receipt'],
            'child_wait4_rusage':process['child_wait4_rusage'],
            'parent_CPU_increment_before_receipt':process['parent_CPU_increment_before_receipt'],
            'parent_wall_increment_before_receipt':process['parent_wall_increment_before_receipt'],
            'different_timing_boundaries_not_additive':True},
        'real_training_calls_so_far':0,
        'universal_gradient_or_model_quality_claim':False,
    }
    target = OUT / 'BYTE_WORD_REVIEW.json'
    with target.open('x') as f:
        json.dump(summary, f, sort_keys=True, indent=2, allow_nan=False)
        f.write('\n')
    print(json.dumps({'result':pin(target),'float_word_pairs':len(words),
        'gradient_max':summary['stored_gradient_max_scaled_error'],
        'export_ULP_differences':score_word_steps},sort_keys=True))

if __name__ == '__main__':
    main()
