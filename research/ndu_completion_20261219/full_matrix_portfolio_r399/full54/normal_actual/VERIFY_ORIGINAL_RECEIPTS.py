"""Independent saved-data receipt join for the full54 normal execution."""
import base64
import hashlib
import json
from pathlib import Path
import resource

BASE = Path('/home/agent/ndu-r399-recovery')
resource.setrlimit(resource.RLIMIT_CPU, (10, 15))
resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
checks = []


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def check(name, value):
    checks.append(dict(name=name, passed=bool(value)))
    if not value:
        raise AssertionError(name)


def payload(raw):
    item = json.loads(raw)
    check('MCP wrapper', not item['isError'] and item['structuredContent'] is None and len(item['content']) == 1 and item['content'][0]['type'] == 'text')
    return json.loads(item['content'][0]['text'])


raw = (BASE / 'native_full54_normal_actual_v1/FULL54_NORMAL_COMPLETE_ACTUAL.json').read_bytes()
check('whole packet', pin(raw) == dict(bytes=3474410, sha256='586dcf1f3fead6bd35b15ffd11834c8b53f8fd39bf3bc9cc0cb77d5d140dc01d'))
rows, files = json.loads(raw)['files'], {}
check('40 members', len(rows) == 40)
for row in rows:
    name, data = row.get('name', row.get('filename')), row['content'].encode()
    check('member ' + name, name not in files and pin(data) == {k: row[k] for k in ('bytes', 'sha256')})
    files[name] = data
request, freeze, admission = [json.loads(files[n]) for n in ('H_REQUEST.NORMAL.original.json', 'RUN_FREEZE.original.json', 'ROOT_NORMAL_ADMISSION.original.json')]
check('approved request', admission['request'] == request and admission['request_pin'] == pin(files['H_REQUEST.NORMAL.original.json']) and admission['freeze_pin'] == pin(files['RUN_FREEZE.original.json']))
start, status, streams = [payload(files[n]) for n in ('START.original.json', 'STATUS.original.json', 'READ.original.json')]
check('original job', start['reused'] is False and start['launch']['ok'] and start['job']['id'] == status['job_id'] == streams['job_id'] == '1a2d32c3cad-5600-2403' and start['job']['request_digest'] == '0a76a15e9d17df8a960b785a263c23929f0762c805777f85521430e1528480e0')
for key in ('host', 'executable', 'args', 'cwd', 'idempotency_key'):
    check('executed ' + key, start['job'][key] == request[key])
check('H terminal', status['state'] == 'succeeded' and status['exit_code'] == 0 and status['output_complete'] and status['output_durable'] and status['terminal_publication_confirmed'] and not status['timed_out'] and not status['cancelled'])
for channel, data in (('stdout', files['STDOUT.original.json']), ('stderr', b'')):
    e = streams[channel]
    check('complete H ' + channel, e['offset'] == 0 and e['eof'] and e['size'] == e['next_offset'] == len(data) and e['text'].encode() == bytes.fromhex(e['bytes_hex']) == data and status['log_bytes'][channel] == dict(seen=len(data), stored=len(data)) and status['log_synced'][channel] and not status['log_truncated'][channel] and status['log_errors'][channel] is None)
info, parts, offset = payload(files['RESULT_INFO.original.json']), [], 0
for index in range(21):
    page = payload(files['RESULT_PAGE.%03d.original.json' % index])
    part = base64.b64decode(page['data_base64'], validate=True)
    check('page %d' % index, page['version'] == info['version'] and page['path'] == info['path'] and page['size'] == info['size'] and page['offset'] == offset and page['next_offset'] == offset + len(part) and page['chunk_sha256'] == pin(part)['sha256'] and page['eof'] is (index == 20))
    offset += len(part)
    parts.append(part)
result_raw = b''.join(parts)
check('whole original result', result_raw == files['RESULT.original.json'] and pin(result_raw) == dict(bytes=1367172, sha256='1c078c6c734865ef0d6bd73ce256f3055cba4d9949217efc8e5be2b967df5c75') and info['size'] == len(result_raw) and info['sha256'] == pin(result_raw)['sha256'])
small = payload(files['SMALL_FILES.original.json'])
check('four small files', len(small['files']) == 4 and not small['truncated'] and small['atomic_snapshot'] is False and small['snapshot_scope'] == 'independent_file')
for e in small['files']:
    name = e['path'].removeprefix(freeze['execution_root'] + '/')
    check('small ' + name, e['eof'] and e['text'].encode() == files[name] and pin(files[name]) == dict(bytes=e['size'], sha256=e['sha256']))
transport = json.loads(files['transport_v1/RESULT.json'])
check('owner transport', files['STDOUT.original.json'] == files['transport_v1/RESULT.json'] and transport['exit_code'] == 0 and transport['terminal_known'] and transport['launch_attempted'] and transport['launch_returned'] and transport['first_error'] is None and not transport['secondary_errors'] and not transport['io_errors'] and not transport['timed_out'] and not transport['termination_requested'])
for channel in ('stdout', 'stderr'):
    check('owner ' + channel, transport[channel] == {**pin(files['transport_v1/' + channel.upper() + '.original']), 'complete_after_terminal': True})
result, original_start = json.loads(result_raw), json.loads(files['actual_v1/START.json'])
check('ten source identities', len(freeze['files']) == 10 and freeze['files'] == original_start['sources_before'] == result['sources_before'] == result['sources_used'] == result['sources_after'])
check('interpreter identities', freeze['interpreter']['pin'] == original_start['interpreter_before'] == result['interpreter_before'] == result['interpreter_after'])
check('science terminal', result['status'] == 'PASS' and result['first_error'] is None and not result['secondary_errors'] and result['operation_key'] == freeze['operation_key'] and original_start['freeze'] == pin(files['RUN_FREEZE.original.json']))
math_raw = (BASE / 'R399_FULL54_ROOT_MATH_REVIEW.json').read_bytes()
math = json.loads(math_raw)
check('independent mathematics', pin(math_raw) == dict(bytes=165115, sha256='76996efe46852ae6ff7f8c5b42f07b0ceb741c0950fdcd7e7e8139956a6e5a61') and math['status'] == 'PASS' and math['check_count'] == 2290 and math['original_result_pin'] == pin(result_raw) and all(r['passed'] for r in math['checks']))
report = dict(schema='hepta.full54.root-original-receipt-join.v1', status='PASS', check_count=len(checks), checks=checks, actual_packet_pin=pin(raw), result_pin=pin(result_raw), mathematical_review_pin=pin(math_raw), candidate_calls=0, native_calls=0, original_pages=21, atomic_multi_file_snapshot_claimed=False)
out = json.dumps(report, sort_keys=True, separators=(',', ':')) + '\n'
destination = BASE / 'R399_FULL54_ROOT_ORIGINAL_JOIN.json'
with destination.open('x') as stream:
    stream.write(out)
if destination.read_text() != out:
    raise ValueError('whole report readback')
print(json.dumps(dict(status=report['status'], checks=report['check_count'], report=pin(out.encode()))))
