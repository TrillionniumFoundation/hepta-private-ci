"""Archive fixed public replay evidence; standard library, zero model loads/forwards."""
from pathlib import Path
import hashlib
import json
import os
import resource
import signal
import sys
import time
import zipfile


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def main():
    os.umask(0o077)
    root = Path(__file__).resolve().parent
    assert root == Path('/home/alex/.local/state/hepta-wsp-public/weights2fix-m1-20261205-v2')
    assert len(sys.argv) == 2 and sha(Path(__file__).read_bytes()) == sys.argv[1]
    resource.setrlimit(resource.RLIMIT_CPU, (60, 70))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('archive wall')))
    signal.alarm(90)
    start = time.perf_counter()
    quality_raw = (root / 'quality/RESULT.json').read_bytes()
    audit_raw = (root / 'independent/RESULT.json').read_bytes()
    assert sha(quality_raw) == '2471b66a0367f640294adfea0482e0a66338d0bd15e0198a2a0bd662b49fe7f6'
    assert sha(audit_raw) == '09c0e3771b910fd6c3a453ced0fa6fde87309ed561aab2eedc4f452f8eef2975'
    assert json.loads(audit_raw)['status'] == 'PASS'
    capture = json.loads((root / 'capture_v3/RESULT.json').read_bytes())
    dependency = json.loads((root / 'dependency/RESULT.json').read_bytes())
    dependency_bytes = dependency['wheel_bytes_downloaded'] + sum(i['bytes'] for i in dependency['files'])
    used = sum(p.stat().st_size for p in root.rglob('*') if p.is_file())
    assert used + 8*1024**2 <= 384*1024**2
    assert used - dependency_bytes + 8*1024**2 <= 128*1024**2
    output = root / 'archive'
    output.mkdir(mode=0o700, exist_ok=False)
    names = [
        'capture.py', 'CAPTURE_PLAN.json', 'capture_v3.py', 'CAPTURE_V3_PLAN.json',
        'dependency.py', 'DEPENDENCY_PLAN.json', 'replay_common.py', 'probe.py',
        'PROBE_PLAN.json', 'PROTOCOL.md', 'evaluate.py', 'QUALITY_PLAN.json',
        'independent_counts.py', 'INDEPENDENT_PLAN.json', 'archive.py',
        'capture/RESULT.json', 'capture/PROGRESS.json', 'capture_v3/RESULT.json',
        'capture_v3/PROGRESS.json', 'capture_v3/train.txt', 'capture_v3/val.txt', 'capture_v3/test.txt',
        'dependency/RESULT.json', 'dependency/opencv_build_information.txt',
        'probe/RESULT.json', 'probe/FORWARD_JOURNAL.jsonl', 'quality/RESULT.json',
        'quality/PREDICTION_COUNTS.jsonl', 'quality/FORWARD_JOURNAL.jsonl',
        'quality/PREPROCESSING.jsonl', 'quality/FIXED_EDITED_STATE.pt', 'independent/RESULT.json']
    names += ['capture_v3/author/' + item['path'] for item in capture['sources']]
    assert len(names) == len(set(names))
    manifest = []
    for name in sorted(names):
        path = root / name
        assert path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1
        raw = path.read_bytes()
        assert len(raw) <= 8*1024**2
        manifest.append({'path': name, 'bytes': len(raw), 'sha256': sha(raw)})
    record = {'schema': 'hepta.weights2fix.m1.original-evidence-manifest.v1',
        'scope': 'Public data/model/source only; author original checkpoint and our serialized fixed edit included. Large image ZIPs, installed wheel and failed partial stay in isolated source directory and are bound by capture/dependency receipts.',
        'files': manifest, 'total_bytes': sum(i['bytes'] for i in manifest), 'new_model_calls': 0}
    manifest_raw = encode(record)
    with (output / 'FILES.json').open('xb') as f:
        f.write(manifest_raw); f.flush(); os.fsync(f.fileno())
    target = output / 'PUBLIC_EVIDENCE.zip'
    with zipfile.ZipFile(target, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for item in manifest:
            raw = (root / item['path']).read_bytes()
            assert len(raw) == item['bytes'] and sha(raw) == item['sha256']
            info = zipfile.ZipInfo(item['path'], date_time=(2026,12,5,0,0,0))
            info.external_attr = 0o100600 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, raw, compresslevel=9)
        info = zipfile.ZipInfo('FILES.json', date_time=(2026,12,5,0,0,0))
        info.external_attr = 0o100600 << 16; info.compress_type = zipfile.ZIP_DEFLATED
        archive.writestr(info, manifest_raw, compresslevel=9)
    assert target.stat().st_size <= 8*1024**2
    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None and len(archive.infolist()) == len(manifest)+1
        for item in manifest:
            assert sha(archive.read(item['path'])) == item['sha256']
            assert sha((root/item['path']).read_bytes()) == item['sha256']
    used = sum(p.stat().st_size for p in root.rglob('*') if p.is_file())
    assert used + 65536 <= 384*1024**2 and used-dependency_bytes+65536 <= 128*1024**2
    result = {'status':'PASS_PUBLIC_EVIDENCE_ARCHIVE','new_model_calls':0,'new_network_requests':0,
        'archive_bytes':target.stat().st_size,'archive_sha256':sha(target.read_bytes()),
        'manifest_sha256':sha(manifest_raw),'files':len(manifest),'retained_total_before_receipt':used,
        'retained_data_source_evidence_before_receipt':used-dependency_bytes,
        'wall_seconds':time.perf_counter()-start,'source_sha256':sys.argv[1]}
    with (output/'RESULT.json').open('xb') as f:
        f.write(encode(result)); f.flush();os.fsync(f.fileno())
    print(json.dumps(result,sort_keys=True),flush=True)
    signal.alarm(0)


if __name__ == '__main__':
    main()
