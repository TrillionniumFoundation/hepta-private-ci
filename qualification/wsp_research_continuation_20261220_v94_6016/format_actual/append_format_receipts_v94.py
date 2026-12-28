"""Append actual format evidence without changing the frozen 139-file overlay."""
from pathlib import Path
import hashlib
import json

HERE = Path(__file__).resolve().parent
OUT = HERE / 'publication_tree'
PREFIX = 'qualification/wsp_research_continuation_20261220_v94_6016'
map_path = HERE / 'PUBLICATION_MAP.private.json'
entries = json.loads(map_path.read_text())
assert len(entries) == 139
for entry in entries:
    raw = (OUT / entry['path']).read_bytes()
    assert (len(raw), hashlib.sha256(raw).hexdigest()) == (entry['bytes'], entry['sha256'])
raw = (HERE / 'format_actual/RESULT.json').read_bytes()
assert len(raw) == 65583 and hashlib.sha256(raw).hexdigest() == '7f287096be0341ad3971776a18d8a34f3b9dc10a224d2c49961472cff22aae71'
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
    'schema': 'hepta-wsp-v94-actual-format-root-validation-v1',
    'actual_job_id': '1a29ecd1eb3-d253-bd69',
    'actual_result_bytes': len(raw), 'actual_result_sha256': hashlib.sha256(raw).hexdigest(),
    'all_139_frozen_files_bound_to_actual_input': True, 'all_6_commands_exit_zero': True,
    'authoritative_process_exit_code': 0, 'actual_command': 'just fmt',
    'publication_bytes_unchanged': True, 'full_repository_checkout': False,
    'scope': result['scope_note'], 'scientific_calls': 0,
    'controller_wall_seconds': result['wall_seconds'],
    'controller_own_CPU_seconds': result['controller_cpu_seconds'],
    'read_only_recovery_failure': {
        'reason': 'second RESULT chunk SSH connection closed; original error retained privately',
        'recovery': 'same fixed version and offset read again, complete SHA matched',
        'scientific_or_format_replay': False},
    'post_command_additions': 'Only actual receipts, preparation/validation sources and final inventory; all139 frozen files remain exact.',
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
for name in ['format_publication_once.py', 'prepare_format_fixture_v94.py', 'append_format_receipts_v94.py']:
    add(HERE / name, 'format_actual/' + name)
manifest = {
    'schema': 'hepta-wsp-v94-final-publication-inventory-v1',
    'base_commit': '8dfcedc2f4fc5dc19a04590c583505463b018399',
    'base_tree': '2575750c8015bb8571f16a8de135b84d8df118dc',
    'public_repository': True, 'private_original_archives_published': False,
    'frozen_overlay_files': 139, 'files_excluding_this_manifest': len(entries),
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
