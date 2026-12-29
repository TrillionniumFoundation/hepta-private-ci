"""Read-only inventory of the timed-out source installation; no candidate import."""
from pathlib import Path
import hashlib
import json
import os
import resource
import signal
import stat
import time
import zipfile

ROOT = Path('/home/qian-qi/work/ndu-joint-raw-gain-29c21622-v1r1')
ARCHIVE = Path(str(ROOT) + '.SOURCE_ORIGINALS.zip')
DEST = ROOT / 'source_package'
OUTPUT = ROOT / 'SOURCE_INSTALL_INSPECTION_v1.json'
SOURCE_SHA = 'a293a7dc5233ed8d21eb196d7de9b07366ed5496bf2db4ea1b9c602701f055e4'
ARCHIVE_SHA = 'f745c0695abf26dd0c4f80867213754f7905eaf3c737a01504a2cb6d8506452a'

def pin(b):
    return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}

def main():
    start = time.monotonic()
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (60, 75))
    resource.setrlimit(resource.RLIMIT_FSIZE, (512 << 10, 512 << 10))
    signal.signal(signal.SIGALRM, lambda *_: os._exit(124))
    signal.alarm(120)
    if OUTPUT.exists():
        raise FileExistsError(str(OUTPUT))
    raw = ARCHIVE.read_bytes()
    assert pin(raw) == {'bytes': 982486, 'sha256': ARCHIVE_SHA}
    with zipfile.ZipFile(ARCHIVE) as z:
        names = z.namelist()
        assert len(names) == len(set(names)) == 241
        mraw = z.read('SOURCE_MANIFEST.json')
        assert pin(mraw)['sha256'] == SOURCE_SHA
        wanted = dict(json.loads(mraw)['files'])
        wanted['SOURCE_MANIFEST.json'] = pin(mraw)
        assert set(wanted) == set(names)
        for n in names:
            assert pin(z.read(n)) == wanted[n]
    installed = []
    missing = []
    mismatched = []
    for n in names:
        p = DEST / n
        if not p.exists():
            missing.append(n)
            continue
        before = p.lstat()
        assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1
        b = p.read_bytes()
        after = p.lstat()
        assert (before.st_ino, before.st_size, before.st_mtime_ns) == (after.st_ino, after.st_size, after.st_mtime_ns)
        observed = pin(b)
        item = {'name': n, 'actual': observed, 'expected': wanted[n], 'mode': stat.S_IMODE(after.st_mode)}
        installed.append(item)
        if observed != wanted[n]:
            mismatched.append(n)
    observed_names = []
    if DEST.exists():
        for p in DEST.rglob('*'):
            if p.is_symlink():
                raise ValueError('Unexpected symlink')
            if p.is_file():
                observed_names.append(p.relative_to(DEST).as_posix())
                assert len(observed_names) <= 512
    extra = sorted(set(observed_names) - set(names))
    result = {'schema': 'ndu.joint-raw-gain.source-install-inspection.v1',
              'original_install_job': '1a2bb1a8e24-49c7-41f0', 'original_install_exit_code': 124,
              'archive': pin(raw), 'source_manifest_sha256': SOURCE_SHA,
              'installed': installed, 'missing': missing, 'mismatched': mismatched, 'extra': extra,
              'all_expected_source_bytes_present': not missing and not mismatched and not extra,
              'original_install_success_claimed': False, 'candidate_imports_or_scientific_calls': 0,
              'wall_seconds': time.monotonic() - start}
    data = (json.dumps(result, sort_keys=True, indent=2) + '\n').encode()
    with OUTPUT.open('xb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    assert OUTPUT.read_bytes() == data
    print(json.dumps({'output': str(OUTPUT), 'result': pin(data), 'installed': len(installed),
                      'missing': len(missing), 'mismatched': len(mismatched), 'extra': len(extra),
                      'all_expected_source_bytes_present': result['all_expected_source_bytes_present']}), flush=True)

if __name__ == '__main__':
    main()
