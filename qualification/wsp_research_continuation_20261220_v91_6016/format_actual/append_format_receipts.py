"""Append actual format receipts without altering the frozen 98-file overlay."""
from pathlib import Path
import hashlib
import json

HERE = Path(__file__).resolve().parent
OUT = HERE / 'publication_tree'
PREFIX = 'qualification/wsp_research_continuation_20261220_v91_6016'
mapping_path = HERE / 'PUBLICATION_MAP.private.json'
entries = json.loads(mapping_path.read_text())
assert len(entries) == 98
for item in entries:
    raw = (OUT / item['path']).read_bytes()
    assert (len(raw), hashlib.sha256(raw).hexdigest()) == (item['bytes'], item['sha256'])
raw = (HERE / 'format_actual/RESULT.json').read_bytes()
assert len(raw) == 48236 and hashlib.sha256(raw).hexdigest() == '1afb5ccdf888d877d84d1a7d1ef4afaf96ecd229c87d86e9b6f0547c67dc4043'
result = json.loads(raw)
assert result['completed'] and result['publication_bytes_unchanged']
assert result['scientific_model_or_solver_calls'] == 0
assert len(result['commands']) == 6 and all(c['exit_code'] == 0 for c in result['commands'])
expected = {e['path']: (e['bytes'], e['sha256']) for e in entries}
observed = {e['path']: (e['bytes'], e['sha256']) for e in result['input_manifest']['files'] if e['role'] == 'publication'}
assert observed == expected
assert result['commands'][-1]['argv'][-1] == 'fmt'
validation = {
    'schema': 'hepta-wsp-v91-actual-format-root-validation-v1',
    'actual_job_id': '1a29de17257-d253-a810',
    'actual_result_bytes': len(raw),
    'actual_result_sha256': hashlib.sha256(raw).hexdigest(),
    'all_98_frozen_publication_files_bound_to_actual_input_manifest': True,
    'publication_bytes_unchanged_after_actual_just_fmt': True,
    'all_6_commands_exit_zero': True,
    'actual_command': 'just fmt',
    'actual_cwd_endswith': '/checkout/codex-rs',
    'full_repository_checkout': False,
    'scope': result['scope_note'],
    'scientific_model_or_solver_calls': 0,
    'post_command_additions': 'Only the actual receipt, source, this validation, and final inventory are added after formatting. The original 98 files and their original manifest remain exact.',
}
vp = HERE / 'format_actual/ROOT_VALIDATION.json'
vp.write_text(json.dumps(validation, ensure_ascii=False, indent=2) + '\n')


def add(source, name):
    raw = source.read_bytes()
    target = PREFIX + '/' + name
    assert target not in {e['path'] for e in entries}
    destination = OUT / target
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open('xb') as stream:
        stream.write(raw)
    entries.append({'path': target, 'source': str(source), 'bytes': len(raw),
                    'sha256': hashlib.sha256(raw).hexdigest(),
                    'git_blob': hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()})


for name in ('RESULT.json', 'ROOT_VALIDATION.json', 'FORMAT_FREEZE.json'):
    add(HERE / 'format_actual' / name, 'format_actual/' + name)
for name in ('format_publication_once.py', 'append_format_receipts.py'):
    add(HERE / name, 'format_actual/' + name)
manifest = {
    'schema': 'hepta-wsp-v91-final-publication-inventory-v1',
    'base_commit': '8e7ba89d49651004a3def80b6dc7190bf0cc3501',
    'base_tree': 'e86628110e888de77c3d64afa8cbafefa6d80000',
    'frozen_scientific_overlay_files': 98,
    'files_excluding_this_manifest': len(entries),
    'bytes_excluding_this_manifest': sum(e['bytes'] for e in entries),
    'files': [{k: v for k, v in e.items() if k != 'source'} for e in sorted(entries, key=lambda x: x['path'])],
    'science_rerun': False,
}
mp = HERE / 'FINAL_PUBLICATION_MANIFEST.json'
mp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
add(mp, 'FINAL_PUBLICATION_MANIFEST.json')
mapping_path.write_text(json.dumps(entries, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({'files': len(entries), 'bytes': sum(e['bytes'] for e in entries),
                  'final_manifest_sha256': hashlib.sha256(mp.read_bytes()).hexdigest(),
                  'format_input_binding': True}))
