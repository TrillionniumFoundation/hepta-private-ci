"""Independent read-only join of the collected gate27 stage, without native execution."""
import base64
import gzip
import hashlib
import io
import json
from pathlib import Path
import resource
import stat
import tarfile

BASE = Path('/home/agent/ndu-r399-recovery')
NATIVE = '/home/qq/ndu-training-dyadic-27-282018-r399-ai395-v2'
JOB = '1a2d36aa484-5600-289d'
CHECKS = []
resource.setrlimit(resource.RLIMIT_CPU, (10, 15))
resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def check(name, value):
    CHECKS.append(dict(name=name, passed=bool(value)))
    if not value:
        raise AssertionError(name)


def packet(path, size, digest, count):
    raw = path.read_bytes()
    check('whole ' + path.name, pin(raw) == dict(bytes=size, sha256=digest))
    obj = json.loads(raw)
    rows = obj.get('files', obj.get('members'))
    check('member count ' + path.name, len(rows) == count)
    result = {}
    for row in rows:
        name = row.get('name', row.get('filename'))
        data = row['content'].encode()
        check('pin ' + name, name not in result and
              pin(data) == {k: row[k] for k in ('bytes', 'sha256')})
        result[name] = data
    return result


def payload(raw):
    wrapper = json.loads(raw)
    check('MCP wrapper', wrapper['isError'] is False and wrapper['structuredContent'] is None
          and len(wrapper['content']) == 1 and wrapper['content'][0]['type'] == 'text')
    return json.loads(wrapper['content'][0]['text'])


source = packet(BASE / 'native_dyadic27_v2_stage_source_v1/GATE27_V2_STAGE_SOURCE.complete.json',
                2066623, 'b7c30a6b2a9d44522f963449baba60495116bf388894c6edd97f2789989990b5', 32)
actual = packet(BASE / 'native_dyadic27_v2_stage_actual_v1/GATE27_V2_STAGE_COMPLETE_ACTUAL.json',
                617021, '240da499e585a0fd3c11d1d55242e1be3544ecaeff9f681560dbcda41655f296', 19)
check('approved request bytes', actual['H_REQUEST.STAGE.original.json'] == source['H_REQUEST.STAGE.json'])
request = json.loads(actual['H_REQUEST.STAGE.original.json'])
envelope = json.loads(request['stdin'])
check('executed approved code', request['args'][4].encode() == source['BOOTSTRAP.py']
      and envelope['owner'].encode() == source['BOOTSTRAP.py'])
check('executed approved config and peer', envelope['config_text'].encode() == source['CONFIG.STAGE.json']
      and envelope['peer_text'].encode() == source['RUNTIME_SOURCE.packet.json']
      and envelope['launcher_text'].encode() == source['RUN_ONCE.py'])
root_review = json.loads(actual['ROOT_STAGE_ADMISSION.original.json'])
check('root approval binds request and source', len(root_review['checks']) == 75
      and all(row['ok'] for row in root_review['checks'])
      and root_review['request'] == pin(actual['H_REQUEST.STAGE.original.json'])
      and root_review['status'] == 'ADMITTED_ONE_NEW_STAGE_ONLY')
start, status, streams = [payload(actual[n]) for n in
    ('START.original.json', 'STATUS.original.json', 'READ.original.json')]
check('one original stage job', start['reused'] is False and start['launch']['ok'] is True
      and start['job']['id'] == status['job_id'] == streams['job_id'] == JOB
      and start['job']['request_digest'] == '1dfbf2b5f8d24ff376d1acad8407e79978a34dbc02473294513f0b5d85079650')
for field in ('host', 'executable', 'cwd', 'args', 'idempotency_key'):
    check('original executed ' + field, start['job'][field] == request[field])
check('H durable successful', status['state'] == 'succeeded' and status['exit_code'] == 0
      and status['output_complete'] and status['output_durable'] and status['terminal_publication_confirmed']
      and not status['timed_out'] and not status['cancelled'])
