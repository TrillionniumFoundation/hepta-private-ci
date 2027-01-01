from pathlib import Path
import csv
import hashlib
import io
import json

ROOT = Path('/workspace/scratch/282018167c22')
OUT = ROOT / 'r390_audit_acceptance'
BASE = '85f378d4738b655294ff3b31647a2817ba87232c'
PREFIX = 'research/ndu_completion_20261219/repository_audit_r390/'

def pin(raw):
    return (len(raw), hashlib.sha256(raw).hexdigest(),
            hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest())

def exact(path, expected):
    raw = path.read_bytes()
    assert pin(raw) == expected, str(path)
    return raw

configs = [
    dict(name='appserver_media5', directory='ndu_r386_appserver_media5_audit_v1',
         packet='APPSERVER_MEDIA5.packet.json', members=28, count=5,
         packet_pin=(470471, 'b5e9b6a39b76836fa32da52481585792a9463f98c85b5fd99794abc3f7092758', '47785a992a998fcd22475223d04d6b7c5f7e01af'),
         before_path='r389_audit_acceptance/AFTER_1930.original.json', before=1930,
         before_pin=(330226, '84f43ef1dea41f083efbc097c8484961c59079f96b715a6119614cf459a05f3a', 'f4e9b0e9078802e590ca39b5a85d67f3cc57e481'),
         after=1925, after_pin=(329396, '369486bd1c19aa0754c6ccd6cde2e12e46d4699b84137bebb3bb09ace646d864', '28ab9c87f626ec61eb2ad3a139902117c3ad6e5e'),
         total_bytes=292886, total_lines=7559, start_key='start_line', end_key='end_line',
         parent='0a36f08b705c9d43cae2a7881d9fb5851a70c361',
         extra_notes=['SOURCE_JOIN_AND_COUNTEREVIDENCE.md'],
         root_read='All five notes and source-join report; bespoke handler 143-218 and 431-588; lifecycle 310-377; turn processor 1224-1252; complete turn_aborted; both full current-main source diffs.',
         findings=['Actual typed media submission and notification paths exist; these paths do not implement a local neural encoder or a global NDU controller.',
                   'TurnComplete waits for the real normal-turn finish completion or termination before publishing completion; no absent-fence defect is asserted.',
                   'Input acknowledgment means submission, not completed generation or playback. Deliberately ignored provider event variants are explicit.',
                   'The complete supporting cost worker is bounded best-effort telemetry, not a lossless physical-cost or NDU feedback ledger.',
                   'Current-main lifecycle and thread state include owned shutdown task registration and drain; the two changed files receive no extra canonical credit.'],
         library='libfile_fde3_f-21350d422f488191ba8b461862c87225_8da960a3c0b48191a74898256d846263'),
    dict(name='realtime3', directory='ndu_r386_realtime3_audit_v1',
         packet='REALTIME3.packet.json', members=18, count=3,
         packet_pin=(249193, 'a5198ff48eb63edb736f24e5b7ea8b8ee465f147ab4c78637a1ed050f7666279', '1d48b106447ec09882c10645e200348bfeaded52'),
         before_path='r390_audit_acceptance/AFTER_1925.original.json', before=1925,
         before_pin=(329396, '369486bd1c19aa0754c6ccd6cde2e12e46d4699b84137bebb3bb09ace646d864', '28ab9c87f626ec61eb2ad3a139902117c3ad6e5e'),
         after=1922, after_pin=(328880, '59b1d016ada7521e35f9477f609f2db57cfd570f37e970561068121f89ded895', '1c1df7b3efa2e24f478841a49e5fe8e912fc72eb'),
         total_bytes=200173, total_lines=5688, start_key='start', end_key='end',
         parent='SET_FROM_APP_SERVER_MEDIA5_PUBLICATION',
         extra_notes=['SOURCE_CHAIN.md', 'P1_RECEIVE_BUFFER_FINDING.md'],
         root_read='All three notes, complete source-chain and P1 report; API methods 64-209 and 506-596; Core 734-756, 1082-1111 and 1836-1900; complete existing 97-line response receive buffer.',
         findings=['The actual realtime provider pump uses an unbounded raw-frame queue; a live slow consumer can accumulate arbitrarily many individually legal frames.',
                   'The downstream 256-event queue and 8KiB transcript limit do not bound the upstream raw-frame queue. This is source reachability, not an observed memory incident.',
                   'The existing same-crate contract is 1600 messages and 64MiB queued payload with a separately owned terminal error; a clone-safe adaptation and actual regression gate remain pending.',
                   'Core audio Full deliberately returns success after dropping the frame. Cancellation inside an already selected branch is a separate obligation.',
                   'The three current-main sources match the fixed baseline. Provider media transport does not establish local HCSN/NDU multimodal generation.'],
         library='libfile_fde3_f-6536bd1039748191af4db6648146ba4d_8da960a3c0b48191a74898256d846263'),
]

