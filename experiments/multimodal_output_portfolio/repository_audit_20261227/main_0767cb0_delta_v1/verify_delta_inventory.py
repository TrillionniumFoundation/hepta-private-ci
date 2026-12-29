"""Extend the complete pinned inventory and verify every new-root Git tree."""
from pathlib import Path
from collections import Counter, defaultdict
import hashlib
import json
import gzip

ROOT = Path(__file__).resolve().parent
old = json.loads((ROOT.parent / 'root_repository_audit_recovered_v1/FULL_TREE_INVENTORY.json').read_text())
new = json.loads((ROOT / 'SUBTREE.original.json').read_text())
top = json.loads((ROOT / 'ROOT_TREE.original.json').read_text())
commit = json.loads((ROOT / 'COMMIT.original.json').read_text())
assert not new['truncated'] and not top['truncated']
assert commit['sha'] == '0767cb0774c4ef2829f6b432d2f503ae95d9851e'
assert commit['tree']['sha'] == top['sha'] == 'fc955c956935a851f9f5c59ebaa0520be9ffa6c6'
prefix = 'research/wsp_continuation_20261226_29b5'
rows = {r['path']: dict(r) for r in old['rows']}
assert prefix not in rows
old_top = {r['path']: r for r in old['rows'] if '/' not in r['path']}
new_top = {r['path']: r for r in top['tree']}
assert set(old_top) == set(new_top)
for name, row in new_top.items():
    if name != 'research':
        assert all(row[k] == old_top[name][k] for k in ('mode', 'type', 'sha')), name
    else:
        rows['research']['sha'] = row['sha']
rows[prefix] = {'path': prefix, 'mode': '040000', 'type': 'tree', 'sha': new['sha']}
source_pins = {}
for row in new['tree']:
    entry = {k: v for k, v in row.items() if k in ('path', 'mode', 'type', 'sha', 'size')}
    relative = entry['path']
    entry['path'] = prefix + '/' + relative
    assert entry['path'] not in rows
    rows[entry['path']] = entry
    if row['type'] == 'blob':
        data = (ROOT / 'new_sources' / relative).read_bytes()
        assert len(data) == row['size']
        assert hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest() == row['sha']
        source_pins[relative] = {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(), 'git_blob_sha': row['sha']}
assert len(source_pins) == 68
children = defaultdict(list)
for row in rows.values():
    parent = str(Path(row['path']).parent)
    children['' if parent == '.' else parent].append(row)
directories = {'': top['sha'], **{p: r['sha'] for p, r in rows.items() if r['type'] == 'tree'}}
verified = {}
for directory, expected in directories.items():
    entries = sorted(children[directory], key=lambda r: (Path(r['path']).name + ('/' if r['type'] == 'tree' else '')).encode())
    raw = b''.join(r['mode'].lstrip('0').encode() + b' ' + Path(r['path']).name.encode() + b'\0' + bytes.fromhex(r['sha']) for r in entries)
    actual = hashlib.sha1(b'tree ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
    assert actual == expected, directory
    verified[directory] = actual
types = Counter(r['type'] for r in rows.values())
summary = {
    'schema': 'hepta.complete-main-inventory-delta.v1',
    'commit': commit['sha'], 'root_tree': top['sha'],
    'previous_commit': old['summary']['commit'],
    'new_prefix': prefix, 'added_blobs': 68, 'added_directories': 9,
    'added_blob_bytes': sum(v['bytes'] for v in source_pins.values()),
    'changed_existing_blobs': 0, 'deleted_blobs': 0,
    'types': dict(types), 'unique_flat_entries': len(rows),
    'blob_bytes_from_Git_API': sum(r.get('size', 0) for r in rows.values() if r['type'] == 'blob'),
    'directory_objects_independently_recomputed': len(verified),
    'all_new_blobs_downloaded_and_git_identity_checked': True,
    'all_other_top_level_git_objects_unchanged': True,
    'complete_path_inventory': True,
    'whole_repository_every_line_semantic_audit_complete': False,
    'relevant_main_type_and_runtime_source_blobs_unchanged': True,
}
encoded = (json.dumps({'summary': summary, 'rows': sorted(rows.values(), key=lambda r: r['path'])}, ensure_ascii=False, separators=(',', ':')) + '\n').encode()
(ROOT / 'FULL_TREE_INVENTORY.json.gz').write_bytes(gzip.compress(encoded, compresslevel=9, mtime=0))
assert gzip.decompress((ROOT / 'FULL_TREE_INVENTORY.json.gz').read_bytes()) == encoded
(ROOT / 'INVENTORY_SUMMARY.json').write_text(json.dumps(summary, indent=2) + '\n')
(ROOT / 'NEW_SOURCE_IDENTITIES.json').write_text(json.dumps(source_pins, indent=2) + '\n')
(ROOT / 'DIRECTORY_IDENTITIES.json').write_text(json.dumps(verified, indent=2) + '\n')
print(json.dumps(summary))
