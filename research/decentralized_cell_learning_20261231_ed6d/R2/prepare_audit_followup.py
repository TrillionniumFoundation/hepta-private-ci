"""Prepare a new immutable audit follow-up without rerunning any experiment."""
from pathlib import Path
import gzip
import hashlib
import json

ROOT = Path(__file__).resolve().parent
PREFIX = 'research/decentralized_cell_learning_20261231_ed6d'
PARENT = '0c3c494108098d90db4766ec4d81baf7239bd2c1'
inventory = json.loads(gzip.decompress((ROOT / 'Hepta_Repository_Inventory_d532d363.json.gz').read_bytes()))
known = {row[3] for row in inventory['entries'] if row[2] == 'blob'}
records = []


def add(path, destination):
    raw = path.read_bytes()
    raw.decode('utf-8')
    blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
    records.append({'local_path': str(path), 'path': destination, 'bytes': len(raw),
                    'sha256': hashlib.sha256(raw).hexdigest(), 'git_blob': blob,
                    'known_remote_object': blob in known})


add(ROOT / 'Hepta_Decentralized_Learning_Audit_20261231_ZH.md', PREFIX + '/Hepta_Decentralized_Learning_Audit_20261231_ZH.md')
add(ROOT / 'README_UPDATED.md', PREFIX + '/README.md')
names = [
    'CURRENT_STATUS.json', 'LATEST_PROGRESS_AND_POWER_ZH.md',
    'Hepta_Main_Increment_7721ce6f.json', 'Hepta_Main_Increment_d532d363.json',
    'Hepta_Main_7721_Query_Proof.json', 'Hepta_Main_d532_Query_Proof.json',
    'Hepta_Main_7721_Changed_Files.json', 'Hepta_Main_d532_Changed_Files.json',
    'Hepta_Main_7721_to_d532_Compare.json', 'Hepta_Main_7721_Compare.json',
    'UPSTREAM_7721_FIXED_SOURCE_INDEX.json', 'UPSTREAM_D532_FIXED_SOURCE_INDEX.json',
    'LIBRARY_INVENTORY_7721_SAVE.json', 'LIBRARY_INVENTORY_D532_SAVE.json',
    'LIBRARY_SEQUENTIAL_AND_FIELD_COMPARISON.json', 'LIBRARY_CIRCUIT_GROWTH_SAVE.json',
    'LIBRARY_CI_EVENT_FINAL_SAVE.json', 'LIBRARY_REPORT_V6_SAVE.json',
    'SEQUENTIAL_USEFULNESS_ARCHIVE_RECEIPT.json', 'SAVED_VS_DIRECT_FIELDS_ARCHIVE_RECEIPT.json',
    'CIRCUIT_GROWTH_ARCHIVE_RECEIPT.json', 'ROOT_MODEL_ONLY_ROUTER_BOUNDARY.json',
    'HIA_ORIGINAL_STATUS_FOLLOWUP.json', 'R13_CONTENTS_BINARY_TRANSPORT_CHECK.json',
    'ci_event_identity_execution/PUBLICATION_RECEIPT.json',
    'ci_event_identity_execution/README_ZH.md',
    'ci_event_identity_execution/FINAL_BUNDLE_RECEIPT.json',
    'REPORT_R2_HEAD.md', 'REPORT_R2_TAIL.md', 'assemble_r2_report.py',
    'prepare_audit_followup.py',
]
for name in names:
    add(ROOT / name, PREFIX + '/R2/' + name)
for directory in ['sequential_usefulness', 'saved_vs_direct_fields', 'circuit_growth',
                  'upstream_sources/7721ce6f', 'upstream_sources/d532d363']:
    for path in sorted((ROOT / directory).rglob('*')):
        if path.is_file() and '__pycache__' not in path.parts:
            add(path, PREFIX + '/R2/' + str(path.relative_to(ROOT)))
assert len({r['path'] for r in records}) == len(records)
manifest = {'schema': 'hepta.audit-followup.publication.v1', 'parent': PARENT,
            'scope': 'Reviewed research, completed exact controls, fixed-source audit and actual publication receipts.',
            'new_science_or_native_runs_during_publication': 0,
            'production_activation': False, 'all_blockers_closed': False,
            'files': [{k: v for k, v in row.items() if k != 'local_path'} for row in records]}
manifest_path = ROOT / 'AUDIT_FOLLOWUP_MANIFEST.json'
manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
add(manifest_path, PREFIX + '/R2/AUDIT_FOLLOWUP_MANIFEST.json')
(ROOT / 'AUDIT_FOLLOWUP_ENTRIES.json').write_text(json.dumps(records, ensure_ascii=False, indent=2) + '\n')
batches = []
current = []
size = 0
for row in records:
    entry = {'path': row['path'], 'mode': '100644', 'type': 'blob'}
    if row['known_remote_object']:
        entry['sha'] = row['git_blob']
    else:
        entry['content'] = Path(row['local_path']).read_text()
    amount = len(json.dumps(entry, ensure_ascii=False).encode())
    if current and size + amount > 210000:
        batches.append(current)
        current, size = [], 0
    current.append(entry)
    size += amount
if current:
    batches.append(current)
(ROOT / 'AUDIT_FOLLOWUP_TREE_BATCHES.json').write_text(json.dumps(batches, ensure_ascii=False) + '\n')
print(json.dumps({'files': len(records), 'bytes': sum(r['bytes'] for r in records),
                  'known_remote_objects': sum(r['known_remote_object'] for r in records),
                  'batches': len(batches), 'parent': PARENT}))
