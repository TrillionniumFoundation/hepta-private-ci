"""Create-only private transport for known historical replay; never executes its files."""
import base64
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import zlib

KNOWN_HISTORICAL_REPLAY = True
ROOT = Path('/home/qian/hepta-hia-release-e8e4620c-270d-r3/binary-readiness-v1/ordinary-stdio/workspace/c072-conditional-native-restore-20261230-v2')
PROTOCOL_SHA = 'd537890d8bd066f48e57dfd0d4e7774e989018ed8e3dff8519d160936b9a9359'


def need(condition, code):
    if not condition:
        raise RuntimeError(code)


def main():
    os.umask(0o077)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    encoded = sys.stdin.buffer.read(1048577)
    need(len(encoded) <= 1048576, 'STAGING_TRANSFER_CAP')
    compressed = base64.b64decode(encoded, validate=True)
    decompressor = zlib.decompressobj()
    raw = decompressor.decompress(compressed, 1048577)
    need(len(raw) <= 1048576 and decompressor.eof and not decompressor.unused_data and
         not decompressor.unconsumed_tail, 'STAGING_REQUEST_CAP_OR_TRAILING_DATA')
    payload = json.loads(raw)
    need(set(payload) == {'files'} and len(payload['files']) == 21, 'EXACT_STAGING_FILE_COUNT')
    decoded = {}
    for name, item in payload['files'].items():
        parts = Path(name).parts
        need((len(parts) == 1 or (len(parts) == 2 and parts[0] == 'inputs')) and
             all(part not in ('', '.', '..') for part in parts), 'STAGING_PATH_DOMAIN')
        data = base64.b64decode(item['base64'], validate=True)
        need(len(data) == item['bytes'] and len(data) <= 1048576 and
             hashlib.sha256(data).hexdigest() == item['sha256'], 'STAGING_INPUT_SHA')
        decoded[name] = data
    protocol = json.loads(decoded['PROTOCOL.json'])
    need(hashlib.sha256(decoded['PROTOCOL.json']).hexdigest() == PROTOCOL_SHA,
         'FROZEN_PROTOCOL_SHA')
    expected = set(protocol['source_files_sha256']) | {'PROTOCOL.json', 'PROTOCOL_ZH.md'}
    expected.update('inputs/' + name for name in protocol['input_files'])
    need(set(decoded) == expected, 'EXACT_FROZEN_STAGING_SET')
    for name, sha in protocol['source_files_sha256'].items():
        need(hashlib.sha256(decoded[name]).hexdigest() == sha, 'FROZEN_SOURCE_SHA')
    for name, item in protocol['input_files'].items():
        data = decoded['inputs/' + name]
        need(hashlib.sha256(data).hexdigest() == item['sha256'] and len(data) == item['bytes'],
             'FROZEN_INPUT_SHA')
    need(ROOT.parent.is_dir() and ROOT.parent.resolve(strict=True) == ROOT.parent,
         'EXISTING_WORKSPACE_REQUIRED')
    ROOT.mkdir(mode=0o700, exist_ok=False)
    (ROOT / 'inputs').mkdir(mode=0o700, exist_ok=False)
    records = {}
    for name, data in sorted(decoded.items()):
        path = ROOT / name
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        st = path.lstat()
        need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_uid == os.geteuid() and
             stat.S_IMODE(st.st_mode) == 0o600, 'PRIVATE_STAGED_FILE')
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        need(sha == hashlib.sha256(data).hexdigest(), 'STAGED_READBACK_SHA')
        records[name] = {'bytes': st.st_size, 'sha256': sha, 'mode': '0600'}
    result = {'schema': 'hepta.known-historical-replay.create-only-staging.v1',
              'known_historical_replay': True, 'status': 'PASS_CREATE_ONLY_PRIVATE_STAGING',
              'protocol_sha256': PROTOCOL_SHA, 'files': records, 'runtime_started': False,
              'HIA_ABI_calls': 0, 'model_calls': 0, 'patch_calls': 0, 'restore_calls': 0}
    with (ROOT / 'STAGING_RECEIPT.public.json').open('x') as stream:
        json.dump(result, stream, sort_keys=True, indent=2)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps({'status': result['status'], 'files': len(records),
                      'protocol_sha256': PROTOCOL_SHA,
                      'receipt_sha256': hashlib.sha256((ROOT/'STAGING_RECEIPT.public.json').read_bytes()).hexdigest()}))


if __name__ == '__main__':
    main()
