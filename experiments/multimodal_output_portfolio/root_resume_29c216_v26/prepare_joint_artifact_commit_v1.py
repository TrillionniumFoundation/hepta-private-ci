"""Prepare one reviewable Git commit containing complete existing experiment bytes.

No scientific replay and no push. A later root action may publish the prepared
commit after checking the exact parent, tree and complete file list.
"""
from pathlib import Path
import hashlib, json, os, resource, signal, stat, subprocess, time, zipfile

ROOT = Path('/home/qian-qi/work/ndu-artifact-publication-29c21622-v1')
REPO = ROOT / 'repo.git'
BASE = '1237178dd4fa99f429e35993f20df6c7465b47ea'
BRANCH = 'research/ndu-output-control-20261225-29c216'
URL = 'https://github.com/TrillionniumFoundation/hepta-private-ci.git'
PRODUCER = Path('/home/qian-qi/work/ndu-joint-raw-gain-29c21622-v1r1/first_fixed_vector_v1r1')
CONSUMER = Path('/home/qian-qi/work/ndu-joint-raw-gain-causal-reader-29c21622-v1r1')
PREFIX = 'experiments/multimodal_output_portfolio/joint_raw_gain_retention_29c216_v1r1/actual'
EXPECTED_ARCHIVE = {'bytes': 118415690, 'sha256': '39b165f3ac44e952f2557b4f781828bfb0b3b0bc15fddc038ce7281e668231fa'}
STAGE = ROOT / 'prepared_joint_originals_v1'
FILES = STAGE / 'files'
CHUNK = 16 << 20
index = {}


