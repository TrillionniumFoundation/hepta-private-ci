"""Independent saved-data receipt join for the embedding24 normal execution."""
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


raw = (BASE / 'native_embedding24_normal_actual_v1/EMBEDDING24_NORMAL_COMPLETE_ACTUAL.json').read_bytes()
check('whole packet', pin(raw) == dict(bytes=536372, sha256='515b8ee837d60c3634829a178b25b4d5aba897418a2e27b54805bba4f9417278'))
rows, files = json.loads(raw)['files'], {}
check('22 members', len(rows) == 22)
for row in rows:
    name, data = row.get('name', row.get('filename')), row['content'].encode()
    check('member ' + name, name not in files and pin(data) == {k: row[k] for k in ('bytes', 'sha256')})
    files[name] = data
request, freeze, admission = [json.loads(files[n]) for n in ('H_REQUEST.NORMAL.original.json', 'RUN_FREEZE.original.json', 'ROOT_NORMAL_ADMISSION.original.json')]
check('approved request', admission['request'] == request and admission['request_pin'] == pin(files['H_REQUEST.NORMAL.original.json']) and admission['freeze_pin'] == pin(files['RUN_FREEZE.original.json']))
start, status, streams = [payload(files[n]) for n in ('START.original.json', 'STATUS.original.json', 'READ.original.json')]
check('original job', start['reused'] is False and start['launch']['ok'] and start['job']['id'] == status['job_id'] == streams['job_id'] == '1a2d3501f96-5600-2677' and start['job']['request_digest'] == '453bba9ac43c3713893f2967b29df7beffc5e1f658dee1825895c1be0e642917')
for key in ('host', 'executable', 'args', 'cwd', 'idempotency_key'):
    check('executed ' + key, start['job'][key] == request[key])
check('H terminal', status['state'] == 'succeeded' and status['exit_code'] == 0 and status['output_complete'] and status['output_durable'] and status['terminal_publication_confirmed'] and not status['timed_out'] and not status['cancelled'])
for channel, data in (('stdout', files['STDOUT.original.json']), ('stderr', b'')):
    e = streams[channel]
    check('complete H ' + channel, e['offset'] == 0 and e['eof'] and e['size'] == e['next_offset'] == len(data) and e['text'].encode() == bytes.fromhex(e['bytes_hex']) == data and status['log_bytes'][channel] == dict(seen=len(data), stored=len(data)) and status['log_synced'][channel] and not status['log_truncated'][channel] and status['log_errors'][channel] is None)
info, parts, offset = payload(files['RESULT_INFO.original.json']), [], 0
for index in range(3):
    page = payload(files['RESULT_PAGE.%03d.original.json' % index])
    part = base64.b64decode(page['data_base64'], validate=True)
    check('page %d' % index, page['version'] == info['version'] and page['path'] == info['path'] and page['size'] == info['size'] and page['offset'] == offset and page['next_offset'] == offset + len(part) and page['chunk_sha256'] == pin(part)['sha256'] and page['eof'] is (index == 2))
    offset += len(part)
    parts.append(part)
result_raw = b''.join(parts)
check('whole original result', result_raw == files['RESULT.original.json'] and pin(result_raw) == dict(bytes=189016, sha256='a85a2269cb312a177d5e0fe182f31cd2031063ae23ad2e3ec7f1b934416df892') and info['size'] == len(result_raw) and info['sha256'] == pin(result_raw)['sha256'])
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
check('nine source identities', len(freeze['files']) == 9 and freeze['files'] == original_start['sources_before'] == result['sources_before'] == result['sources_used'] == result['sources_after'])
check('interpreter identities', freeze['interpreter']['pin'] == original_start['interpreter_before'] == result['interpreter_before'] == result['interpreter_after'])
check('science terminal', result['status'] == 'PASS' and result['first_error'] is None and not result['secondary_errors'] and result['operation_key'] == freeze['operation_key'] and original_start['freeze'] == pin(files['RUN_FREEZE.original.json']))
math_raw = (BASE / 'R399_EMBEDDING24_ROOT_MATH_REVIEW.json').read_bytes()
math = json.loads(math_raw)
check('independent mathematics', pin(math_raw) == dict(bytes=36614, sha256='8c455741a5155fd3596a2d4a9ae00dd97f04e4d3948f99411b5e9fe6935f1366') and math['status'] == 'PASS' and math['check_count'] == 575 and math['original_result_pin'] == pin(result_raw) and all(r['passed'] for r in math['checks']))
report = dict(schema='hepta.embedding24.root-original-receipt-join.v1', status='PASS', check_count=len(checks), checks=checks, actual_packet_pin=pin(raw), result_pin=pin(result_raw), mathematical_review_pin=pin(math_raw), candidate_calls=0, native_calls=0, original_pages=3, atomic_multi_file_snapshot_claimed=False)
out = json.dumps(report, sort_keys=True, separators=(',', ':')) + '\n'
destination = BASE / 'R399_EMBEDDING24_ROOT_ORIGINAL_JOIN.json'
with destination.open('x') as stream:
    stream.write(out)
if destination.read_text() != out:
    raise ValueError('whole report readback')
print(json.dumps(dict(status=report['status'], checks=report['check_count'], report=pin(out.encode()))))
