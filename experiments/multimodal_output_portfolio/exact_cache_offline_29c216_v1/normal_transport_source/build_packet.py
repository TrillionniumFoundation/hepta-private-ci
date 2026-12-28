"""Package only 75 already completed original normal controls, without reserializing them."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import zipfile

BASE = Path('/workspace/scratch/29c21622cfa1')
OUT = BASE / 'root_range_normal_transport_v1'
REQUESTS = BASE / 'runtime_hia_exact_wheel_cache_recovery_v3/metadata/ALL75_NORMAL_REQUESTS.json'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def inner(raw):
    value = json.loads(raw)
    if 'content' in value:
        assert not value.get('isError')
        if value.get('structuredContent') is not None:
            value = value['structuredContent']
        else:
            texts = [row['text'] for row in value['content'] if row.get('type') == 'text']
            assert len(texts) == 1
            value = json.loads(texts[0])
    return value


def write(path, raw):
    with path.open('xb') as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    assert path.read_bytes() == raw


def main():
    expected_raw = REQUESTS.read_bytes()
    assert pin(expected_raw) == {'bytes': 70558, 'sha256': '2d6cdd5cdacf541db0f5c028787fd358876f059dbeb35d9bce289f99e1231f60'}
    expected = json.loads(expected_raw)
    assert len(expected) == 75
    payload, sources, jobs = {}, {}, []
    for index in range(75):
        label = 'segment_%04d' % index
        folder = BASE / ('root_ai395_range_actual_v3' if index <= 8 else 'ndu_range_remaining_actual_v3') / 'segments' / label
        names = {'REQUEST': 'REQUEST.json', 'START': 'START_ORIGINAL.json', 'STATUS': 'STATUS_ORIGINAL.json', 'LOGS': 'LOGS_ORIGINAL.json'} if index <= 8 else {key: key + '.original.json' for key in ('REQUEST', 'START', 'STATUS', 'LOGS')}
        raw = {key: (folder / name).read_bytes() for key, name in names.items()}
        request = json.loads(raw['REQUEST'])
        start, status, logs = [inner(raw[key]) for key in ('START', 'STATUS', 'LOGS')]
        assert expected[index]['segment_id'] == index and canonical(request) == canonical(expected[index]['request'])
        job = start['job']['id']
        assert status['job_id'] == logs['job_id'] == job and start['launch']['ok'] is True
        assert status['state'] == 'succeeded' and status['exit_code'] == 0
        assert all(status[k] is True for k in ('output_complete', 'output_durable', 'terminal_publication_confirmed'))
        assert all(status[k] is False for k in ('automatic_retry', 'timed_out', 'cancelled'))
        for key in ('args', 'cwd', 'executable', 'host', 'idempotency_key'):
            assert start['job'][key] == request[key]
        for key in ('stdout', 'stderr'):
            row = logs[key]
            body = bytes.fromhex(row['bytes_hex'])
            assert row['offset'] == 0 and row['next_offset'] == row['size'] == len(body)
            assert row['eof'] is True and row['text'].encode() == body
            assert status['log_bytes'][key] == {'seen': len(body), 'stored': len(body)}
            assert status['log_errors'][key] is None and status['log_synced'][key] is True and status['log_truncated'][key] is False
        assert logs['stderr']['size'] == 0 and json.loads(logs['stdout']['text'])['passed'] is True
        jobs.append(job)
        for key in names:
            name = label + '/' + key + '.original.json'
            payload[name] = raw[key]
            sources[name] = {'local_path': str(folder / names[key]), **pin(raw[key]), 'job_id': job}
    assert len(jobs) == len(set(jobs)) == 75 and len(payload) == 300
    manifest = {'schema': 'ndu.range-normal-original-transport.v1', 'files': {name: pin(raw) for name, raw in payload.items()}, 'jobs': jobs, 'normal_requests': pin(expected_raw)}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for name, raw in sorted({**payload, 'MANIFEST.json': canonical(manifest)}.items()):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.external_attr = 0o100600 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, raw)
    packed = buf.getvalue()
    packet = canonical({'schema': 'ndu.range-normal-materialize-packet.v1', 'archive': pin(packed), 'manifest': pin(canonical(manifest)), 'base64': base64.b64encode(packed).decode()})
    assert len(packet) < 1 << 20 and sum(map(len, payload.values())) < 8 << 20
    write(OUT / 'NORMALS.original.zip', packed)
    write(OUT / 'PACKET.original.json', packet)
    write(OUT / 'SOURCE_ORIGINALS.json', canonical(sources))
    write(OUT / 'MANIFEST.json', canonical(manifest))
    print(json.dumps({'files': len(payload), 'jobs': len(jobs), 'archive': pin(packed), 'packet': pin(packet), 'expanded_bytes': sum(map(len, payload.values()))}, sort_keys=True))


if __name__ == '__main__':
    main()