def sync(directory):
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def save(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    sync(path.parent)
    if path.read_bytes() != raw:
        raise ValueError('Complete create-only readback')
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def read_original(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > cap:
            raise ValueError('Bounded single-link original required')
        chunks, count = [], 0
        while True:
            b = os.read(fd, 1 << 20)
            if not b:
                break
            count += len(b)
            if count > cap:
                raise ValueError('Original byte cap')
            chunks.append(b)
        after = os.fstat(fd)
        if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns) or count != before.st_size:
            raise ValueError('Original changed')
        return b''.join(chunks)
    finally:
        os.close(fd)


def add(relative, raw):
    destination = FILES / relative
    p = save(destination, raw)
    blob = git('hash-object', '-w', '--no-filters', str(destination)).strip()
    if blob != hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest():
        raise ValueError('Git blob identity')
    git('update-index', '--add', '--cacheinfo', '100644,' + blob + ',' + relative)
    index[relative] = dict(p, git_blob_sha1=blob)
    return index[relative]


def git(*args):
    env = dict(os.environ, GIT_TERMINAL_PROMPT='0', GIT_INDEX_FILE=str(STAGE / 'prepared.index'))
    p = subprocess.run(['/usr/bin/git', '--git-dir', str(REPO), *args], env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=150)
    count = len(list(STAGE.glob('GIT_*.request.json')))
    stem = STAGE / ('GIT_%03d' % count)
    save(Path(str(stem) + '.request.json'), canonical({'args': list(args), 'returncode': p.returncode}))
    save(Path(str(stem) + '.stdout.original'), p.stdout)
    save(Path(str(stem) + '.stderr.original'), p.stderr)
    if p.returncode:
        raise RuntimeError('Git step failed; original output retained at ' + str(stem))
    return p.stdout.decode('utf-8')


def main():
    began = time.monotonic()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (300, 330))
    resource.setrlimit(resource.RLIMIT_AS, (1536 << 20, 1536 << 20))
    signal.signal(signal.SIGALRM, lambda *a: os._exit(124))
    signal.alarm(600)
    STAGE.mkdir(mode=0o700)
    FILES.mkdir(mode=0o700)
    if git('rev-parse', 'HEAD').strip() != BASE or git('config', '--get', 'remote.origin.url').strip() != URL:
        raise ValueError('Exact clone parent and authorized repository')
    git('read-tree', BASE)
    arc = read_original(PRODUCER / 'ORIGINALS.zip', 128 << 20)
    if {'bytes': len(arc), 'sha256': hashlib.sha256(arc).hexdigest()} != EXPECTED_ARCHIVE:
        raise ValueError('Complete successful original archive identity')
    parts = []
    for start in range(0, len(arc), CHUNK):
        rel = PREFIX + '/producer_originals/ORIGINALS.zip.part%04d' % len(parts)
        p = add(rel, arc[start:start + CHUNK])
        parts.append(dict(p, path=rel, offset=start))
    del arc
    source_file = PRODUCER / 'ORIGINALS.zip'
    rebuilt = hashlib.sha256()
    with source_file.open('rb') as original:
        for part in parts:
            b = (FILES / part['path']).read_bytes()
            if original.read(len(b)) != b:
                raise ValueError('Ordered complete part roundtrip')
            rebuilt.update(b)
        if original.read(1) or rebuilt.hexdigest() != EXPECTED_ARCHIVE['sha256']:
            raise ValueError('Whole archive reconstruction')
    for name in ['RECEIPT.json', 'ARCHIVE_REPORT.json', 'run/RESULT.json', 'run/PROCESS.json']:
        add(PREFIX + '/producer/' + name.replace('run/', ''), read_original(PRODUCER / name, 16 << 20))
    copied = {}
    for source, target in [('saved_readback_singlethread_v1r1', 'reader_singlethread'), ('first_saved_readback_v1r1', 'reader_initial_failed')]:
        root = CONSUMER / source
        files = sorted(root.rglob('*'))
        regular = [p for p in files if p.is_file()]
        if len(regular) > 32 or any(p.is_symlink() for p in files):
            raise ValueError('Bounded complete saved consumer namespace')
        total = 0
        for path in regular:
            raw = read_original(path, 8 << 20)
            total += len(raw)
            add(PREFIX + '/' + target + '/' + path.relative_to(root).as_posix(), raw)
        if total > 16 << 20:
            raise ValueError('Declared full consumer byte cap')
        copied[source] = {'files': len(regular), 'bytes': total}
    manifest = {'schema': 'ndu.complete-original-artifact-parts.v1', 'archive': EXPECTED_ARCHIVE,
                'ordered_parts': parts, 'original_member_count': 6449, 'parts_are_complete_byte_partition': True,
                'producer_source_manifest_sha256': 'a293a7dc5233ed8d21eb196d7de9b07366ed5496bf2db4ea1b9c602701f055e4',
                'reader_source_manifest_sha256': 'a08fd74775491c3051fedd9d9277b970eccfc1b70ce8a2631218ec27061a9dbd',
                'copied_consumer_namespaces': copied, 'scientific_replay_calls': 0,
                'reassembly': 'Concatenate ordered_parts by offset; verify each bytes/SHA256 and complete archive bytes/SHA256 before opening ZIP.'}
    add(PREFIX + '/ORIGINAL_ARTIFACT_MANIFEST.json', canonical(manifest))
    tree = git('write-tree').strip()
    commit = git('commit-tree', tree, '-p', BASE, '-m', 'Preserve complete Joint raw-flow original archive and independent causal readback').strip()
    diff = git('diff-tree', '--no-commit-id', '--name-only', '-r', BASE, commit).splitlines()
    if set(diff) != set(index):
        raise ValueError('Prepared commit changes exactly reviewed artifact paths')
    remote = git('ls-remote', 'origin', 'refs/heads/' + BRANCH).split()
    if remote != [BASE, 'refs/heads/' + BRANCH]:
        raise ValueError('Remote changed; do not publish prepared commit')
    result = {'schema': 'ndu.complete-original-artifact-prepared-commit.v1', 'passed': True,
              'expected_parent': BASE, 'prepared_commit': commit, 'prepared_tree': tree, 'branch': BRANCH,
              'files': index, 'parts': len(parts), 'copied_consumer_namespaces': copied,
              'remote_ref_written': False, 'scientific_calls': 0, 'wall_seconds': time.monotonic() - began}
    save(STAGE / 'RESULT.json', canonical(result))
    print(json.dumps({k: v for k, v in result.items() if k != 'files'}, sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