for cfg in configs:
    packet_raw = exact(ROOT / cfg['directory'] / cfg['packet'], cfg['packet_pin'])
    before_raw = exact(ROOT / cfg['before_path'], cfg['before_pin'])
    after_raw = exact(OUT / ('AFTER_' + str(cfg['after']) + '.original.json'), cfg['after_pin'])
    members = {}
    for row in json.loads(packet_raw)['files']:
        name, raw = row['filename'], row['content'].encode()
        assert name not in members and not Path(name).is_absolute() and '..' not in Path(name).parts
        assert pin(raw)[:2] == (row['bytes'], row['sha256']), name
        members[name] = raw
    assert len(members) == cfg['members']
    ledger = json.loads(members['FULL_TEXT_SOURCE_LEDGER.json'])
    delta = json.loads(members['EXACT_DELTA.json'])
    before, after = json.loads(before_raw), json.loads(after_raw)
    removed = delta['removed_rows']
    paths = {r['path'] for r in removed}
    assert len(before) == cfg['before'] and len(after) == cfg['after']
    assert len(paths) == len(removed) == len(ledger) == cfg['count']
    assert len({r['path'] for r in before}) == len(before)
    assert len({r['path'] for r in after}) == len(after)
    assert [r for r in before if r['path'] not in paths] == after
    assert [r for r in before if r['path'] in paths] == removed
    assert {r['path'] for r in ledger} == paths
    ranges = list(csv.DictReader(io.StringIO(members['FULL_TEXT_RANGES.csv'].decode())))
    total_bytes = total_lines = 0
    for row in ledger:
        raw = members['source/' + row['path']]
        assert pin(raw) == (row['bytes'], row['sha256'], row['blob'])
        assert row['baseline'] == BASE
        assert len(raw.decode().splitlines()) == row['lines']
        original = next(r for r in removed if r['path'] == row['path'])
        assert original['sha'] == row['blob'] and original['size'] == row['bytes']
        next_line = 1
        for start, end in row['read_segments_inclusive']:
            assert start == next_line and start <= end
            next_line = end + 1
        assert next_line == row['lines'] + 1
        matching = [r for r in ranges if r['path'] == row['path']]
        assert [[int(r[cfg['start_key']]), int(r[cfg['end_key']])] for r in matching] == row['read_segments_inclusive']
        assert matching[-1]['eof'] == 'True'
        assert all((int(r['bytes']), r['sha256'], r['blob']) == pin(raw) for r in matching)
        assert members[row['note']]
        total_bytes += len(raw)
        total_lines += row['lines']
    assert (total_bytes, total_lines) == (cfg['total_bytes'], cfg['total_lines'])
    report = dict(schema='ndu.repository.root-acceptance.v1', status='PASS', fixed_baseline=BASE,
                  packet_git_blob=cfg['packet_pin'][2], packet_bytes=len(packet_raw), packet_sha256=pin(packet_raw)[1],
                  all_members_checked=len(members), source_git_objects_checked=len(ledger),
                  full_source_bytes=total_bytes, full_source_lines=total_lines,
                  review_basis='Delegated complete semantic reads; root complete notes and the following source contexts.',
                  root_source_contexts=cfg['root_read'], root_did_not_reread_all_source_lines=True,
                  ordered_full_field_delta_checked=True, remaining_parent_blob=cfg['before_pin'][2],
                  remaining_after_blob=cfg['after_pin'][2], accepted_before=3898-cfg['before'],
                  accepted_after=3898-cfg['after'], remaining_before=cfg['before'], remaining_after=cfg['after'],
                  fixed_denominator=3898, support_extra_credit=0, current_main_extra_credit=0,
                  findings=cfg['findings'], rust_test_runs=0, h_calls=0, model_or_provider_calls=0,
                  library_file_id=cfg['library'])
    report_raw = (json.dumps(report, ensure_ascii=False, indent=2) + '\n').encode()
    (OUT / (cfg['name'] + '.ROOT_ACCEPTANCE.json')).write_bytes(report_raw)
    files = []
    def add(name, raw):
        files.append(dict(path=PREFIX+cfg['name']+'/'+name, text=raw.decode(), git_blob=pin(raw)[2]))
    wrapper = dict(bytes=len(packet_raw), sha256=pin(packet_raw)[1], git_blob=pin(packet_raw)[2], original_utf8=packet_raw.decode())
    add('COMPLETE_PACKET.original.json', (json.dumps(wrapper, ensure_ascii=False, separators=(',', ':'))+'\n').encode())
    add('REMAINING_'+str(cfg['after'])+'.original.json', after_raw)
    add('ROOT_ACCEPTANCE.json', report_raw)
    add('VERIFY_AND_PREPARE.py', Path(__file__).read_bytes())
    for row in ledger:
        add(row['note'], members[row['note']])
    for name in cfg['extra_notes']:
        add(name, members[name])
    lines = sum(row['text'].count('\n') for row in files)
    assert lines < 500
    plan = dict(label=cfg['name']+'_root_acceptance', parent=cfg['parent'],
                message='audit: accept '+cfg['name']+' sources and exact '+str(cfg['after'])+'-file remainder', files=files)
    plan_raw = json.dumps(plan, ensure_ascii=False)+'\n'
    (OUT / (cfg['name']+'.PUBLICATION_PLAN.json')).write_text(plan_raw)
    print(json.dumps(dict(name=cfg['name'], status='PASS', accepted=report['accepted_after'],
                         remaining=cfg['after'], publication_lines=lines, plan_chars=len(plan_raw))))
