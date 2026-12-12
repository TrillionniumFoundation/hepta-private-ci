"""Copy and bind already-read source/metadata; never import scientific modules."""
from pathlib import Path
import ast
import hashlib
import json
import os
import resource
import shutil
import time
import zipfile

ROOT = Path(__file__).resolve().parent
PLAN = Path('/tmp/wsp-20a6-literature-recovery/act40_capture_plan_v1')
BOUND = PLAN / 'bound_inputs'
FOUR = Path('/tmp/wsp-20a6-root-recovery/act40_four_source_closure_v1')

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def dump(path, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {'bytes': len(raw), 'sha256': sha(raw)}

def info(path):
    raw = path.read_bytes()
    return {'bytes': len(raw), 'sha256': sha(raw)}

def copy(source, destination):
    raw = source.read_bytes()
    with destination.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    if destination.read_bytes() != raw:
        raise RuntimeError('COPY_BYTES_CHANGED')
    return info(destination)

def archive(path, files):
    with zipfile.ZipFile(path, 'x', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for key, source in sorted(files.items()):
            z.writestr(key, source.read_bytes())
    with path.open('rb') as stream:
        os.fsync(stream.fileno())
    with zipfile.ZipFile(path) as z:
        if set(z.namelist()) != set(files) or z.testzip() is not None:
            raise RuntimeError('ARCHIVE_DIRECTORY_OR_CRC')
        for key, source in files.items():
            if z.read(key) != source.read_bytes():
                raise RuntimeError('ARCHIVE_BYTES_CHANGED')
    return info(path)

def main():
    started = time.monotonic()
    job = json.loads((BOUND / 'actual_job.json').read_bytes())
    candidate = json.loads((BOUND / 'candidate.json').read_bytes())
    if info(BOUND / 'actual_job.json')['sha256'] != '6aa613e66402422a3a3e8061d5d4b64543579e4823518dd39cccd2d39131b5a5':
        raise RuntimeError('ACTUAL_JOB_IDENTITY')
    if candidate['candidate_id'] != '8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a':
        raise RuntimeError('CANDIDATE_IDENTITY')
    source_dir = ROOT / 'reviewed_sources'
    source_dir.mkdir()
    originals = {}
    for name in ('dataset.py', 'resident_evaluate.py', 'resident_owner_consume.py', 'resident_owner_predict.py'):
        originals[name] = FOUR / name
    for name in ('native.py', 'resident_owner.py', 'resident_price_input.py', 'resident_parent_calibration.py', 'tokenizer.py', 'integrity.py'):
        originals[name] = ROOT / name
    for p in sorted(BOUND.glob('source_*.py.py')):
        name = p.name[len('source_'):-len('.py')]
        if name == 'original_model.py':
            name = 'model.py'
        originals[name] = p
    originals['resident.py'] = BOUND / 'actual_controller.py'
    originals['resident_budget.py'] = PLAN / 'resident_budget.py'
    originals['resident_launch.py'] = PLAN / 'resident_launch.py'
    index = {}
    common_raw = originals['upstream_laya_common.py'].read_bytes()
    common_blob = hashlib.sha1(b'blob ' + str(len(common_raw)).encode() + b'\0' + common_raw).hexdigest()
    integrity_tree = ast.parse(originals['integrity.py'].read_bytes())
    code_blobs = next(ast.literal_eval(n.value) for n in integrity_tree.body if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'CODE_BLOBS' for t in n.targets))
    if common_blob != code_blobs['common.py']:
        raise RuntimeError('COMMON_GIT_BLOB')
    for name, path in sorted(originals.items()):
        record = info(path)
        remote = 'learn/laya_cell/' + name
        if name == 'upstream_laya_common.py':
            binding = {'kind': 'ACTUAL_INTEGRITY_CODE_BLOBS', 'git_blob': common_blob, 'complete_sha256': record['sha256']}
        else:
            expected = job['runtime_sha256'][remote]
            if record['sha256'] != expected:
                raise RuntimeError('ACTUAL_SOURCE_PIN:' + name)
            binding = {'kind': 'ACTUAL_JOB_RUNTIME_SHA256', 'path': job['runtime_directory'] + '/' + remote, 'expected_sha256': expected}
        tree = ast.parse(path.read_bytes())
        copy(path, source_dir / name)
        index[name] = {**record, 'binding': binding,
            'source_locator': str(path),
            'top_level_function_spans': {n.name: [n.lineno, n.end_lineno] for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))},
            'producer_module_imported': False}
    dump(ROOT / 'SOURCE_INDEX.json', {'schema': 'hepta.act40.static-source-closure-index.v1', 'sources': index,
        'actual_job': info(BOUND / 'actual_job.json'), 'actual_job_runtime_pin_count': len(job['runtime_sha256']),
        'upstream_common_git_blob_independently_rebuilt': True, 'scope': 'Byte identity and static-source review, not execution-profile qualification'})
    refs = ROOT / 'bound_original_metadata'
    refs.mkdir()
    for name in ('actual_job.json', 'candidate.json', 'original_base_manifest.json', 'ACT40_label_cache_audit.json', 'ACT40_target_compatibility.json', 'closed_source.json'):
        copy(BOUND / name, refs / name)
    for name in ('PLAN_FOR_REVIEW.json', 'ORDERED40_PRIVATE.json', 'MINIMAL_EXECUTION_BOUNDARY_AND_COMPARISON_FOR_REVIEW_ZH.md', 'READ_FAILURE_dataset.py.json', 'READ_FAILURE_resident_evaluate.py.json', 'READ_FAILURE_resident_owner_consume.py.json', 'READ_FAILURE_resident_owner_predict.py.json'):
        copy(PLAN / name, refs / name)
    copy(FOUR / 'RECOVERY_MANIFEST.json', refs / 'FOUR_SOURCE_RECOVERY_MANIFEST.json')
    summary = {'schema': 'hepta.act40.static-source-closure-result.v1',
        'status': 'STATIC_TARGET_AND_ENCODING_CHAIN_CLOSED_CAPTURE_OWNER_STILL_UNESTABLISHED',
        'actual_runtime': job['runtime_directory'], 'candidate_id': candidate['candidate_id'], 'parent_id': candidate['parent_id'],
        'source_files_bound': len(index), 'previously_missing_four_read': True, 'new_job_pinned_dependency_reads': 6,
        'ACT_target': 'FROZEN_PARENT_RAW_PRICE_FIRST_ARGMAX_CORRECTNESS',
        'ACT_input_confidence': 'CURRENT_RAW_PRICE_SOFTMAX_DETACHED_BEFORE_EXTERNAL_PRICE_CALIBRATION',
        'closeout_uses_current_calibrated_answer_correctness': False,
        'NDU_caller_scope': 'POST_TRAINING_PRICE_TRAIN_BRIER_EVENTS_AND_PLASTICITY_RECEIPT_BINDING',
        'NDU_native_function_from_original_receipt': candidate['utility']['native_function'],
        'NDU_original_receipt_digest': candidate['utility']['receipt_digest'],
        'NDU_original_recorded_value': candidate['utility']['value'],
        'NDU_computed_again': False, 'pnl_reward_used': candidate['pnl_reward_used'],
        'existing_launch_targets': ['train', 'predict', 'owner-predict'],
        'existing_historical_ACT40_capture_target_found': False,
        'historical_job_owner_fields': {k: job[k] for k in ('canonical_owner_endpoint', 'canonical_owner_registration', 'canonical_owner_state')},
        'fresh_owner_enrollment_queried': False,
        'unresolved_external_dependency': {'module': 'historical_training.resident_resource_guard', 'observed_import_source': 'resident_owner_consume.py',
            'module_path_and_wrapper_pin_bound': False, 'no_path_guessed': True},
        'original_capture_plan_changed': False, 'capture_execution_authorized_by_this_audit': False,
        'work': {k: 0 for k in ('new_model_loads', 'new_NN', 'new_RN_replays', 'new_DP', 'new_optimizer_steps', 'new_weight_edits', 'new_native_calls', 'new_seeds', 'captures', 'service_mutations')},
        'metadata_cost': {'CPU_seconds_through_snapshot': resource.getrusage(resource.RUSAGE_SELF).ru_utime + resource.getrusage(resource.RUSAGE_SELF).ru_stime,
            'wall_seconds_through_snapshot': time.monotonic() - started,
            'scope': 'This metadata packager through snapshot; report/source review and remote reads unmeasured; final writes/archives excluded'}}
    dump(ROOT / 'STATIC_RESULT.json', summary)
    safe = ROOT / 'safe_publication'
    safe.mkdir()
    for name in ('REVIEW_ZH.md', 'SOURCE_INDEX.json', 'STATIC_RESULT.json', 'prepare_evidence.py'):
        copy(ROOT / name, safe / name)
    # Complete source contains no original quotes, per-row labels, weights, or credentials.
    for p in sorted(source_dir.iterdir()):
        copy(p, safe / p.name)
    safe_files = {p.name: p for p in safe.iterdir() if p.is_file()}
    dump(safe / 'MANIFEST.json', {k: info(v) for k, v in sorted(safe_files.items())})
    safe_files['MANIFEST.json'] = safe / 'MANIFEST.json'
    complete_files = {str(p.relative_to(ROOT)): p for p in ROOT.rglob('*') if p.is_file() and p.suffix != '.zip'}
    dump(ROOT / 'COMPLETE_MANIFEST.json', {k: info(v) for k, v in sorted(complete_files.items())})
    complete_files['COMPLETE_MANIFEST.json'] = ROOT / 'COMPLETE_MANIFEST.json'
    result = {'complete': archive(ROOT / 'ACT40_SourceClosure_COMPLETE_PRIVATE_v1.zip', complete_files),
        'safe': archive(ROOT / 'ACT40_SourceClosure_SAFE_v1.zip', safe_files),
        'static_result': info(ROOT / 'STATIC_RESULT.json'), 'review': info(ROOT / 'REVIEW_ZH.md'),
        'scope': 'No scientific function executed; this is a source/metadata artifact, not capture evidence'}
    dump(ROOT / 'ARCHIVE_BINDING.json', result)
    print(json.dumps(result, sort_keys=True))

if __name__ == '__main__':
    main()
