"""Metadata/source-only selector preparation; no H/Git or candidate execution."""
import base64
import hashlib
import json
from pathlib import Path
import re
import subprocess

W = Path('/workspace/scratch/29c21622cfa1')
OUT = W / 'repo_audit_n7_selector_binding_v1'
P = W / 'hepta-private-ci/experiments/multimodal_output_portfolio/prospective_modal4_20261227'
E = P / 'checkpoint_export_actual_v2'
S = W / 'root_n7_cpu_port_v1/candidate_v2/frozen_source'
checks = []


def pin(path):
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def save(name, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    with (OUT / name).open('xb') as f:
        f.write(raw)
    return pin(OUT / name)


def load(path):
    return json.loads(path.read_bytes())


def tool_value(path):
    data = load(path)
    if not isinstance(data, dict) or 'content' not in data:
        return data
    if data.get('isError') is True:
        raise ValueError('Saved tool error: ' + str(path))
    texts = [r['text'] for r in data['content'] if r.get('type') == 'text']
    if len(texts) != 1:
        raise ValueError('Expected one original text object: ' + str(path))
    return json.loads(texts[0])


def check(name, ok):
    checks.append({'name': name, 'passed': bool(ok)})


# Filename inventory only. No corpus-wide content search or archive scan.
proc = subprocess.run(['rg', '--files', '-uu', '-g', '!**/.git/**'], cwd=W,
                      stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=20)
names = proc.stdout.decode().splitlines()
matched = sorted(n for n in names if re.search(r'transport|receiver|checkpoint', n, re.I))
specific = sorted(n for n in names if re.search(
    r'checkpoint_desktop_transport|receive_checkpoint|receiver|checkpoint_transport_v1r1', n, re.I))
expected_missing = [
    W / 'root_checkpoint_desktop_transport_actual_v1',
    P / 'checkpoint_desktop_transport_actual_v1',
    W / 'verify_checkpoint_desktop_transport472.py',
]
save('FILENAME_SEARCH.json', {
    'schema': 'repo-audit.n7.selector-filename-inventory.v1',
    'command': ['rg', '--files', '-uu', '-g', '!**/.git/**'],
    'working_directory': str(W), 'all_filename_count': len(names),
    'matching_filename_count': len(matched), 'matching_filenames': matched,
    'specific_receiver_filename_matches': specific,
    'expected_prior_paths': [{'path': str(x), 'exists': x.exists()} for x in expected_missing],
    'content_search_of_large_JSON_or_private_data': False,
    'claim_scope': 'This current workspace and checked-out published filenames only; not a remote nonexistence claim.',
})

cache_path = P / 'cpu_encoder_v1/source_peer_and_recovery/stage472/SURVIVING_CACHE.json'
cache = load(cache_path)
history = cache['retained']['stage472_v2_offline_plan']
transport_history = history['transport_boundary']
transport_addition = next(x for x in history['additions'] if x['name'] == 'checkpoint_desktop_transport')
check('historical_receiver_job', transport_history['normal_job'] == '1a2b790494a-d253-3db68')
check('historical_freeze', transport_history['freeze'] == 'a43b7cbc0cdc41e49a356c55885228ee2292c1c3e07b73852726c0a6108f99b9')
save('DESKTOP_RECEIVER_EVIDENCE_GAP.json', {
    'schema': 'repo-audit.n7.desktop-receiver-evidence-gap.v1',
    'historical_summary_original': pin(cache_path),
    'historical_report_only': transport_history,
    'missing_index_handoff_historical_identities': transport_addition,
    'current_actual_START_STATUS_receipt_bodies_located': False,
    'desktop_actual_staged_root': None,
    'desktop_actual_transport_receipt': None,
    'no_remote_nonexistence_or_failed_transport_claim': True,
    'template_does_not_establish_actual_installation': True,
    'safe_selector_admission_complete': False,
})

# Recover exact already-returned 2,136-byte public plan from one original tool chunk.
plan_chunk_path = W / 'root_n7_public_plan_actual_v1/chunks/PREPARATION_PLAN.json_000000.original.json'
plan_info_path = W / 'root_n7_public_plan_actual_v1/remote_info/PREPARATION_PLAN.json.original.json'
chunk, info = tool_value(plan_chunk_path), tool_value(plan_info_path)
plan_raw = base64.b64decode(chunk['data_base64'], validate=True)
plan_sha = hashlib.sha256(plan_raw).hexdigest()
check('actual_plan_complete_original_chunk', len(plan_raw) == 2136 == chunk['size'] == chunk['next_offset']
      and chunk['offset'] == 0 and chunk['eof'] is True)
check('actual_plan_full_identity', plan_sha == chunk['chunk_sha256'] == info['sha256'] ==
      'c11fb2349a1cefd9e9118669e96d4449f7e1dbd4c049a8a48854620256bd9141')
check('actual_plan_path_version', chunk['path'] == info['path'] and chunk['version'] == info['version'])
with (OUT / 'PREPARATION_PLAN.original.json').open('xb') as f:
    f.write(plan_raw)
plan = json.loads(plan_raw)
canonical = json.dumps(plan['value'], sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False).encode('ascii')
check('actual_plan_value_digest', hashlib.sha256(canonical).hexdigest() == plan['identity'])
plan_status_path = W / 'root_n7_public_plan_actual_v1/NORMAL_STATUS.original.json'
plan_status = tool_value(plan_status_path)
check('actual_plan_job_success', plan_status['job_id'] == '1a2b8648098-49c7-b5'
      and plan_status['state'] == 'succeeded' and plan_status['exit_code'] == 0
      and plan_status['output_complete'] is True and plan_status['output_durable'] is True)
save('ACTUAL_PLAN_METADATA.json', {
    'schema': 'repo-audit.n7.actual-plan-metadata.v1',
    'host': 'rog', 'job_id': plan_status['job_id'],
    'remote_plan': {'path': chunk['path'], 'bytes': len(plan_raw), 'sha256': plan_sha},
    'remote_version': info['version'], 'value_identity': plan['identity'],
    'local_exact_original': pin(OUT / 'PREPARATION_PLAN.original.json'),
    'original_chunk': pin(plan_chunk_path), 'original_file_info': pin(plan_info_path),
    'normal_status_original': pin(plan_status_path),
    'only_plan_original_and_status_checked_here': True,
    'no_new_prepare_execution': True,
})
save('SELECTOR_PUBLICATION_EXTRA_FIELDS.json', {
    'prospective_plan_identity': plan['identity'],
    'prospective_encoder_lock': plan['value']['encoder_lock'],
})

# Original exporter normal and products. Destination filenames remain unresolved.
normal_names = {'request': 'NORMAL_REQUEST.actual.json', 'start': 'START.original.tool.json',
                'status': 'STATUS.latest.tool.json', 'logs': 'LOGS.latest.tool.json'}
normal_objects = {k: tool_value(E / name) for k, name in normal_names.items()}
request, start, status, logs = (normal_objects[k] for k in ('request', 'start', 'status', 'logs'))
job = start['job']
check('exporter_normal_identity', job['id'] == status['job_id'] == logs['job_id'] == '1a2b742e59a-d253-3d4b6')
check('exporter_normal_key', job['idempotency_key'] == request['idempotency_key'] ==
      'ndu-modal4-checkpoint-export-first-29c21622-20261226-v2')
check('exporter_normal_success', status['state'] == 'succeeded' and status['exit_code'] == 0
      and status['output_complete'] is True and status['output_durable'] is True)
args = request['args']
arg = lambda name: args[args.index(name) + 1]
export_root = arg('--output')
receipt_path = E / 'export_originals/first_checkpoint_export_v2.RECEIPT.json'
receipt = load(receipt_path)
result_path = E / 'export_originals/EXPORT_RESULT.json'
freeze_path = E / 'export_originals/MODEL_FREEZE.proposed.json'
freeze = load(freeze_path)
check('exporter_freeze_matches_actual_plan', freeze['identity'] == plan['value']['model_freeze_identity'])
archive = receipt['archive']['archive_record']
check('exporter_original_archive_identity', archive == {
    'bytes': 16544849, 'sha256': '562be4437d2a7459cd51b827daaf43cea5b46ca24c441ffeff0afb258f592235'})
for role in ('stdout', 'stderr'):
    stream = logs[role]
    raw = bytes.fromhex(stream['bytes_hex'])
    check('exporter_full_log:' + role, stream['offset'] == 0 and stream['eof'] is True
          and len(raw) == stream['next_offset'] == status['log_bytes'][role]['stored']
          == status['log_bytes'][role]['seen'])
normal_pins = {k: dict(pin(E / name), destination_path=None) for k, name in normal_names.items()}
products = {}
for role, local, original in (
    ('result', result_path, export_root + '/EXPORT_RESULT.json'),
    ('model_freeze', freeze_path, export_root + '/MODEL_FREEZE.proposed.json'),
    ('receipt', receipt_path, export_root + '.RECEIPT.json'),
):
    p = pin(local)
    products[role] = {'local_original': p,
                      'original_ROG': {'path': original, 'bytes': p['bytes'], 'sha256': p['sha256']},
                      'desktop_actual_path': None}
products['archive'] = {'original_ROG': {'path': export_root + '.original.zip', **archive},
                       'desktop_actual_path': None,
                       'full_archive_not_reread_by_this_metadata_review': True}
save('EXPORTER_KNOWN_PINS.json', {
    'schema': 'repo-audit.n7.selector-original-exporter-pins.v1',
    'original_root': export_root, 'job_id': job['id'], 'normal_key': request['idempotency_key'],
    'published_commit': arg('--published-commit'),
    'source_manifest_sha256': arg('--source-manifest'),
    'model_freeze_identity': freeze['identity'], 'normal_originals': normal_pins,
    'products': products,
    'desktop_original_bytes_staging_not_established_here': True,
    'source_normal_full_streams_checked': True,
})

template_path = P / 'windows_producer_v2/templates/ROOT_BINDING_select.template.json'
template = load(template_path)
codec_input = load(S / 'dependencies/window/source/vendor_window/CODEC_INPUT_original.json')
check('annotation_metadata_exact_original_source_pins', template['annotations'] == codec_input['window_input']['annotations'])
save('ANNOTATION_METADATA_ONLY.json', {
    'schema': 'repo-audit.n7.selector-annotation-metadata.v1',
    'source': pin(S / 'dependencies/window/source/vendor_window/CODEC_INPUT_original.json'),
    'pins': template['annotations'],
    'target_or_annotation_bytes_opened': False,
    'current_desktop_availability_not_observed': True,
})
save('METADATA_CHECKS.json', {
    'schema': 'repo-audit.n7.selector-metadata-checks.v1',
    'passed': all(row['passed'] for row in checks), 'checks': checks,
    'H_calls': 0, 'Git_calls': 0, 'candidate_calls': 0,
    'CSV_media_model_target_reads_or_calls': 0,
    'transport_or_selection_runs': 0,
    'source_only_metadata_script': True,
})
print(json.dumps({'passed': all(r['passed'] for r in checks), 'checks': len(checks),
                  'actual_plan_identity': plan['identity'],
                  'desktop_receiver_originals_found': False,
                  'exporter_job': job['id']}, sort_keys=True))
raise SystemExit(0 if all(r['passed'] for r in checks) else 1)
