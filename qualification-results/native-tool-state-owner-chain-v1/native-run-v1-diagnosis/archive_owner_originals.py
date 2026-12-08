"""Create-only, read-only recovery of the already terminated Tool v1 run.

This archives indexed evidence, not signer seeds. It executes no learned code,
starts no worker, retries no operation, and changes no original file.
"""
import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import stat
import tarfile
import time

REALM = Path('/home/qian-qi/hepta-cell-native-tool-owner-ca1a-20261208-v1-assets/native-run')
GATE = Path('/home/qian-qi/hepta-cell-closure-ca1a-native-tool-owner-gate-20261208-v1')
OUT = Path('/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261208-recovery/cell-native-tool-owner-v1-safe-originals')
INDEX_SHA = '46c629f7ffff26bd411145686d0e1caa272b8d7c5807a79446ebed232f07b412'
SEEDS = {f'learning-custody/{role}.seed' for role in ('root', 'generator', 'observer', 'evaluator')}
GATE_FILES = ('CONFIG-ORIGINAL.json', 'EXECUTION-ORIGINAL-INDEX.json', 'INTENT.json',
              'RESULT.json', 'SOURCE-AFTER.json', 'TEST.stderr', 'TEST.stdout')
STAGES = ('restored', 'restored/INTENT.json', 'restored/worker',
          'restored/worker/PREPARATION.json', 'restored/worker/STARTED.json',
          'restored/worker/TERMINAL.json', 'RESTORE-RETURN.json',
          'WITHDRAWAL-RETURN.json', 'CHAIN.json')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False) + '\n').encode()


