"""Bind V94 to exact support at its actual Git parent, without model work."""
from pathlib import Path
import hashlib
import json
import zipfile

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / 'root_wsp_v93_continuation'
OUT = HERE / 'format_actual'
OUT.mkdir(exist_ok=False)
mapping = json.loads((HERE / 'PUBLICATION_MAP.private.json').read_text())
canonical = 'qualification/wsp_current_checkpoint_study_20261218_6016/Hepta_Weight_Space_Programming_Research_20261218_ZH.md'
supports = json.loads((HERE / 'FETCHED_FORMAT_SUPPORT.private.json').read_text())
expected = {
    'AGENTS.md': (22519, 'c3f80e8386eb170b00af1e21de40d770c4941e464915687e728e2d14a7e79480'),
    'justfile': (7838, '74f869224eba12fc4212b043428e7f5b35b551d26f5b06161c25d8aca525f124'),
    'scripts/format.py': (18117, '40078eb696c3a4ca278c308de5d5ea80644db50b367da5d0d6dec3fe31a6dab5'),
    'scripts/just-shell.py': (2030, '444d6b328d44abf6453b77b6acce2a0c881fc162ff30b20f352c85067797fbe9'),
}
assert {s['path'] for s in supports} == set(expected)
members, items = {}, []


def add(path, role, raw, pin):
    assert (len(raw), hashlib.sha256(raw).hexdigest()) == pin, path
    member = role + '/' + path
    assert member not in members
    members[member] = raw
    items.append({'member': member, 'path': path, 'role': role,
                  'bytes': len(raw), 'sha256': pin[1]})


for s in supports:
    add(s['path'], 'baseline', s['content'].encode(), expected[s['path']])
add(canonical, 'baseline', (OLD / 'publication_document' / Path(canonical).name).read_bytes(),
    (69821, '752e0b9fef02d50f9824a54a3e207727ce1fab42a0a8350a7a301b562c2e1a87'))
for item in mapping:
    add(item['path'], 'publication', (HERE / 'publication_tree' / item['path']).read_bytes(),
        (item['bytes'], item['sha256']))
index = {'schema': 'wsp-v94-format-fixture-v1', 'canonical_report_path': canonical,
         'base_commit': '8dfcedc2f4fc5dc19a04590c583505463b018399', 'files': items}
index_raw = (json.dumps(index, sort_keys=True, indent=2) + '\n').encode()
(OUT / 'FORMAT_INPUT_MANIFEST.json').write_bytes(index_raw)
members['FORMAT_INPUT_MANIFEST.json'] = index_raw
assert len(members) < 250 and sum(map(len, members.values())) < 16777216
with zipfile.ZipFile(OUT / 'FORMAT_INPUTS.zip', 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
    for name, raw in sorted(members.items()):
        info = zipfile.ZipInfo(name, date_time=(2026, 12, 20, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = 0o100600 << 16
        archive.writestr(info, raw)
raw = (OUT / 'FORMAT_INPUTS.zip').read_bytes()
source = (HERE / 'format_publication_once.py').read_bytes()
assert len(raw) <= 8388608
freeze = {'bundle_bytes': len(raw), 'bundle_sha256': hashlib.sha256(raw).hexdigest(),
          'source_bytes': len(source), 'source_sha256': hashlib.sha256(source).hexdigest(),
          'members': len(members), 'publication_files': len(mapping),
          'unpacked_bytes': sum(map(len, members.values())),
          'only_controller_source_changes': ['owned output root V93 to V94', 'result schema V93 to V94'],
          'all4_support_files_freshly_read_at_actual_parent': True,
          'resource_and_validation_limits_unchanged': True, 'new_scientific_calls': 0}
(OUT / 'FORMAT_FREEZE.json').write_text(json.dumps(freeze, indent=2) + '\n')
print(json.dumps(freeze))
