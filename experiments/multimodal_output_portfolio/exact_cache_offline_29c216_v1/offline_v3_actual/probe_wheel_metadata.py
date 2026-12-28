"""Read complete pinned wheel metadata layouts; execute no package or model code."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import time
import zipfile

ROOT = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-desktop-projection-29c21622-v3')
OUT = ROOT / 'wheel_layout_probe_once_v1'


def main():
    start = time.monotonic()
    signal.signal(signal.SIGALRM, lambda *_: os._exit(124))
    signal.alarm(60)
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (30, 40))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    contract = (ROOT / 'source/DESKTOP_ENVIRONMENT_CONTRACT.json').read_bytes()
    assert hashlib.sha256(contract).hexdigest() == '5856f676c76f89b0731fe8b5e035ce11e013b29bf80ea678616a9a3b3bcd68cd'
    rows = json.loads(contract)['wheels']
    assert len(rows) == 39 and not OUT.exists()
    result = []
    for row in rows:
        path = ROOT / 'shared_environment_v1/wheelhouse' / row['filename']
        assert path.resolve() == path and not any(p.is_symlink() for p in (path, *path.parents))
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as handle:
            before = os.fstat(handle.fileno())
            assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_uid == os.geteuid()
            digest = hashlib.sha256()
            for block in iter(lambda: handle.read(65536), b''):
                digest.update(block)
            assert before.st_size == row['bytes'] and digest.hexdigest() == row['sha256']
            handle.seek(0)
            with zipfile.ZipFile(handle) as archive:
                entries = [x for x in archive.infolist() if x.filename.endswith('.dist-info/METADATA')]
                assert len(entries) <= 128 and all(x.file_size <= 1 << 20 for x in entries)
                metadata = []
                for entry in entries:
                    raw = archive.read(entry)
                    metadata.append({'name': entry.filename, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(), 'top_level': len(Path(entry.filename).parts) == 2})
            token = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
            assert token(before) == token(os.fstat(handle.fileno())) == token(path.stat())
        result.append({'filename': row['filename'], 'package': row['name'], 'version': row['version'], 'whole_bytes': row['bytes'], 'whole_sha256': row['sha256'], 'expected_metadata': {'bytes': row['metadata_bytes'], 'sha256': row['metadata_sha256']}, 'entries': metadata})
    report = {'schema': 'ndu.wheel-metadata-layout-observation.v1', 'rows': result, 'source_contract_sha256': hashlib.sha256(contract).hexdigest(), 'elapsed_seconds': time.monotonic() - start, 'package_execution': 0, 'model_calls': 0, 'HTTP_calls': 0}
    raw = (json.dumps(report, sort_keys=True, separators=(',', ':')) + '\n').encode()
    OUT.mkdir(mode=0o700)
    with (OUT / 'REPORT.json').open('xb') as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    for p in (OUT, ROOT):
        fd = os.open(p, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    assert (OUT / 'REPORT.json').read_bytes() == raw
    print(json.dumps({'report_bytes': len(raw), 'report_sha256': hashlib.sha256(raw).hexdigest(), 'wheels': 39, 'multiple_metadata': [row['package'] for row in result if len(row['entries']) != 1]}, sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