def save(name, data):
    with (OUT / name).open('xb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def read(root, relative):
    parts = PurePosixPath(relative).parts
    if not parts or relative != '/'.join(parts) or any(p in ('', '.', '..') for p in parts):
        raise ValueError('noncanonical relative original path')
    if PurePosixPath(relative).is_absolute() or root.resolve() != root:
        raise ValueError('absolute or linked original path')
    current = root
    for part in parts[:-1]:
        current = current / part
        if not stat.S_ISDIR(current.lstat().st_mode):
            raise ValueError('original parent is not a real directory')
    fd = os.open(root / relative, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > 8 * 1024 * 1024:
            raise ValueError('original is not a bounded unlinked regular file')
        data = stream.read(8 * 1024 * 1024 + 1)
        after = os.fstat(stream.fileno())
        identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_nlink)
        if identity(before) != identity(after) or len(data) != before.st_size:
            raise ValueError('original changed during read')
    return data, {'bytes': len(data), 'sha256': digest(data), 'mtime_ns': before.st_mtime_ns,
                  'device': before.st_dev, 'inode': before.st_ino, 'mode': stat.S_IMODE(before.st_mode)}


def main():
    start, cpu = time.perf_counter_ns(), time.process_time_ns()
    OUT.mkdir(mode=0o700)
    save('ATTEMPT.json', encoded({'schema': 'hepta.read-only-original-archive-attempt.v1',
         'original_job': '1a2561427c9-e37d-1ca62', 'original_index_sha256': INDEX_SHA,
         'realm': str(REALM), 'gate': str(GATE), 'excluded_seed_paths': sorted(SEEDS),
         'source_sha256': digest(Path(__file__).read_bytes()), 'new_workers': 0,
         'new_tool_calls': 0, 'independent_science_n': 0, 'retry_authorized': False}))
    try:
        index_data, _ = read(GATE, 'EXECUTION-ORIGINAL-INDEX.json')
        if digest(index_data) != INDEX_SHA:
            raise ValueError('original index identity changed')
        index = json.loads(index_data)
        if len(index) != 90 or sum(v['bytes'] for v in index.values()) != 4389384:
            raise ValueError('unexpected original population')
        if {p for p in index if p.endswith('.seed')} != SEEDS:
            raise ValueError('unexpected signer seed inventory')
        files, originals = {}, {}
        for relative, expected in sorted(index.items()):
            if relative in SEEDS:
                if expected['bytes'] != 32:
                    raise ValueError('unexpected excluded seed size')
                continue  # Never open or read these private original bytes.
            data, metadata = read(REALM, relative)
            if {k: metadata[k] for k in ('bytes', 'sha256')} != expected:
                raise ValueError('indexed original changed: ' + relative)
            files['realm/' + relative] = data
            originals['realm/' + relative] = metadata
        for relative in GATE_FILES:
            data, metadata = read(GATE, relative)
            files['gate/' + relative] = data
            originals['gate/' + relative] = metadata
        if originals['gate/RESULT.json']['sha256'] != '8f0656d9d16a83c46f2e16c05b11144afe62798a65b1b34cbb85a960ea5558fe':
            raise ValueError('gate original result changed')
        if originals['gate/TEST.stderr']['sha256'] != '44971a067041d846a22db07e7ee616e97a312fb1035ab29aaddce50efe69676b':
            raise ValueError('gate original stderr changed')
        stages = {}
        for relative in STAGES:
            try:
                s = (REALM / relative).lstat()
                stages[relative] = {'exists': True, 'mode': s.st_mode, 'bytes': s.st_size, 'mtime_ns': s.st_mtime_ns}
            except FileNotFoundError:
                stages[relative] = {'exists': False}
        observed = []
        for parent, directories, names in os.walk(REALM, followlinks=False):
            for name in directories:
                if (Path(parent) / name).is_symlink():
                    raise ValueError('unexpected linked directory in original realm')
            observed.extend(str((Path(parent) / name).relative_to(REALM)) for name in names)
        reconciliation = {'schema': 'hepta.original-tool-stage-reconciliation.v1',
            'stage_path_status': stages, 'indexed_original_files': len(index),
            'observed_file_paths': sorted(observed), 'not_indexed_now': sorted(set(observed) - set(index)),
            'indexed_but_missing_now': sorted(set(index) - set(observed)),
            'interpretation': 'Absence of STARTED or INTENT is no observed startup evidence; this is not a process-execution proof.',
            'new_workers': 0, 'new_tool_calls': 0, 'independent_science_n': 0}
        manifest = {'schema': 'hepta.complete-safe-tool-original-archive.v1',
            'original_index_sha256': INDEX_SHA, 'originals': originals,
            'excluded_private_originals': {p: index[p] for p in sorted(SEEDS)},
            'excluded_bytes': sum(index[p]['bytes'] for p in SEEDS), 'secret_bytes_read': 0,
            'original_member_count': len(files), 'archive_is_not_a_native_authority_grant': True}
        files['ARCHIVE-MANIFEST.json'] = encoded(manifest)
        files['STAGE-RECONCILIATION.json'] = encoded(reconciliation)
        save('ARCHIVE-MANIFEST.json', files['ARCHIVE-MANIFEST.json'])
        save('STAGE-RECONCILIATION.json', files['STAGE-RECONCILIATION.json'])
        with (OUT / 'originals.tar.gz').open('xb') as raw:
            with gzip.GzipFile(fileobj=raw, mode='wb', filename='', mtime=0) as compressed:
                with tarfile.open(fileobj=compressed, mode='w|', format=tarfile.PAX_FORMAT) as archive:
                    for name, data in sorted(files.items()):
                        info = tarfile.TarInfo(name)
                        info.size, info.mode, info.mtime = len(data), 0o600, 0
                        archive.addfile(info, io.BytesIO(data))
            raw.flush()
            os.fsync(raw.fileno())
        packed = (OUT / 'originals.tar.gz').read_bytes()
        result = {'status': 'ORIGINALS_VERIFIED_AND_ARCHIVED', 'archive_path': str(OUT / 'originals.tar.gz'),
            'archive_bytes': len(packed), 'archive_sha256': digest(packed),
            'manifest_sha256': digest(files['ARCHIVE-MANIFEST.json']),
            'original_member_count': len(originals), 'realm_originals': len(index) - len(SEEDS),
            'excluded_private_original_count': len(SEEDS), 'excluded_private_bytes': 128,
            'second_worker_started_record_exists': stages['restored/worker/STARTED.json']['exists'],
            'total_wall_ns': time.perf_counter_ns() - start, 'total_cpu_ns': time.process_time_ns() - cpu,
            'new_workers': 0, 'new_tool_calls': 0, 'independent_science_n': 0}
        save('RESULT.json', encoded(result))
        directory = os.open(OUT, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
        print(json.dumps(result, sort_keys=True))
    except Exception as error:
        save('FAILURE.json', encoded({'error_type': type(error).__name__, 'error': str(error),
             'total_wall_ns': time.perf_counter_ns() - start, 'retry_authorized': False}))
        raise


if __name__ == '__main__':
    main()
