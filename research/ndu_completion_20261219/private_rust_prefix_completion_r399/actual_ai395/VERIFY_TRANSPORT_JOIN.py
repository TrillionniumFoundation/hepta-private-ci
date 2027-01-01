"""Join already saved completion evidence. No native or candidate invocation."""
import hashlib
import json
from pathlib import Path

BASE = Path('/home/agent/ndu-r397-toolchain-completion-actual-b10b958-v1')
OUT = Path('/home/agent/ndu-r399-recovery/native_completion_root')
CHECKS = []


def require(condition, label):
    if not condition:
        raise ValueError(label)
    CHECKS.append(label)


def object_pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError('duplicate JSON key: ' + key)
        result[key] = value
    return result


def parse(raw):
    return json.loads(raw, object_pairs_hook=object_pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


index = parse((OUT / 'INPUT_PINS.json').read_bytes())
require(index['packet_blob'] == '386b5313343fb1c9123bc01fd4c3f79744408381'
        and index['all_51_git_members_verified'] is True, 'complete Git packet identity')
pins = {entry['filename']: entry for entry in index['members']}
require(len(pins) == len(index['members']) == 51, '51 distinct Git members')
originals = {}
for name in ('receipts/REQUEST.original.json', 'receipts/START.original.json',
             'receipts/STATUS.000.original.json', 'receipts/READ.000.original.json',
             'receipts/STDOUT.original.bin', 'receipts/STDERR.original.bin',
             'receipts/ARCHIVE_INFO.original.json', 'receipts/NEXTEST_INFO.original.json',
             'verification/VERIFICATION.json', 'verification/RESULT.original.json',
             'verification/EXEC.START.original.json', 'verification/EXEC.EXIT.original.json',
             'source/ROOT_ADMISSION.original.json', 'source/COMPLETE_PRIVATE_PREFIX.py',
             'source/CONFIG.COMPLETION.json'):
    local = name
    if name == 'verification/VERIFICATION.json':
        local = 'verification/actual-v1/VERIFICATION.json'
    elif name == 'verification/RESULT.original.json':
        local = 'verification/actual-v1/RESULT.json'
    raw = (BASE / local).read_bytes()
    require(pin(raw) == {key: pins[name][key] for key in ('bytes', 'sha256')},
            'whole local/Git original bytes ' + name)
    originals[name] = raw


def saved(name):
    return parse(originals[name])


def unwrap(name):
    raw = saved(name)
    require(raw.get('isError') is False, 'successful original transport ' + name)
    texts = [part['text'] for part in raw['content'] if part['type'] == 'text']
    require(len(texts) == 1 and raw['structuredContent'] is None,
            'single original response object ' + name)
    return parse(texts[0])


request = saved('receipts/REQUEST.original.json')
start = unwrap('receipts/START.original.json')
status = unwrap('receipts/STATUS.000.original.json')
read = unwrap('receipts/READ.000.original.json')
final = saved('receipts/STDOUT.original.bin')
report = saved('verification/VERIFICATION.json')
result = saved('verification/RESULT.original.json')
root = saved('source/ROOT_ADMISSION.original.json')
require(start['job']['id'] == status['job_id'] == read['job_id'] == report['native_job']
        == '1a2d2b0463a-5600-1b1b', 'one original native job')
require(start['job']['request_digest'] == report['request_digest']
        == 'b10b958bf1e1bbf6d0e3cb550903306845cec79f0e686850278de67cb7cb889e',
        'one original request digest')
require(start['reused'] is False and start['launch']['ok'] is True
        and start['launch']['backend'] == 'systemd', 'fresh original launch')
require(request['idempotency_key'] == start['job']['idempotency_key']
        == 'ndu-r397-ai395-toolchain-prefix-completion-282018-v1', 'one original operation key')
require(request['host'] == 'ai395' and request['timeout_seconds'] == 900
        and request['memory_max_bytes'] == 1073741824
        and request['cpu_quota_percent'] == 100 and request['nice'] == 15,
        'unchanged outer resource contract')
require(request['args'][4].encode() == originals['source/COMPLETE_PRIVATE_PREFIX.py']
        and root['owner'] == pin(originals['source/COMPLETE_PRIVATE_PREFIX.py'])
        and root['request'] == pin(originals['receipts/REQUEST.original.json']),
        'reviewed owner and exact request')
require(status['state'] == 'succeeded' and status['exit_code'] == 0
        and status['output_complete'] is True and status['output_durable'] is True
        and status['terminal_publication_confirmed'] is True
        and status['cancelled'] is False and status['timed_out'] is False,
        'terminal H0 and durable complete output')
for stream, size in (('stdout', 3765), ('stderr', 0)):
    row = read[stream]
    raw = originals['receipts/' + stream.upper() + '.original.bin']
    require(row['offset'] == 0 and row['next_offset'] == row['size'] == size
            and row['eof'] is True and bytes.fromhex(row['bytes_hex']) == raw
            and row['text'].encode() == raw, 'complete original ' + stream)
    require(status['log_bytes'][stream] == {'seen': size, 'stored': size}
            and status['log_synced'][stream] is True
            and status['log_errors'][stream] is None
            and status['log_truncated'][stream] is False, 'durable untruncated ' + stream)
for data, label in ((final, 'final stdout'), (result, 'early RESULT')):
    require(data['passed'] is True and data['completion_complete'] is True
            and data['primary_error'] is None and data['secondary_errors'] == []
            and data['incomplete_sinks'] == [] and data['pending_payload'] is None,
            label + ' complete with no errors')
require(final['artifacts']['RESULT.json']['sha256'] == pins['verification/RESULT.original.json']['sha256']
        and final['artifacts']['RESULT.json']['bytes'] == 15847, 'final output binds early RESULT')
require(report['saved_data_verification_passed'] is True
        and report['native_completion_accepted'] is True and report['checks'] == 31153
        and report['members'] == 12 and report['journal_rows'] == 3121
        and report['old_copy_remains_H1'] is True, 'independent full saved-data verification')
verifier_final = parse(saved('verification/EXEC.START.original.json')['output'])
require(verifier_final['checks'] == 31155 and verifier_final['saved_data_verification_passed'] is True
        and verifier_final['report_pin'] == pin(originals['verification/VERIFICATION.json'])
        and saved('verification/EXEC.EXIT.original.json')['exit_code'] == 0,
        'two final report write/readback checks and verifier exit zero')
archive = unwrap('receipts/ARCHIVE_INFO.original.json')
nextest = unwrap('receipts/NEXTEST_INFO.original.json')
require(archive['size'] == 817435 and archive['sha256'] == report['archive_pin']['sha256']
        == final['artifacts']['EVIDENCE.tar.gz']['sha256'], 'original full archive identity')
require(nextest['size'] == 29592600 and nextest['sha256'] == report['new_nextest']['sha256']
        == '234184741162d97741c89eca1df6368a45cc4bbade54e8ff2ef64fc7104ecaac',
        'independent nextest file identity')
require(result['existing_toolchain_bytes_read'] == 806766449
        and result['existing_payload_bytes_written'] == 0
        and result['toolchain_entries'] == 3120 and result['toolchain_files'] == 2539
        and result['toolchain_directories'] == 581, 'existing prefix wholly read without payload rewrites')
require(all(result[key] == 0 for key in ('subprocesses', 'models', 'admission_reexecution',
                                        'source_writes', 'shared_permission_changes')),
        'no relocated tool execution, model execution or original replay')
receipt = {'schema': 'r399-root-native-completion-transport-join-v1', 'status': 'PASS',
           'checks': CHECKS, 'check_count': len(CHECKS), 'packet_blob': index['packet_blob'],
           'packet_pin': index['packet_pin'], 'all_git_member_pins_verified': 51,
           'original_native_job': status['job_id'], 'original_native_exit': 0,
           'independent_report_checks': 31153, 'independent_final_checks': 31155,
           'source_root_review_preserved': True, 'original_copy_failure_preserved': True,
           'new_native_calls': 0, 'new_candidate_calls': 0, 'new_model_calls': 0,
           'remaining': ['relocated tool ENV qualification', 'locked dependency fetch',
                         'normal Rust test, fix and fmt gates', 'current production patch gates']}
data = (json.dumps(receipt, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
with (OUT / 'ROOT_TRANSPORT_JOIN.json').open('xb') as handle:
    handle.write(data)
print(json.dumps({'status': 'PASS', 'checks': len(CHECKS), 'receipt_pin': pin(data),
                  'new_native_calls': 0, 'new_candidate_calls': 0}, sort_keys=True))
