"""Verify and preserve complete original cloud output; never run scientific code."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tarfile
import time


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def dump(path, obj):
    with Path(path).open('x') as f:
        json.dump(obj, f, sort_keys=True, indent=2, allow_nan=False)
        f.write('\n')


parser = argparse.ArgumentParser()
parser.add_argument('--artifacts', required=True)
parser.add_argument('--destination', required=True)
parser.add_argument('--logical-task', required=True)
args = parser.parse_args()
started = time.monotonic()
source = Path(args.artifacts)
destination = Path(args.destination)
destination.mkdir(parents=True, exist_ok=False)
original = json.loads((source / 'NDU_RESULT.json').read_text())
assert original['logical_task_id'] == args.logical_task
assert original['source_manifest_sha256'] == '88a34c7a19a33822247e8279d18f667c84107774d0892f962fde89951ef5c433'
assert original['protocol_sha256'] == '2fc732f3f0f2fe08a10a7a1aa7ca325eb0c5172d877a3f84adcc3f3d812a5468'
archive_source = source / original['archive']['name']
assert archive_source.stat().st_size == original['archive']['bytes']
assert sha(archive_source) == original['archive']['sha256']
assert archive_source.stat().st_size < 134217728
for name in ('RESULTS.tar.gz', 'NDU_RESULT.json', 'hepta-execution-manifest.json'):
    with (source / name).open('rb') as inp, (destination / name).open('xb') as out:
        shutil.copyfileobj(inp, out, length=1024 * 1024)
    assert sha(source / name) == sha(destination / name)
archive_path = destination / 'RESULTS.tar.gz'
extracted = destination / 'extracted'
extracted.mkdir()
with tarfile.open(archive_path, 'r:gz') as archive:
    members = archive.getmembers()
    names = set()
    for member in members:
        p = Path(member.name)
        assert member.name not in names
        names.add(member.name)
        assert not p.is_absolute() and '..' not in p.parts
        assert p.parts[0] == args.logical_task
        assert member.isfile() or member.isdir()
    archive.extractall(extracted, filter='data')
root = extracted / args.logical_task
index = json.loads((root / 'ALL_FILES.json').read_text())
assert sha(root / 'ALL_FILES.json') == original['complete_tree_index_sha256']
assert len(index['files']) == index['regular_files'] == original['files_before_index']
seen = set()
verified_bytes = 0
for row in index['files']:
    name = row['path']
    p = Path(name)
    assert not p.is_absolute() and '..' not in p.parts and name not in seen
    seen.add(name)
    target = root / name
    assert target.is_file() and not target.is_symlink()
    assert target.stat().st_size == row['bytes'] and sha(target) == row['sha256']
    verified_bytes += row['bytes']
actual = {str(p.relative_to(root)) for p in root.rglob('*') if p.is_file()}
assert actual == seen | {'ALL_FILES.json'}
assert sha(root / 'ENVELOPE.json') in [r['sha256'] for r in index['files'] if r['path']=='ENVELOPE.json']
science = root / 'scientific_result'
receipt_name = 'TESTS.json' if args.logical_task == 'component-tests' else 'ANCESTOR.json'
receipt_path = science / receipt_name
receipt = json.loads(receipt_path.read_text()) if receipt_path.is_file() else None
report = {
    'schema': 'hepta.temporal-v2.complete-cloud-retention.v1',
    'logical_task_id': args.logical_task,
    'request_id': original['request_id'],
    'account': original['account'],
    'archive_path': str(archive_path),
    'archive_bytes': archive_path.stat().st_size,
    'archive_sha256': sha(archive_path),
    'archive_all_bytes_read': True,
    'all_files_index_sha256': sha(root / 'ALL_FILES.json'),
    'every_indexed_file_hash_and_size_verified': True,
    'complete_regular_file_set_equality': True,
    'verified_regular_files_including_index': len(actual),
    'verified_file_bytes_excluding_index': verified_bytes,
    'science_directory': str(science),
    'scientific_returncode': original['scientific_returncode'],
    'scientific_success': original['scientific_success'],
    'scientific_wall_seconds': original.get('scientific_wall_seconds'),
    'scientific_cpu_seconds': original.get('scientific_cpu_seconds'),
    'scientific_peak_rss_kib': original.get('scientific_peak_rss_kib'),
    'receipt_path': str(receipt_path) if receipt is not None else None,
    'receipt_sha256': sha(receipt_path) if receipt is not None else None,
    'receipt_status': receipt.get('status') if receipt is not None else None,
    'environment': receipt.get('environment') if receipt is not None else None,
    'tests': receipt.get('tests') if receipt is not None else None,
    'boundary_regression': receipt.get('boundary_regression') if receipt is not None else None,
    'failure_tree_fully_preserved': not original['scientific_success'],
    'retention_wall_seconds': time.monotonic() - started,
}
if original['scientific_success']:
    assert receipt is not None and receipt['status'] == 'complete'
    environment = receipt['environment']
    report['environment_sha256'] = hashlib.sha256(json.dumps(environment, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    assert report['environment_sha256'] == '7ac453e7d60281a7e9f9a085cff1c0be9e8ffcb0cc936ed4ed870830a0213e2d'
else:
    stderr = root / 'SCIENCE_STDERR.log'
    report['failure_stderr_tail'] = stderr.read_text(errors='replace')[-12000:] if stderr.exists() else None
dump(destination / 'VERIFIED.json', report)
print(json.dumps(report, sort_keys=True, allow_nan=False))
