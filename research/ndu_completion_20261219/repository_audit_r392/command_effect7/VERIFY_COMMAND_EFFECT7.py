from pathlib import Path
import base64
import gzip
import hashlib
import json

ROOT = Path('/workspace/scratch/282018167c22')
SOURCE = ROOT / 'ndu_r386_command_effect7_audit_v1'
OUT = Path(__file__).parent
BASE = '85f378d4738b655294ff3b31647a2817ba87232c'
PREFIX = 'research/ndu_completion_20261219/repository_audit_r392/command_effect7/'


def pin(raw):
    return (len(raw), hashlib.sha256(raw).hexdigest(),
            hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest())


def checked(path, expected):
    raw = path.read_bytes()
    assert pin(raw) == expected, str(path)
    return raw


packet = checked(SOURCE / 'COMMAND_EFFECT7.packet.json', (
    591657, '7edba323a6d8b8af4828da649f82784daa3942598fd2b9ba05f2e01020afdc88',
    '3a8960775e0f9a29ce1773cf679052092ea62e09'))
before_raw = checked(ROOT / 'r391_audit_acceptance/AFTER_1921.original.json', (
    328735, '546ba98b3cb2b46e9e1cde6375dbed1093a21c6b31403ae7d961a1db57f81c0c',
    '9e1dc1aba307bc1c3df94d688b58e2c2545b3357'))
after_raw = checked(SOURCE / 'REMAINING_AFTER.json', (
    327692, '1ab1d7e4f489705e99331764b3f7e6644f0500ab609d9c4913e7740ad35f530f',
    'cd41566e1fd34e6b58687f12d7a49a89e90e948b'))
members = {}
for item in json.loads(packet)['files']:
    name, raw = item['filename'], item['content'].encode()
    assert name not in members and not Path(name).is_absolute() and '..' not in Path(name).parts
    assert pin(raw)[:2] == (item['bytes'], item['sha256']), name
    local = SOURCE / name
    if local.exists():
        assert local.read_bytes() == raw, name
    members[name] = raw
assert len(members) == 27
before, after = json.loads(before_raw), json.loads(after_raw)
scope = json.loads(members['READ_SCOPE.json'])
delta = json.loads(members['CANONICAL_DELTA.json'])
assert scope['baseline'] == delta['baseline'] == BASE
removed = delta['added_full_read']
paths = {row['path'] for row in removed}
assert len(removed) == len(paths) == len(scope['canonical']) == 7
assert len(before) == 1921 and len(after) == 1914
assert len({r['path'] for r in before}) == len(before)
assert len({r['path'] for r in after}) == len(after)
assert [r for r in before if r['path'] not in paths] == after
assert {r['path']: r for r in before if r['path'] in paths} == {r['path']: r for r in removed}
identities = json.loads(members['SOURCE_IDENTITIES.json'])
assert len(identities) == 15
by_name = {r['filename']: r for r in identities}
assert len(by_name) == 15
for row in identities:
    raw = members[row['filename']]
    assert pin(raw) == (row['bytes'], row['sha256'], row['git_blob'])
    assert len(raw.decode().splitlines()) == row['lines']
total_bytes = total_lines = 0
for row in scope['canonical']:
    identity = by_name['originals/' + row['path']]
    assert (row['sha'], row['size'], row['eof']) == (
        identity['git_blob'], identity['bytes'], identity['lines'])
    assert row['full_source_read'] is True
    cursor = 1
    for lo, hi in row['ranges']:
        assert lo == cursor and lo <= hi
        cursor = hi + 1
    assert cursor == row['eof'] + 1
    total_lines += row['eof']
    total_bytes += row['size']
assert total_lines == 2025
assert len(scope['support']) == 8
assert all(r['canonical_credit'] == 0 for r in scope['support'])
current = json.loads(members['CURRENT_SOURCE_IDENTITY_METADATA.json'])
assert len(current['files']) == 7
for row in current['files']:
    assert row['request']['ref'] == '8849d1af11a157f8d8a7fb8965f1df3048d6e9c7'
    assert row['equals_baseline'] is True
    assert pin(members['originals/' + row['request']['path']])[2] == row['sha']
