"""Read retained complete outputs, independently audit, and export a bounded bundle."""
from pathlib import Path
import gzip
import hashlib
import io
import json
import os
import stat
import subprocess
import sys
import tarfile
import time

ROOT = Path('/home/qian-qi/.local/state/wsp-terminal-allcost-blind256-20261205-v1')
EXPECTED = {
    'EXECUTION_PLAN.json': (1222992, 'e4a51531cb67c0e69f87412b1c222ce22be72233dd67ab5f0acd83170d8fb208'),
    'draw/RESULT.json': (705, 'ea1ff5c49cdc787df638db545d6d89d42fae64db66cf329c533363cf71549363'),
    'draw/SCHEDULES.json': (313391, '7c75b2800ee91837c7d78372b77559981f301ffa71a29883173e28973c346555'),
    'evaluation/RESULT.json': (16783577, '99e9befd10ccd262736690fa364053f8349177b298d2ce0009e5e6a3bf96adf4'),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def file_pin(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1
        digest = hashlib.sha256()
        while True:
            block = os.read(fd, 1024**2)
            if not block:
                break
            digest.update(block)
        after = os.fstat(fd)
        assert (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) == (
            after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
        return {'bytes': before.st_size, 'sha256': digest.hexdigest()}
    finally:
        os.close(fd)


def write(path, raw):
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def main():
    start = time.perf_counter()
    os.umask(0o077)
    for name, (size, digest) in EXPECTED.items():
        assert file_pin(ROOT / name) == {'bytes': size, 'sha256': digest}
    original = (ROOT / 'evaluation/RESULT.json').read_bytes()
    result = json.loads(original)
    assert result['status'] == 'COMPLETE_ALL_FIXED_CANDIDATES_AND_WORLDS' and result['inputs_unchanged']
    assert [result[k] for k in ('feature_calls', 'policy_calls', 'ndu_calls')] == [128, 512, 512]
    assert result['new_draws'] == result['optimizer_calls'] == 0 and result['candidate_selection'] is False
    assert result['plan_sha256'] == EXPECTED['EXECUTION_PLAN.json'][1]
    assert result['schedules_sha256'] == EXPECTED['draw/SCHEDULES.json'][1]
    audit_draw = json.loads((ROOT / 'DRAW_AUDIT_RESULT.json').read_bytes())
    assert audit_draw['status'] == 'PASS_INDEPENDENT_DRAW_AUDIT' and audit_draw['checks'] == 12370
    readback = ROOT / 'readback'
    readback.mkdir(mode=0o700, exist_ok=False)
    files = []
    for path in sorted((ROOT / 'evaluation').iterdir()):
        assert path.is_file() and not path.is_symlink()
        files.append(dict(path=str(path.relative_to(ROOT)), **file_pin(path)))
    assert len(files) == 5762
    total = sum(row['bytes'] for row in files)
    assert total == result['evidence_bytes_before_result'] + len(original) <= 2*1024**3
    manifest = encoded({'schema': 'hepta.terminal-allcost-blind256.evidence-manifest.v1',
        'files': files, 'total_bytes': total, 'files_count': len(files),
        'native_result_sha256': sha(original), 'model_calls_by_collector': 0})
    write(readback / 'EVIDENCE_MANIFEST.json', manifest)
    write(readback / 'RESULT.json', original)
    pins = {name: digest for name, (size, digest) in EXPECTED.items() if name != 'evaluation/RESULT.json'}
    pins['readback/EVIDENCE_MANIFEST.json'] = sha(manifest)
    pins['draw/ENTROPY.jsonl'] = file_pin(ROOT / 'draw/ENTROPY.jsonl')['sha256']
    draw = json.loads((ROOT / 'draw/RESULT.json').read_bytes())
    assert pins['draw/ENTROPY.jsonl'] == draw['entropy']['sha256']
    spec = {'schema': 'hepta.terminal-allcost-blind256.audit-input-pins.v1', 'pins': pins,
        'result': {'bytes': len(original), 'sha256': sha(original)}, 'evaluation_bytes': total}
    write(ROOT / 'AUDIT_INPUT_PINS.json', encoded(spec))
    audit_path = ROOT / 'postaudit/audit_results.py'
    assert file_pin(audit_path) == {'bytes': 22328, 'sha256': '36a3d7b3bda2c93b54e5eb83f834d6fe32549c062af88bb30eff94f923d12c18'}
    subprocess.run(['/usr/bin/python3', '-B', str(audit_path), str(ROOT), '--raw-calls'],
                   cwd=ROOT, check=True, timeout=330)
    audit = json.loads((ROOT / 'RAW_CALL_AUDIT_RESULT.json').read_bytes())
    assert audit['status'] == 'PASS' and audit['raw_calls_reopened'] == 1152
    assert audit['model_forwards'] == audit['fits'] == audit['new_entropy'] == 0
    names = ['EXECUTION_PLAN.json', 'draw/STARTED.json', 'draw/RESULT.json', 'draw/SCHEDULES.json',
        'draw/ENTROPY.jsonl', 'DRAW_AUDIT_RESULT.json', 'AUDIT_INPUT_PINS.json',
        'readback/EVIDENCE_MANIFEST.json', 'readback/RESULT.json', 'RAW_CALL_AUDIT_RESULT.json',
        'POST_AUDIT_PLAN.json', 'postaudit/audit_results.py', 'postaudit/collect_and_audit.py']
    members = {name: file_pin(ROOT / name) for name in names}
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode='w') as archive:
        for name in names:
            body = (ROOT / name).read_bytes()
            assert {'bytes': len(body), 'sha256': sha(body)} == members[name]
            entry = tarfile.TarInfo(name)
            entry.size, entry.mode, entry.mtime = len(body), 0o600, 0
            archive.addfile(entry, io.BytesIO(body))
        body = encoded({'members': members, 'full_raw_evaluation_archived': False,
                        'raw_evaluation_retained_remote_bytes': total})
        entry = tarfile.TarInfo('BUNDLE_MANIFEST.json')
        entry.size, entry.mode, entry.mtime = len(body), 0o600, 0
        archive.addfile(entry, io.BytesIO(body))
    compressed = gzip.compress(stream.getvalue(), mtime=0)
    assert len(compressed) <= 8*1024**2
    bundle = readback / 'COMPACT_READBACK.tar.gz'
    write(bundle, compressed)
    for name, expected in members.items():
        assert file_pin(ROOT / name) == expected
    summary = {'status': 'COMPLETE_COLLECT_AND_INDEPENDENT_RAW_AUDIT',
        'result': {'bytes': len(original), 'sha256': sha(original)},
        'evidence_manifest': {'bytes': len(manifest), 'sha256': sha(manifest)},
        'raw_evaluation_files': len(files), 'raw_evaluation_bytes': total,
        'archive': dict(path=str(bundle), bytes=len(compressed), sha256=sha(compressed)),
        'audit_result': file_pin(ROOT / 'RAW_CALL_AUDIT_RESULT.json'),
        'audit_checks': audit['check_count'], 'audit_wall_seconds': audit['wall_seconds'],
        'new_model_calls': 0, 'new_entropy': 0, 'new_fit_calls': 0,
        'wall_seconds': time.perf_counter() - start}
    write(readback / 'COLLECTION_RESULT.json', encoded(summary))
    print(json.dumps(summary, sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
