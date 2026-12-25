"""Append actual format evidence without changing the frozen 175-file overlay."""
from pathlib import Path
import hashlib
import json

HERE = Path(__file__).resolve().parent
OUT = HERE / 'publication_tree'
PREFIX = 'qualification/wsp_research_continuation_20261220_v93_6016'
map_path = HERE / 'PUBLICATION_MAP.private.json'
entries = json.loads(map_path.read_text())
assert len(entries) == 175
for entry in entries:
    raw = (OUT / entry['path']).read_bytes()
    assert (len(raw), hashlib.sha256(raw).hexdigest()) == (entry['bytes'], entry['sha256'])
raw = (HERE / 'format_actual/RESULT.json').read_bytes()
assert len(raw) == 81799 and hashlib.sha256(raw).hexdigest() == '45a7b4c69988400d9ea59ea9433c38d81ed3147851afd471dfc5fa8422a49a96'
result = json.loads(raw)
assert result['completed'] and result['publication_bytes_unchanged']
assert result['scientific_model_or_solver_calls'] == 0
assert len(result['commands']) == 6 and all(c['exit_code'] == 0 for c in result['commands'])
assert result['commands'][-1]['argv'] == ['/home/qian-qi/.cargo/bin/just', 'fmt']
assert {e['path']: (e['bytes'], e['sha256']) for e in entries} == {
    e['path']: (e['bytes'], e['sha256']) for e in result['input_manifest']['files'] if e['role'] == 'publication'}
control = json.loads((HERE / 'format_actual/CONTROL_RECEIPTS.private.json').read_text())
assert control['status']['state'] == 'succeeded' and control['status']['exit_code'] == 0
assert not control['status']['timed_out'] and control['status']['output_complete']
validation = {
    'schema': 'hepta-wsp-v93-actual-format-root-validation-v1',
    'actual_job_id': '1a29e7e1efc-d253-b664',
    'actual_result_bytes': len(raw), 'actual_result_sha256': hashlib.sha256(raw).hexdigest(),
    'all_175_frozen_files_bound_to_actual_input': True, 'all_6_commands_exit_zero': True,
    'authoritative_process_exit_code': 0, 'actual_command': 'just fmt',
    'publication_bytes_unchanged': True, 'full_repository_checkout': False,
    'scope': result['scope_note'], 'scientific_calls': 0,
    'controller_wall_seconds': result['wall_seconds'],
    'controller_own_CPU_seconds': result['controller_cpu_seconds'],
    'transport_initial_invalid_request': {
        'reason': 'first chunk omitted mandatory expected_version; server returned INVALID_ARGUMENT',
        'corrected_argument': 'expected_version=absent, create-only',
        'same_upload_id': True, 'scientific_or_format_replay': False,
        'original_response_preserved_privately': True},
    'post_command_additions': 'Only actual receipts, preparation/validation sources and final inventory; all175 frozen files remain exact.',
}
validation_path = HERE / 'format_actual/ROOT_VALIDATION.json'
with validation_path.open('x') as stream:
    json.dump(validation, stream, ensure_ascii=False, indent=2)
    stream.write('\n')


def add(source, name):
    raw = source.read_bytes()
    target = PREFIX + '/' + name
    assert target not in {e['path'] for e in entries}
    dest = OUT / target
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open('xb') as stream:
        stream.write(raw)
    entries.append({'path': target, 'source': str(source), 'bytes': len(raw),
                    'sha256': hashlib.sha256(raw).hexdigest(),
                    'git_blob': hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()})


for name in ['RESULT.json', 'ROOT_VALIDATION.json', 'FORMAT_FREEZE.json']:
    add(HERE / 'format_actual' / name, 'format_actual/' + name)
for name in ['format_publication_once.py', 'prepare_format_fixture_v93.py', 'append_format_receipts_v93.py']:
    add(HERE / name, 'format_actual/' + name)
manifest = {
    'schema': 'hepta-wsp-v93-final-publication-inventory-v1',
    'base_commit': '9d7ca3f8ad8ba3cb2064d35fa703a7a394c52c22',
    'base_tree': '07e702f7cf909f835edb689d05bc59a2848fbc1c',
    'public_repository': True, 'private_original_archives_published': False,
    'frozen_overlay_files': 175, 'files_excluding_this_manifest': len(entries),
    'bytes_excluding_this_manifest': sum(e['bytes'] for e in entries),
    'files': [{k: v for k, v in e.items() if k != 'source'} for e in sorted(entries, key=lambda e: e['path'])],
    'scientific_rerun': False,
}
path = HERE / 'FINAL_PUBLICATION_MANIFEST.json'
with path.open('x') as stream:
    json.dump(manifest, stream, ensure_ascii=False, indent=2)
    stream.write('\n')
add(path, 'FINAL_PUBLICATION_MANIFEST.json')
map_path.write_text(json.dumps(entries, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({'files': len(entries), 'bytes': sum(e['bytes'] for e in entries),
                  'final_manifest_sha256': hashlib.sha256(path.read_bytes()).hexdigest()}))
