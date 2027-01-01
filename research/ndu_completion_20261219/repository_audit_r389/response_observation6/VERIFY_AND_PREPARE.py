from pathlib import Path
import csv
import hashlib
import io
import json

ROOT = Path('/workspace/scratch/282018167c22')
OUT = ROOT / 'r389_audit_acceptance'
REPO_PREFIX = 'research/ndu_completion_20261219/repository_audit_r389/response_observation6/'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def oid(data):
    return hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()

def exact(path, size, digest, blob):
    raw = path.read_bytes()
    assert (len(raw), sha(raw), oid(raw)) == (size, digest, blob), str(path)
    return raw

packet_raw = exact(OUT / 'RESPONSE_OBSERVATION6.original.json', 122545,
    '9386aea1fd11ac1da021b385433d0a56830c6ded0173061c3f3be9bfd8d6bafe',
    '9bad92cf92bf1ca7f56b4717f0777af761c94f54')
before_raw = exact(ROOT / 'r388_audit_acceptance/AFTER_1936.original.json', 331109,
    '6bd00bb752876f0d7abee93d4c5e0216ef700228ddb34f937f4609bff1ff4437',
    'c5b78c8d7d6b218784073aa2b4561e8bb81fe1bc')
after_raw = exact(OUT / 'AFTER_1930.original.json', 330226,
    '84f43ef1dea41f083efbc097c8484961c59079f96b715a6119614cf459a05f3a',
    'f4e9b0e9078802e590ca39b5a85d67f3cc57e481')
packet = json.loads(packet_raw)
members = {}
for row in packet['files']:
    name = row['filename']
    assert name not in members and '..' not in Path(name).parts
    raw = row['content'].encode('utf-8')
    assert (len(raw), sha(raw)) == (row['bytes'], row['sha256']), name
    members[name] = raw
assert len(members) == 26
ledger = json.loads(members['FULL_TEXT_SOURCE_LEDGER.json'])
delta = json.loads(members['EXACT_DELTA.json'])
before, after = json.loads(before_raw), json.loads(after_raw)
removed = delta['removed_rows']
assert len(before) == 1936 and len(after) == 1930 and len(removed) == len(ledger) == 6
assert len({r['path'] for r in before}) == 1936
assert len({r['path'] for r in after}) == 1930
assert len({r['path'] for r in removed}) == 6
assert [r for r in before if r['path'] not in {r['path'] for r in removed}] == after
assert [r for r in before if r['path'] in {r['path'] for r in removed}] == removed
source_bytes = 0
source_lines = 0
for row in ledger:
    raw = members['source/' + row['path']]
    assert (len(raw), sha(raw), oid(raw)) == (row['bytes'], row['sha256'], row['blob'])
    lines = raw.decode().splitlines()
    assert len(lines) == row['lines']
    next_line = 1
    for start, end in row['read_segments_inclusive']:
        assert start == next_line and start <= end
        next_line = end + 1
    assert next_line == len(lines) + 1
    assert members[row['note']]
    source_bytes += len(raw)
    source_lines += len(lines)
assert (source_bytes, source_lines) == (59827, 1511)
csv_rows = list(csv.DictReader(io.StringIO(members['FULL_TEXT_RANGES.csv'].decode())))
assert len(csv_rows) == 7
for row in ledger:
    ranges = [r for r in csv_rows if r['path'] == row['path']]
    assert [[int(r['start_line']), int(r['end_line'])] for r in ranges] == row['read_segments_inclusive']
    assert ranges[-1]['eof'] == 'True'
    assert all(r['blob'] == row['blob'] and int(r['bytes']) == row['bytes'] and r['sha256'] == row['sha256'] for r in ranges)
review = {
    'schema': 'ndu.repository.root-acceptance.v1', 'status': 'PASS',
    'fixed_baseline': '85f378d4738b655294ff3b31647a2817ba87232c',
    'packet_git_blob': oid(packet_raw), 'packet_bytes': len(packet_raw), 'packet_sha256': sha(packet_raw),
    'all_members_checked': 26, 'source_git_objects_checked': 6,
    'full_source_bytes': source_bytes, 'full_source_lines': source_lines,
    'review_basis': 'Delegated full-file semantic reads and full notes; root full six notes, evidence report, event_mapping.rs and prompt_debug.rs, metadata 398-443 and 521-620, and retained SessionIo support ranges.',
    'root_did_not_reread_all_1511_source_lines': True,
    'ordered_full_field_delta_checked': True, 'remaining_parent_blob': oid(before_raw),
    'remaining_after_blob': oid(after_raw), 'accepted_before': 1962, 'accepted_after': 1968,
    'remaining_before': 1936, 'remaining_after': 1930, 'fixed_denominator': 3898,
    'support_or_exported_module_extra_credit': 0, 'main_identity_extra_credit': 0,
    'observed_main_from_agent': 'e336fc408c75453cd1f33fc5e8ca0b0b34c4896b',
    'main_observation_scope': 'Ten fixed paths; not a recursive current-main audit or a merge of research fixes.',
    'findings': ['Typed image/audio URLs are mapped to visible items; these files do not decode natural media or invoke an encoder/HCSN/NDU.',
                 'Transport metadata is not a physical cost ledger.',
                 'Prompt debug has a real CLI/session caller; inspected SessionIo absorbs its only returned shutdown submission error, so the proposed error-masking report is not established.',
                 'Reserved-key filtering and separate metadata validation require caller-specific review; no unsupported defect is asserted.'],
    'rust_test_runs': 0, 'h_calls': 0, 'model_or_provider_calls': 0,
    'library_file_id': 'libfile_fde3_f-9e37d7b660b08191a0e2beb5d5d6acae_8da960a3c0b48191a74898256d846263',
}
review_raw = (json.dumps(review, ensure_ascii=False, indent=2) + '\n').encode()
(OUT / 'ROOT_ACCEPTANCE.json').write_bytes(review_raw)
files = []
def add(name, raw):
    files.append({'path': REPO_PREFIX + name, 'text': raw.decode(), 'git_blob': oid(raw)})
wrapper = {'bytes': len(packet_raw), 'sha256': sha(packet_raw), 'git_blob': oid(packet_raw), 'original_utf8': packet_raw.decode()}
add('COMPLETE_PACKET.original.json', (json.dumps(wrapper, ensure_ascii=False, separators=(',', ':')) + '\n').encode())
add('REMAINING_1930.original.json', after_raw)
add('ROOT_ACCEPTANCE.json', review_raw)
add('VERIFY_AND_PREPARE.py', Path(__file__).read_bytes())
for row in ledger:
    add(row['note'], members[row['note']])
add('SOURCE_JOIN_AND_COUNTEREVIDENCE.md', members['SOURCE_JOIN_AND_COUNTEREVIDENCE.md'])
plan = {'label': 'response_observation6_acceptance',
        'parent': 'f323bac23671a7177a74fcce5cf512336fa221b1',
        'message': 'audit: accept six response observation sources and exact 1930-file remainder',
        'files': files}
(OUT / 'PUBLICATION_PLAN.json').write_text(json.dumps(plan, ensure_ascii=False) + '\n')
print(json.dumps({'status': 'PASS', 'accepted': 1968, 'remaining': 1930,
    'files': len(files), 'publication_lines': sum(f['text'].count('\n') for f in files),
    'plan_chars': len(json.dumps(plan, ensure_ascii=False) + '\n')}, ensure_ascii=False))
