"""One create-only byte staging operation. No payload import or provider call."""
import time
START_WALL = time.monotonic()
START_CPU = time.process_time()
import ast
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import stat
import sys
import zipfile

ZIP = Path('/tmp/hepta_fresh5_legacy_terminal235_account_entry_20261201.zip')
TARGET = Path('/tmp/hepta_fresh5_legacy_terminal235_account_entry_20261201')
ZIP_PIN = {'bytes': 610108, 'sha256': 'e3c4663eb9a08fe0dbfbe3bb720c62fb01d4492817acfcf55185bf893525b8c2'}
PROTOCOL_PIN = {'bytes': 2174, 'sha256': '09ab5122e8b04894533542749d83f8c1d869fea3d6acb8e931f2293490385c99'}
REQUEST = 'wsp-fresh5-legacy-terminal235-retained32-4cbd-v1'
NAMES = {'PROTOCOL.json', 'account_run.py', 'kaggle_jobs.py', 'kaggle_transport.py',
         'kaggle_create_only.py', 'payload.py', 'DATASET_BINDING.private.json'}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def pin(body):
    return {'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def main():
    os.umask(0o077)
    venv = Path.home() / '.local/share/hepta-kaggle/venv'
    require(sys.executable == str(venv / 'bin/python') and sys.prefix == str(venv)
            and sys.prefix != sys.base_prefix, 'original formal interpreter')
    resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 << 20, 16 << 20))
    fd = os.open(ZIP, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and before.st_size == ZIP_PIN['bytes'], 'bounded ordinary stage ZIP')
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            raw = stream.read(1048577)
        after = os.fstat(fd)
        require(all(getattr(before, k) == getattr(after, k) for k in
                    ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')),
                'source ZIP changed')
    finally:
        os.close(fd)
    require(pin(raw) == ZIP_PIN, 'whole stage ZIP identity')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        require(len(z.namelist()) == 7 and set(z.namelist()) == NAMES,
                'exact seven stage files')
        require(all(i.file_size <= 1048576 for i in z.infolist())
                and sum(i.file_size for i in z.infolist()) == 896491,
                'fixed uncompressed input bound')
        require(z.testzip() is None, 'whole stage ZIP CRC')
        values = {n: z.read(n) for n in sorted(NAMES)}
    require(pin(values['PROTOCOL.json']) == PROTOCOL_PIN, 'frozen account protocol')
    p = json.loads(values['PROTOCOL.json'])
    require(p['request_id'] == REQUEST and
            p['status'] == 'FROZEN_FOR_ONE_PRIVATE_LEGACY_TERMINAL_KAGGLE_REQUEST',
            'one frozen compatibility request')
    expected = dict(p['source_files'])
    expected['payload.py'] = p['payload']
    expected['DATASET_BINDING.private.json'] = p['dataset_binding']
    require(set(expected) == NAMES - {'PROTOCOL.json'}, 'exact source inventory')
    for name, expected_pin in expected.items():
        require(pin(values[name]) == expected_pin, 'complete file identity')
        if name.endswith('.py'):
            ast.parse(values[name], filename=name)
    TARGET.mkdir(mode=0o700, exist_ok=False)
    sync_dir(TARGET.parent)
    for name, body in values.items():
        with (TARGET / name).open('xb') as stream:
            require(stream.write(body) == len(body), 'short stage write')
            stream.flush()
            os.fsync(stream.fileno())
        require((TARGET / name).read_bytes() == body, 'staged complete bytes differ')
    sync_dir(TARGET)
    receipt = {'schema': 'hepta-legacy-terminal235-source-stage-v1',
               'status': 'COMPLETE', 'archive': ZIP_PIN,
               'files': {name: pin(body) for name, body in values.items()},
               'all_crc_and_complete_bytes_equal': True,
               'private_array_decodes': 0, 'ELF_execution': 0,
               'model_calls': 0, 'provider_calls': 0,
               'self_cpu_prefix_seconds': time.process_time() - START_CPU,
               'wall_prefix_seconds': time.monotonic() - START_WALL,
               'final_receipt_and_exit_tail_unmeasured': True}
    raw = (json.dumps(receipt, sort_keys=True, indent=2) + '\n').encode()
    with (TARGET / 'SOURCE_STAGE.json').open('xb') as stream:
        require(stream.write(raw) == len(raw), 'short receipt')
        stream.flush()
        os.fsync(stream.fileno())
    sync_dir(TARGET)
    print(json.dumps(receipt, sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
