from pathlib import Path
import hashlib
import json

ROOT = Path('/workspace/scratch/282018167c22')
SOURCE = ROOT / 'ndu_r386_session_turn_audit_v1'
OUT = ROOT / 'r391_audit_acceptance'
PREFIX = 'research/ndu_completion_20261219/repository_audit_r391/session_turn/'
BASE = '85f378d4738b655294ff3b31647a2817ba87232c'


def pin(raw):
    return (len(raw), hashlib.sha256(raw).hexdigest(),
            hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest())


def checked(path, expected):
    raw = path.read_bytes()
    assert pin(raw) == expected, str(path)
    return raw


packet_raw = checked(SOURCE / 'SESSION_TURN.packet.json', (
    623617, '92da073830c73b139b6c54385f592aefa70b44346ce315a033b1b6c2525407a9',
    '840e2b551cb94d5414af722718b033bd074257e5'))
before_raw = checked(ROOT / 'r390_audit_acceptance/AFTER_1922.original.json', (
    328880, '59b1d016ada7521e35f9477f609f2db57cfd570f37e970561068121f89ded895',
    '1c1df7b3efa2e24f478841a49e5fe8e912fc72eb'))
after_raw = checked(SOURCE / 'REMAINING_AFTER.json', (
    328735, '546ba98b3cb2b46e9e1cde6375dbed1093a21c6b31403ae7d961a1db57f81c0c',
    '9e1dc1aba307bc1c3df94d688b58e2c2545b3357'))
members = {}
for item in json.loads(packet_raw)['files']:
    name, raw = item['filename'], item['content'].encode()
    assert name not in members and not Path(name).is_absolute() and '..' not in Path(name).parts
    assert pin(raw)[:2] == (item['bytes'], item['sha256']), name
    assert (SOURCE / name).read_bytes() == raw, name
    members[name] = raw
assert len(members) == 18
before, after = json.loads(before_raw), json.loads(after_raw)
scope = json.loads(members['READ_SCOPE.json'])
delta = json.loads(members['CANONICAL_DELTA.json'])
assert scope['baseline'] == delta['baseline'] == BASE
removed = delta['added_full_read']
assert len(removed) == len(scope['canonical']) == 1
removed_path = removed[0]['path']
assert removed_path == 'codex-rs/core/src/session/turn.rs'
assert len(before) == 1922 and len(after) == 1921
assert len({r['path'] for r in before}) == len(before)
assert len({r['path'] for r in after}) == len(after)
assert [r for r in before if r['path'] != removed_path] == after
assert [r for r in before if r['path'] == removed_path] == removed
identities = json.loads(members['SOURCE_IDENTITIES.json'])
assert len(identities) == 8
identity_map = {r['filename']: r for r in identities}
assert len(identity_map) == 8
for row in identities:
    raw = members[row['filename']]
    assert pin(raw) == (row['bytes'], row['sha256'], row['git_blob'])
    assert len(raw.decode().splitlines()) == row['lines']
canonical = scope['canonical'][0]
identity = identity_map['originals/' + removed_path]
assert (canonical['sha'], canonical['size'], canonical['eof']) == (
    identity['git_blob'], identity['bytes'], identity['lines'])
assert canonical['full_source_read'] is True
next_line = 1
for lo, hi in canonical['ranges']:
    assert lo == next_line and lo <= hi
    next_line = hi + 1
assert next_line == 3355
assert len(scope['support']) == 7
assert all(row['canonical_credit'] == 0 for row in scope['support'])
current = json.loads(members['CURRENT_SOURCE_IDENTITY_METADATA.json'])
assert len(current['reads']) == 14
for item in current['reads']:
    raw = members[item['content_reference']]
    assert pin(raw)[2] == item['metadata']['sha']
    assert len(raw.decode()) == item['returned_content_chars']
    assert item['request']['path'] == item['content_reference'].split('/', 1)[1]
    assert item['request']['ref'] in (
        'ac529509038f974c558436384f17e9c2ec80e237',
        'fa4b030e0c4b46272140bdfe12559604f1ac183c')
report = dict(
    schema='ndu.repository.root-acceptance.v1', status='PASS', fixed_baseline=BASE,
    packet=dict(bytes=pin(packet_raw)[0], sha256=pin(packet_raw)[1], git_blob=pin(packet_raw)[2]),
    all_members_checked=18, source_git_objects_checked=8,
    new_canonical_source_bytes=132668, new_canonical_source_lines=3354,
    review_basis='Delegated complete canonical semantic read; root all notes and source contexts below.',
    root_source_contexts=['turn.rs 2840-2905,3090-3175,3310-3340',
                          'session/mod.rs 2171-2215,2435-2474,4167-4193,4601-4641,5076-5122',
                          'tasks/mod.rs 3690-3719,4259-4338',
                          'session/rollout_budget.rs 1-37; rollout_budget.rs 1-127',
                          'turn_timing.rs 1-42,141-210,379-420'],
    root_did_not_reread_all_canonical_source_lines=True,
    ordered_full_field_delta_checked=True, accepted_before=1976, accepted_after=1977,
    remaining_before=1922, remaining_after=1921, fixed_denominator=3898,
    supporting_source_extra_credit=0, current_identity_extra_credit=0,
    source_finding='Accepted Completed can suspend on parser/event persistence/state before the shared RolloutBudget charge; actual abort can drop that pending future.',
    timing_callee_check='Completed returns before the turn-timing mutex await; no extra pre-match wait is asserted for this variant.',
    scope='Source-reachable cancellation interleaving; no observed runtime incident or calibrated physical-cost claim.',
    repair_status='Narrow production patch and regression source are being prepared separately.',
    rust_test_runs=0, h_calls=0, model_or_provider_calls=0,
    library_file_id='libfile_fde3_f-ceaeb86c3c308191825489e217e4c404_8da960a3c0b48191a74898256d846263')
report_raw = (json.dumps(report, ensure_ascii=False, indent=2) + '\n').encode()
(OUT / 'SESSION_TURN_ROOT_ACCEPTANCE.json').write_bytes(report_raw)
(OUT / 'AFTER_1921.original.json').write_bytes(after_raw)
files = []


def add(name, raw):
    files.append(dict(path=PREFIX + name, text=raw.decode(), git_blob=pin(raw)[2]))


wrapper = dict(bytes=len(packet_raw), sha256=pin(packet_raw)[1], git_blob=pin(packet_raw)[2],
               original_utf8=packet_raw.decode())
add('COMPLETE_PACKET.original.json', (json.dumps(wrapper, ensure_ascii=False, separators=(',', ':')) + '\n').encode())
add('REMAINING_1921.original.json', after_raw)
add('ROOT_ACCEPTANCE.json', report_raw)
add('VERIFY_SESSION_TURN.py', Path(__file__).read_bytes())
for name in ('SEMANTIC_NOTES_ZH.md', 'P1_COMPLETED_ACCOUNTING.md'):
    add(name, members[name])
lines = sum(row['text'].count('\n') for row in files)
assert lines < 500
plan = dict(label='session_turn_root_acceptance',
            parent='76de400a50da5f64909e96871f6ac30e6e40d307',
            message='audit: accept turn orchestration source and identify cancellation accounting gap',
            files=files)
plan_raw = json.dumps(plan, ensure_ascii=False) + '\n'
(OUT / 'SESSION_TURN.PUBLICATION_PLAN.json').write_text(plan_raw)
print(json.dumps(dict(status='PASS', accepted=1977, remaining=1921,
                      publication_lines=lines, publication_chars=len(plan_raw))))
