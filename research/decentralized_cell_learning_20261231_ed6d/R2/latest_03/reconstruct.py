"""Reconstruct the exact pinned inventory; no repository or science mutation."""
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parent
prior = root.parent / 'latest_1ca_reconstructed/TREE.jsonl'
rows = {entry['path']: entry for entry in map(json.loads, prior.read_text().splitlines())}
for change in json.loads((root / 'DELTA_FROM_1CA.json').read_text()):
    if change['after'] is None:
        del rows[change['path']]
    else:
        rows[change['path']] = change['after']
omit = set(json.loads((root / 'TREE_FIELD_PRESENCE.json').read_text())['omit_size'])
for path, entry in rows.items():
    if entry['type'] == 'tree':
        if path in omit:
            entry.pop('size', None)
        else:
            entry['size'] = None
out = ''.join(json.dumps(rows[key], ensure_ascii=False, separators=(',', ':')) + '\n'
              for key in sorted(rows, key=lambda value: value.encode('utf-8'))).encode('utf-8')
expected = json.loads((root / 'MANIFEST.json').read_text())
actual = {'bytes': len(out), 'sha256': hashlib.sha256(out).hexdigest()}
assert actual['bytes'] == expected['full_jsonl_bytes'], actual
assert actual['sha256'] == expected['full_jsonl_sha256'], actual
(root / 'TREE.jsonl').write_bytes(out)
(root / 'RECONSTRUCTION_RECEIPT.json').write_text(json.dumps({
    'schema': 'hepta.inventory-reconstruction.v1', 'source_commit': expected['commit'],
    'prior_commit': expected['prior_commit'], 'exact_original_identity': True,
    'science_runs': 0, **actual}, indent=2) + '\n')
print(json.dumps(actual))
