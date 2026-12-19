"""Independently receive existing V4 bytes; no package or model execution."""
import base64
import hashlib
import io
import json
from pathlib import Path
import zipfile

ROOT = Path('/dev/shm/hepta-env-original-archives/v4')
SHA = '112f3f904fd2862704a8abd289586a28b595192ff5c190decef41d40644f72fd'
VERSION = '2050:57207403:1555144:1797610644503142666:1797610644615139093'
ENV_SHA = '7911377d306e8d9b35f0efea6797d73301e648ecdecb36c170c03aac4184c764'
SOURCE_SHA = 'c53b1969fed2b19015529d7a15ed20bf39d6ca306ed15c15888afe6aaa1d9a0d'


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def main():
    chunks, observations, offset = [], [], 0
    for i in range(24):
        original = (ROOT / f'CHUNK_{i}.original.json').read_bytes()
        row = json.loads(original)
        b = base64.b64decode(row['data_base64'], validate=True)
        need(row['version'] == VERSION and row['size'] == 1555144, 'chunk identity')
        need(row['offset'] == offset and row['next_offset'] == offset + len(b), 'chunk cursor')
        need(row['chunk_sha256'] == sha(b), 'chunk SHA')
        need(row['eof'] is (i == 23) and len(b) == min(65536, 1555144 - offset), 'chunk size/EOF')
        observations.append({'offset': offset, 'bytes': len(b), 'sha256': sha(b),
                             'original_response_sha256': sha(original)})
        chunks.append(b)
        offset += len(b)
    raw = b''.join(chunks)
    need(len(raw) == 1555144 and sha(raw) == SHA, 'whole archive')
    ar_raw = (ROOT / 'ARCHIVE_RECEIPT.stdout.original.json').read_bytes()
    ar = json.loads(ar_raw)
    status_raw = (ROOT / 'ARCHIVE_STATUS.original.json').read_bytes()
    status = json.loads(status_raw)
    need(status['state'] == 'succeeded' and status['exit_code'] == 0, 'collector terminal')
    need(status['output_complete'] and status['output_durable'] and not status['timed_out'], 'collector logs')
    need(status['log_bytes']['stdout'] == {'seen': len(ar_raw), 'stored': len(ar_raw)}, 'stdout size')
    need(status['log_bytes']['stderr'] == {'seen': 0, 'stored': 0}, 'stderr size')
    need(ar['complete'] and not ar['science_executed'] and not ar['upstream_environment_prepared'], 'collector scope')
    need(ar['source']['sha256'] == SOURCE_SHA and ar['archive'] == {'bytes': len(raw), 'sha256': SHA}, 'collector identity')
    pins = {x['name']: x for x in ar['files']}
    need(len(pins) == len(ar['files']) == 27, 'declared unique members')
    members = []
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos = z.infolist()
        need(len(infos) == len(pins) and {x.filename for x in infos} == set(pins), 'exact members')
        need(sum(x.file_size for x in infos) == ar['raw_bytes'] == 4003697, 'raw bytes')
        need(z.testzip() is None, 'CRC')
        env = z.read('environment_receipt.json')
        need(len(env) == 13624 and sha(env) == ENV_SHA, 'environment receipt identity')
        old = Path('/workspace/hepta-ndu-research/publication_queue/desktop_encoder_environment_actual_20261218/v4_environment/stdout.original.json').read_bytes()
        need(env == old, 'original process stdout equality')
        body = json.loads(env)
        original_pins = dict(body['evidence'])
        original_pins['environment_receipt.json'] = {'bytes': len(env), 'sha256': sha(env)}
        need(set(original_pins) == set(pins), 'upstream original evidence set')
        need(body['environment_prepared'] is False, 'failed environment retained')
        for info in infos:
            name = info.filename
            need(Path(name).name == name and not info.is_dir(), 'flat original member')
            b = z.read(info)
            for pin in (pins[name], original_pins[name]):
                need(len(b) == pin['bytes'] and sha(b) == pin['sha256'], 'member bytes/SHA ' + name)
            members.append({'path': name, 'bytes': len(b), 'sha256': sha(b)})
    git_blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
    result = {'schema': 'hepta.environment-original-root-reception.v4', 'verified': True,
              'archive': {'bytes': len(raw), 'sha256': SHA, 'git_blob': git_blob},
              'version': VERSION, 'chunks': observations, 'members': members,
              'raw_bytes': 4003697, 'collector_source_sha256': SOURCE_SHA,
              'collector_receipt_sha256': sha(ar_raw), 'collector_status_sha256': sha(status_raw),
              'environment_receipt_sha256': ENV_SHA, 'environment_prepared': False,
              'metadata_resolution_completed': False, 'model_or_science_executed': False}
    (ROOT / 'evidence.original.zip').write_bytes(raw)
    (ROOT / 'ROOT_RECEPTION.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    print(json.dumps({'verified': True, 'archive': result['archive'], 'members': len(members), 'raw_bytes': 4003697}))


if __name__ == '__main__':
    main()