fetch = json.loads(members['SOURCE_FETCH_METADATA.json'])
for row in fetch['canonical'] + fetch['support']:
    assert pin(members[row['storage']])[2] == row['returned_sha']
boundary = json.loads(members['EXECUTION_BOUNDARY.json'])
assert all(boundary[k] == 0 for k in ('h_calls', 'rust_compilation', 'rust_tests',
                                      'model_calls', 'provider_calls', 'ordinary_ref_writes'))
report = dict(schema='ndu.repository.root-acceptance.v1', status='PASS',
    fixed_baseline=BASE, packet=dict(bytes=len(packet), sha256=pin(packet)[1], git_blob=pin(packet)[2]),
    all_members_checked=27, source_git_objects_checked=15,
    new_canonical_source_bytes=total_bytes, new_canonical_source_lines=total_lines,
    review_basis='Delegated complete seven canonical semantic reads; root complete notes and the source contexts below.',
    root_source_contexts=['exec_policy.rs 1-100,435-542', 'session/handlers.rs 190-232',
        'session/mod.rs 2525-2675', 'request_disconnect.rs 1-45',
        'network_approval.rs 231-355,850-870,922-951,1005-1028'],
    root_did_not_reread_all_canonical_source_lines=True,
    ordered_full_field_delta_checked=True, accepted_before=1977, accepted_after=1984,
    remaining_before=1921, remaining_after=1914, fixed_denominator=3898,
    supporting_source_extra_credit=0, current_identity_extra_credit=0,
    source_finding='Started blocking policy append can outlive its async caller, while that caller owns both the semaphore permit and the later ArcSwap publication.',
    counterevidence='The live network proxy updates first; pending owner publishes its applied decision on Drop. No permission bypass or runtime incident is asserted.',
    api_contract_sources=['https://docs.rs/tokio/1.53.3/tokio/task/fn.spawn_blocking.html',
        'https://docs.rs/tokio/1.53.3/tokio/task/struct.JoinHandle.html'],
    repair_status='Inspect real blocking writer and construction/test contracts before a narrow lifetime patch.',
    rust_test_runs=0, h_calls=0, model_or_provider_calls=0,
    library_file_id='libfile_fde3_f-bcbba2e143548191a509d16ac3198b40_8da960a3c0b48191a74898256d846263')
report_raw = (json.dumps(report, ensure_ascii=False, indent=2) + '\n').encode()
(OUT / 'COMMAND_EFFECT7_ROOT_ACCEPTANCE.json').write_bytes(report_raw)
(OUT / 'AFTER_1914.original.json').write_bytes(after_raw)
files = []


def add(name, raw):
    files.append(dict(path=PREFIX + name, text=raw.decode(), git_blob=pin(raw)[2]))


compressed = gzip.compress(packet, mtime=0)
wrapper = dict(original_bytes=len(packet), original_sha256=pin(packet)[1],
    original_git_blob=pin(packet)[2], encoding='gzip+base64',
    compressed_bytes=len(compressed), compressed_sha256=pin(compressed)[1],
    base64=base64.b64encode(compressed).decode())
assert gzip.decompress(base64.b64decode(wrapper['base64'])) == packet
add('COMPLETE_PACKET.gzip.base64.json', (json.dumps(wrapper, separators=(',', ':')) + '\n').encode())
add('REMAINING_1914.original.json', after_raw)
add('ROOT_ACCEPTANCE.json', report_raw)
add('VERIFY_COMMAND_EFFECT7.py', Path(__file__).read_bytes())
for name in ('SEMANTIC_NOTES_ZH.md', 'POLICY_UPDATE_CANCELLATION_FOLLOWUP.md'):
    add(name, members[name])
lines = sum(row['text'].count('\n') for row in files)
assert lines < 500
plan = dict(label='command_effect7_root_acceptance',
    parent='8f987b785e98661fc8883a1641fdb83f4f64e986',
    message='audit: accept command effect sources and identify policy publication lifetime gap',
    files=files)
plan_raw = json.dumps(plan, ensure_ascii=False) + '\n'
(OUT / 'COMMAND_EFFECT7.PUBLICATION_PLAN.json').write_text(plan_raw)
print(json.dumps(dict(status='PASS', accepted=1984, remaining=1914,
                      publication_lines=lines, publication_chars=len(plan_raw))))