for channel, raw in (('stdout', actual['STDOUT.original.json']), ('stderr', b'')):
    row = streams[channel]
    check('exact dual EOF ' + channel, row['offset'] == 0 and row['eof']
          and row['size'] == row['next_offset'] == len(raw)
          and row['text'].encode() == bytes.fromhex(row['bytes_hex']) == raw)
    check('durable full ' + channel, status['log_bytes'][channel] == dict(seen=len(raw), stored=len(raw))
          and status['log_synced'][channel] and not status['log_truncated'][channel]
          and status['log_errors'][channel] is None)
final = json.loads(actual['STDOUT.original.json'])
check('stage complete without science', final['passed'] and final['stage_complete']
      and final['primary_error'] is None and not final['secondary_errors'] and not final['unaccepted_outputs']
      and final['candidate_imports'] == final['candidate_calls'] == final['subprocesses'] == 0)
info = payload(actual['ARCHIVE_INFO.original.json'])
parts, offset = [], 0
for index in range(1):
    page = payload(actual['ARCHIVE_PAGE.000.original.json'])
    chunk = base64.b64decode(page['data_base64'], validate=True)
    check('original archive page ' + str(index), page['version'] == info['version']
          and page['path'] == info['path'] and page['offset'] == offset
          and page['next_offset'] == offset + len(chunk) and page['size'] == info['size']
          and page['chunk_sha256'] == pin(chunk)['sha256'] and page['eof'] is (index == 0))
    parts.append(chunk)
    offset += len(chunk)
packed = b''.join(parts)
check('complete pinned gzip', pin(packed) == dict(bytes=53059,
      sha256='d0ab172755e0b6e58b74673eb8d09cb46f346ffabe4ba6b75e3c43d8fc21c736'))
dev, ino, size, mt, ct = map(int, info['version'].split(':'))
meta = info['metadata']
check('exact nanosecond archive metadata', final['artifacts']['stage_v1/EVIDENCE.tar.gz'] == {
    **pin(packed), 'metadata': [dev, ino, stat.S_IFREG | info['mode'], meta['uid'], meta['gid'],
                             meta['link_count'], size, mt, ct]})
with gzip.GzipFile(fileobj=io.BytesIO(packed)) as gz:
    expanded = gz.read((4 << 20) + 1)
    check('bounded complete decompression', len(expanded) <= 4 << 20 and gz.read(1) == b'')
members = {}
with tarfile.open(fileobj=io.BytesIO(expanded), mode='r:') as archive:
    for item in archive:
        check('safe original archive member', item.name not in members and item.isreg()
              and not item.issym() and not item.islnk() and item.size <= 1 << 20
              and item.mode == 0o600 and item.uid == item.gid == item.mtime == 0)
        with archive.extractfile(item) as stream:
            raw = stream.read((1 << 20) + 1)
            check('whole archived ' + item.name, len(raw) == item.size and stream.read(1) == b'')
        check('manifest pin ' + item.name,
              pin(raw) == {k: final['artifacts'][item.name][k] for k in ('bytes', 'sha256')})
        members[item.name] = raw
    check('tar padding', not any(expanded[archive.offset:]))
check('18 archive members', len(members) == 18 and len(final['artifacts']) == 19)
cfg = json.loads(source['CONFIG.STAGE.json'])
peer = {f.get('name', f.get('filename')): f['content'].encode()
        for f in json.loads(source['RUNTIME_SOURCE.packet.json'])['members']}
freeze_raw = members['RUN_FREEZE.json']
freeze = json.loads(freeze_raw)
check('sealed freeze exact', actual['RUN_FREEZE.original.json'] == freeze_raw
      and pin(freeze_raw)['sha256'] == 'a0d1453d7f531d8c109fe5b17a215d6c2aca3073464506b4f5f4c2973f996c3c'
      and final['freeze_pin'] == pin(freeze_raw))
