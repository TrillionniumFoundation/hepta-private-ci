from pathlib import Path
import base64
import hashlib
import json
import os
import stat
import sys

BASE = Path('/home/qian-qi/hepta-cell-fcf2-moment-v2-source-20261225-v1')
DEST = Path('/home/qian-qi/hepta-cell-fcf2-selected-next-use-source-20261225-v1')
RECEIPT = Path('/home/qian-qi/hepta-cell-fcf2-selected-next-use-stage-20261225-v1.json')
TRANSFER_SHA = '6459fed7c88533d1d4d81f0bbd371b18cd909bc1ad7a7e3a2925abe510a8e6a8'

def require(ok, message):
    if not ok:
        raise RuntimeError(message)

def checked(path, absent=False):
    path = Path(path)
    require(path.is_absolute() and str(path) == os.path.normpath(path), 'canonical absolute path')
    current = Path('/')
    for index, part in enumerate(path.parts[1:]):
        current /= part
        if not os.path.lexists(current):
            require(absent and index == len(path.parts) - 2, 'existing ancestors')
            return path
        require(not current.is_symlink(), 'no aliased path')
        if index < len(path.parts) - 2:
            require(current.is_dir(), 'ordinary ancestor')
    return path

def digest(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def verify(raw, row):
    require(digest(raw) == {k: row[k] for k in ('bytes', 'sha256')}, 'exact member bytes')
    return raw

def read(path, row):
    path = checked(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= 1048576,
                'bounded single-link original')
        blocks = []
        while True:
            block = os.read(fd, 1048576)
            if not block:
                break
            blocks.append(block)
        after = os.fstat(fd)
        require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
                == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
                'original stable during read')
        return verify(b''.join(blocks), row)
    finally:
        os.close(fd)

def sync(path):
    fd = os.open(checked(path), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def put(path, raw):
    fd = os.open(checked(path, absent=True), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(raw)
        while view:
            size = os.write(fd, view)
            require(size > 0, 'short write')
            view = view[size:]
        os.fsync(fd)
    finally:
        os.close(fd)
    sync(path.parent)
    pin = digest(raw)
    read(path, pin)
    return {'path': str(path), **pin}

def relative(name):
    path = Path(name)
    require(name and not path.is_absolute() and '\x00' not in name
            and all(x not in ('', '.', '..') for x in name.split('/')), 'relative member')
    return path

def main():
    require(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv) == 2, 'exact isolated entry')
    raw = sys.stdin.buffer.read(1048577)
    require(len(raw) <= 1048576 and hashlib.sha256(raw).hexdigest() == sys.argv[1], 'bounded original transfer')
    envelope = json.loads(raw)
    transfer_raw = envelope['transfer_text'].encode()
    require(hashlib.sha256(transfer_raw).hexdigest() == TRANSFER_SHA, 'frozen agent source transfer')
    transfer = json.loads(transfer_raw)
    require(transfer['base_source_root'] == str(BASE) and len(transfer['base_files']) == 95
            and len(transfer['new_files']) == 5, 'exact original95 and new5')
    old_manifest = json.loads(read(BASE / 'SOURCE_MANIFEST.json', transfer['base_source_manifest']))
    require(transfer['base_files'] == old_manifest['files'], 'all and only original95 pins')
    require(not os.path.lexists(DEST) and not os.path.lexists(RECEIPT), 'new source and receipt only')
    checked(DEST.parent)
    files = {}
    for row in transfer['base_files']:
        name = relative(row['path']).as_posix()
        require(name not in files, 'unique base path')
        files[name] = read(BASE / name, row)
    for row in transfer['new_files']:
        name = relative(row['path']).as_posix()
        require(name not in files and row['before'] is None, 'new source path')
        files[name] = verify(base64.b64decode(row['content_base64'], validate=True), row)
    manifest_raw = verify(base64.b64decode(transfer['new_source_manifest']['content_base64'], validate=True),
                          transfer['new_source_manifest'])
    manifest = json.loads(manifest_raw)
    require(len(manifest['files']) == 100 and set(files) == {x['path'] for x in manifest['files']},
            'complete source frontier')
    for row in manifest['files']:
        verify(files[row['path']], row)
    files['SOURCE_MANIFEST.json'] = manifest_raw
    for name in ('EXECUTION_INPUTS.json', 'ROOT_GO.json'):
        row = envelope['controls'][name]
        files['contracts/' + name] = verify(row['text'].encode(), row)
    require(len(files) == 103 and sum(len(b) for b in files.values()) <= 8388608, 'bounded complete new source')
    os.mkdir(DEST, 0o700)
    sync(DEST.parent)
    pins = []
    for name, content in sorted(files.items()):
        target = DEST / name
        parent = DEST
        for part in Path(name).parts[:-1]:
            parent /= part
            if not os.path.lexists(parent):
                os.mkdir(parent, 0o700)
                sync(parent.parent)
            checked(parent)
        pins.append(put(target, content))
    for row in transfer['base_files']:
        read(BASE / row['path'], row)
    result = {'schema': 'hepta.root.selected-next-use-source-stage.v1', 'status': 'SOURCE_PREPARED_NOT_EXECUTED',
              'source_root': str(DEST), 'base_source_manifest': transfer['base_source_manifest'],
              'transfer_sha256': TRANSFER_SHA, 'request_sha256': sys.argv[1], 'files': pins,
              'source_count': 100, 'control_count': 2, 'Reader_calls': 0, 'native_calls': 0,
              'solver_calls': 0, 'label_or_E_payload_reads': 0}
    receipt = put(RECEIPT, (json.dumps(result, sort_keys=True, indent=2) + '\n').encode())
    print(json.dumps({'status': result['status'], 'receipt': receipt}), flush=True)

if __name__ == '__main__':
    main()
