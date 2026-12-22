"""Bind the exact V93 overlay to unchanged repository formatting support."""
from pathlib import Path
import hashlib
import json
import zipfile

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / 'root_wsp_v92_continuation'
OUT = HERE / 'format_actual'
OUT.mkdir(exist_ok=False)
source = (OLD / 'format_publication_once.py').read_text()
assert hashlib.sha256(source.encode()).hexdigest() == '7d0a962b96bfd303535bf7649bbaa3909fca84536df1fc20513221876ae6eb24'
new = source.replace('wsp601614-v92-publication-format-20261220', 'wsp601614-v93-publication-format-20261220').replace('wsp-v92-actual-just-fmt-v1', 'wsp-v93-actual-just-fmt-v1')
assert new.count('wsp601614-v93-publication-format-20261220') == 1
(HERE / 'format_publication_once.py').write_text(new)
old_index = json.loads((OLD / 'format_actual/FORMAT_INPUT_MANIFEST.json').read_text())
mapping = json.loads((HERE / 'PUBLICATION_MAP.private.json').read_text())
canonical = old_index['canonical_report_path']
members, items = {}, []
with zipfile.ZipFile(OLD / 'format_actual/FORMAT_INPUTS.zip') as archive:
    for item in old_index['files']:
        if item['role'] != 'baseline':
            continue
        raw = archive.read(item['member'])
        assert (len(raw), hashlib.sha256(raw).hexdigest()) == (item['bytes'], item['sha256'])
        if item['path'] == canonical:
            raw = (OLD / 'publication_document' / Path(canonical).name).read_bytes()
            assert len(raw) == 62588 and hashlib.sha256(raw).hexdigest() == '7178a8509d317afc19b5731e86b9e743fae3b8b1dd9e3aafd091140f96a495ef'
        members[item['member']] = raw
        items.append({**item, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})
for item in mapping:
    raw = (HERE / 'publication_tree' / item['path']).read_bytes()
    assert (len(raw), hashlib.sha256(raw).hexdigest()) == (item['bytes'], item['sha256'])
    member = 'publication/' + item['path']
    assert member not in members
    members[member] = raw
    items.append({'member': member, 'path': item['path'], 'role': 'publication',
                  'bytes': len(raw), 'sha256': item['sha256']})
index = {'schema': 'wsp-v93-format-fixture-v1', 'canonical_report_path': canonical,
         'base_commit': '9d7ca3f8ad8ba3cb2064d35fa703a7a394c52c22', 'files': items}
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
assert len(raw) <= 8388608
freeze = {'bundle_bytes': len(raw), 'bundle_sha256': hashlib.sha256(raw).hexdigest(),
          'source_bytes': len(new.encode()), 'source_sha256': hashlib.sha256(new.encode()).hexdigest(),
          'members': len(members), 'publication_files': len(mapping),
          'unpacked_bytes': sum(map(len, members.values())),
          'only_source_changes': ['owned output root V92 to V93', 'result schema label V92 to V93'],
          'resource_and_validation_limits_unchanged': True, 'new_scientific_calls': 0}
(OUT / 'FORMAT_FREEZE.json').write_text(json.dumps(freeze, indent=2) + '\n')
print(json.dumps(freeze))