for name, expected in freeze['files'].items():
    original = (source['RUN_ONCE.py'] if name == 'RUN_ONCE.py' else
        peer['owner/RUN_OWNER.py'] if name == 'RUN_OWNER.py' else
        peer['spec/' + name] if name.startswith('FIXED') else
        peer['contracts/' + name] if name == 'OUTPUT_RESOURCE_BOUND_ZH.md' else peer[name])
    check('staged source ' + name, pin(members[name]) == expected and members[name] == original)
check('9 original source inputs', len(freeze['files']) == 9
      and sum(x['bytes'] for x in freeze['files'].values()) == 80303
      and {n.rsplit('/', 1)[-1]: v for n, v in freeze['files'].items()} == cfg['new_input_pins'])
interpreter = json.loads(actual['INTERPRETER.original.json'])
check('staged interpreter bytes', actual['INTERPRETER.original.json'] == members['stage_v1/INTERPRETER.json']
      and interpreter['path'] == '/usr/bin/python3.14'
      and interpreter['pin'] == interpreter['after_pin'] == dict(bytes=7477160,
          sha256='52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41')
      and interpreter['metadata'] == interpreter['after_metadata']
      and freeze['interpreter'] == {k: interpreter[k] for k in ('path', 'pin')})
check('normal key and root', freeze['operation_key'] == 'ndu-training-dyadic-27-282018-r399-ai395-v2'
      and freeze['execution_root'] == NATIVE)
expected_request = dict(host='ai395', executable=interpreter['path'],
    args=['-I', '-S', '-B', NATIVE + '/RUN_ONCE.py', pin(freeze_raw)['sha256']],
    cwd=NATIVE, env={}, idempotency_key=freeze['operation_key'], timeout_seconds=70,
    cpu_quota_percent=100, memory_max_bytes=536870912, nice=15)
check('exact new normal request', json.loads(actual['H_REQUEST.NORMAL.original.json']) == expected_request
      and actual['H_REQUEST.NORMAL.original.json'] == members['stage_v1/H_REQUEST.RUN_ONCE.json']
      and pin(actual['H_REQUEST.NORMAL.original.json']) == dict(bytes=428,
          sha256='0a701bcf162e95eee6c1e94d5c9de5a26cc01ebfa99b66ebec8c0eb46732660d'))
inner = json.loads(actual['STAGE_RESULT.original.json'])
check('stage result original source binding', actual['STAGE_RESULT.original.json'] == members['stage_v1/RESULT.json']
      and inner['source_pin'] == pin(source['BOOTSTRAP.py'])
      and inner['config_pin'] == pin(source['CONFIG.STAGE.json']) and inner['peer_pin'] == cfg['peer_pin']
      and inner['passed'] and inner['stage_complete'] and inner['primary_error'] is None
      and not inner['secondary_errors'] and not inner['unaccepted_outputs'])
for row in inner['ancestors']:
    check('original held ancestor', row['before'] == row['opened']
          and row['before'][:5] == row['fd_after'][:5] == row['named_after'][:5]
          and stat.S_ISDIR(row['before'][2]) and not row['before'][2] & 0o022)
check('observed space and bounded work', inner['initial_free_bytes'] >= (256 << 20) + (8 << 20)
      and inner['final_free_bytes'] >= (256 << 20) + (4 << 20)
      and final['bytes_read'] <= 96 << 20 and final['bytes_written'] <= 8 << 20)
report = dict(schema='hepta.gate27.root-saved-stage-join.v1', status='PASS',
    check_count=len(CHECKS), checks=CHECKS, original_stage_job=JOB,
    normal_request=expected_request, normal_request_pin=pin(actual['H_REQUEST.NORMAL.original.json']),
    freeze_pin=pin(freeze_raw), candidate_calls=0, H_calls=0, current_interpreter_rehash=False)
output = json.dumps(report, separators=(',', ':'), sort_keys=True) + '\n'
path = BASE / 'R399_GATE27_V2_ROOT_STAGE_REVIEW.json'
with path.open('x') as stream:
    stream.write(output)
if path.read_text() != output:
    raise ValueError('whole report readback')
print(json.dumps(dict(status=report['status'], checks=report['check_count'], report=pin(output.encode()), path=str(path))))
