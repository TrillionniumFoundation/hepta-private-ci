from pathlib import Path
import gzip
import hashlib
import io
import json
import os
import tarfile

ROOT = Path('/workspace/scratch/282018167c22')
OUT = ROOT / 'r391_u8_stage_observation'
OLD = ROOT / 'r389_u8_readonly_recovery_v1'
JOB = '1a2d181d2f0-5600-dd4'
REMOTE = '5028c63b-60b4-4906-9abf-728055da6c4a'
DIGEST = '75c030fd1b6cf33751c63b5356b99812fdd781d2426147e255f38b9b0d2b4fd1'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def oid(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()


def original(name):
    raw = (OUT / name).read_bytes()
    return json.loads(raw), raw


def body(envelope):
    assert envelope.get('isError') is False
    blocks = [x['text'] for x in envelope['content'] if x['type'] == 'text']
    assert len(blocks) == 1
    return json.loads(blocks[0])


def create(name, raw):
    with (OUT / name).open('xb') as handle:
        assert handle.write(raw) == len(raw)
        handle.flush()
        os.fsync(handle.fileno())


packet = (OLD / 'U8_RECOVERY_COMPLETE.json').read_bytes()
assert (len(packet), sha(packet), oid(packet)) == (
    1142719, '9be6f3106125a0a1e135857da2c920f29504aa15f61295e5d6d0bb4c06dabf73',
    '457632e7817a0a5b7e8b5fb570e656b380756742')
members = {}
for row in json.loads(packet)['files']:
    raw = row['text'].encode()
    name = row['name']
    assert name not in members and not Path(name).is_absolute() and '..' not in Path(name).parts
    assert (len(raw), sha(raw)) == (row['bytes'], row['sha256'])
    members[name] = raw
assert len(members) == 45
request, _ = original('REQUEST.original.json')
dispatch, _ = original('DISPATCH.original.json')
status, _ = original('STATUS.original.json')
page, _ = original('READ.0.original.json')
dispatch, status, page = body(dispatch), body(status), body(page)
assert dispatch['reused'] is False and dispatch['local_record_pending'] is False
job = dispatch['job']
assert (job['id'], job['host'], job['request_digest']) == (JOB, 'rog', DIGEST)
assert job['args'] == ['-c', request['command']]
assert job['idempotency_key'] == request['idempotency_key']
assert job['launch_state'] == 'launched' and job['launch_error'] is None
assert status['job_id'] == page['job_id'] == JOB
assert status['state'] == 'succeeded' and status['exit_code'] == 0
assert status['output_complete'] and status['output_durable']
assert status['terminal_publication_confirmed'] and not status['timed_out']
streams = {}
for name, length in [('stdout', 2177), ('stderr', 0)]:
    item = page[name]
    raw = bytes.fromhex(item['bytes_hex'])
    assert item['text'].encode() == raw
    assert item['offset'] == 0 and item['next_offset'] == item['size'] == len(raw) == length
    assert item['eof'] is True
    assert status['log_bytes'][name] == dict(seen=length, stored=length)
    assert status['log_synced'][name] and not status['log_truncated'][name]
    assert status['log_errors'][name] is None
    streams[name] = raw
    create(name + '.original', raw)
result = json.loads(streams['stdout'])
old = json.loads((OLD / '1a2d05d7659-17916-ce3.stdout.original').read_bytes())
assert result['job_id'] == REMOTE and result['local_state_at_snapshot'] == 'unknown'
assert result['provider_error'] == dict(
    module='hepta_colab', **{'class': 'IntegrityError'},
    code='fixed_cloud_runtime_no_longer_exists')
assert result['provider_observation'] == 'UNAVAILABLE_NO_REMOTE_OBJECT_READS'
assert result['objects'] == [] and result['read_calls_attempted'] == 0
assert result['observation_only'] and result['original_profile_reused']
assert all(result[key] is False for key in (
    'terminal_job_transition', 'historical_nonexecution_inferred',
    'release_authorized', 'resume_authorized', 'scientific_dispatch_authorized',
    'account_bootstrap_or_job_state_written'))
without_new_code = json.loads(streams['stdout'])
del without_new_code['provider_error']['code']
assert without_new_code == old
report = dict(
    schema='hepta.u8.root-original-stage-observation.v1', status='PASS',
    h_job_id=JOB, h_request_digest=DIGEST, original_provider_job_id=REMOTE,
    original_request_id='ndu-owned-generation8-282018-colab-qiqian-v1',
    complete_prior_packet_members=45,
    streams={k: dict(bytes=len(v), sha256=sha(v)) for k, v in streams.items()},
    full_prior_observation_equal_except_new_safe_error_code=True,
    new_current_observation='The normal provider identity check reports fixed_cloud_runtime_no_longer_exists.',
    historical_scientific_result='UNKNOWN',
    historical_nonexecution_proved=False, remote_object_reads=0,
    old_job_terminal_state_modified=False, new_scientific_dispatches=0,
    authentication_cache_writes_not_excluded=True,
    next_step='Review normal missing-runtime retirement and original-result preservation; do not edit guards, ledger, cache, or reservations.')
create('ROOT_SAVED_JOIN.json', (json.dumps(report, indent=2) + '\n').encode())
selected = [(p.name, p.read_bytes()) for p in sorted(OUT.iterdir()) if p.is_file()]
selected.append(('prior/U8_RECOVERY_COMPLETE.original.json', packet))
manifest = [dict(name=name, bytes=len(raw), sha256=sha(raw)) for name, raw in selected]
manifest_raw = (json.dumps(manifest, indent=2) + '\n').encode()
create('COMPLETE_ARCHIVE_MANIFEST.json', manifest_raw)
selected.append(('COMPLETE_ARCHIVE_MANIFEST.json', manifest_raw))
buffer = io.BytesIO()
with gzip.GzipFile(fileobj=buffer, mode='wb', mtime=0) as zipped:
    with tarfile.open(fileobj=zipped, mode='w|') as archive:
        for name, raw in selected:
            info = tarfile.TarInfo(name)
            info.mode, info.size, info.mtime = 0o600, len(raw), 0
            archive.addfile(info, io.BytesIO(raw))
archive_raw = buffer.getvalue()
with tarfile.open(fileobj=io.BytesIO(archive_raw), mode='r:gz') as archive:
    assert archive.getnames() == [name for name, _ in selected]
    for name, raw in selected:
        assert archive.extractfile(name).read() == raw
filename = 'NDU_U8_Original_Runtime_Observation_R391.private.tar.gz'
create(filename, archive_raw)
answer = dict(status='PASS', archive=filename, bytes=len(archive_raw),
              sha256=sha(archive_raw), members=len(selected), scientific_result='UNKNOWN')
create('ARCHIVE_RESULT.json', (json.dumps(answer, indent=2) + '\n').encode())
print(json.dumps(answer))
