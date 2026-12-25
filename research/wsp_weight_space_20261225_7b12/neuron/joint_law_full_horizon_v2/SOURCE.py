"""Frozen stdlib-only private-input runner; one scientific child attempt."""
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import time
import zipfile

EXPECTED_ARCHIVE = {'bytes': 841622, 'sha256': '3db1bd7be3dfc7dd41e1d2789fab5212101562aa694d449f3c426351f1d9cb9c'}
EXPECTED_MANIFEST_SHA256 = '98463997436b6b5e24526db133cbbabadd855498d40e42adbea9edfa3b247d95'
REQUEST_ID = 'wsp25-7b12-joint-law-full-horizon-v2'


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def atomic(path, raw):
    assert len(raw) <= 4 * 1024**2
    temporary = path.with_name(path.name + '.launch_pending')
    with temporary.open('xb') as stream:
        assert stream.write(raw) == len(raw)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)
    descriptor = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def empty_part():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('MANIFEST.json', encoded({'schema': 'fixed-joint-law-evidence-part-v1', 'entries': []}))
    return buffer.getvalue()


def main():
    assert __debug__ and sys.version_info >= (3, 11)
    os.umask(0o077)
    if Path('DISPATCH.json').exists() or Path('joint_law_execution').exists():
        raise FileExistsError('ORIGINAL_IDENTITY_ALREADY_STARTED_NO_RETRY')
    cpu, wall = time.process_time(), time.perf_counter()
    usage0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt = {'schema': 'joint-law-history-dispatch-v1', 'request_id': REQUEST_ID,
        'input_archive_pin': EXPECTED_ARCHIVE, 'stage': 'PREPARATION_INTENT',
        'science_child_dispatch_bound': [0, 0], 'scientific_completed': False,
        'driver_scientific_retry_allowed': False, 'no_dependency_installation': True}
    atomic(Path('DISPATCH.json'), encoded(receipt))
    try:
        assert shutil.disk_usage('.').free >= 64 * 1024**2
        payload = Path('../inputs/JOINT_LAW_INPUTS.private.zip')
        assert not payload.is_symlink()
        before = payload.stat()
        assert before.st_size == EXPECTED_ARCHIVE['bytes'] <= 4 * 1024**2
        raw = payload.read_bytes()
        after = payload.stat()
        assert (before.st_ino, before.st_size, before.st_mtime_ns) == (after.st_ino, after.st_size, after.st_mtime_ns)
        assert pin(raw) == EXPECTED_ARCHIVE
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            names = archive.namelist()
            assert len(names) == len(set(names)) and 1 <= len(names) <= 64
            manifest_raw = archive.read('MANIFEST.json')
            assert hashlib.sha256(manifest_raw).hexdigest() == EXPECTED_MANIFEST_SHA256
            manifest = json.loads(manifest_raw)
            assert set(names) == set(manifest['files']) | {'MANIFEST.json'}
            assert sum(item['bytes'] for item in manifest['files'].values()) <= 8 * 1024**2
            root = Path('joint_law_execution')
            root.mkdir(mode=0o700)
            for name, expected in manifest['files'].items():
                relative = Path(name)
                assert not relative.is_absolute() and '..' not in relative.parts
                assert archive.getinfo(name).file_size == expected['bytes'] <= 4 * 1024**2
                body = archive.read(name)
                assert pin(body) == expected
                destination = root / relative
                destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                with destination.open('xb') as stream:
                    assert stream.write(body) == len(body)
                    stream.flush()
                    os.fsync(stream.fileno())
            for folder in sorted({root, *(p.parent for p in root.rglob('*') if p.is_file())}, key=lambda p: -len(p.parts)):
                descriptor = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
                try:
                    os.fsync(descriptor)
                finally:
                    os.close(descriptor)
        receipt['stage'] = 'SCIENCE_CHILD_INTENT'
        receipt['science_child_dispatch_bound'] = [0, 1]
        receipt['science_CPU_soft_hard_seconds'] = [180, 190]
        receipt['science_wall_alarm_seconds'] = 225
        receipt['parent_child_timeout_seconds'] = 240
        receipt['source_bindings'] = pin((root / 'SOURCE_BINDINGS.json').read_bytes())
        atomic(Path('DISPATCH.json'), encoded(receipt))
        environment = os.environ.copy()
        environment['PYTHONDONTWRITEBYTECODE'] = '1'
        for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
            environment[key] = '1'
        child_wall = time.perf_counter()
        with Path('child.stdout.txt').open('xb') as stdout, Path('child.stderr.txt').open('xb') as stderr:
            try:
                child = subprocess.run([sys.executable, '-B', str(root / 'code' / 'driver.py'), str(root)],
                    stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr, env=environment,
                    timeout=240, check=False)
                receipt['science_child_dispatch_bound'] = [1, 1]
                receipt['child_returncode'] = child.returncode
            except subprocess.TimeoutExpired:
                receipt['science_child_dispatch_bound'] = [1, 1]
                raise
            finally:
                stdout.flush(); os.fsync(stdout.fileno())
                stderr.flush(); os.fsync(stderr.fileno())
                receipt['whole_child_wall_seconds'] = time.perf_counter() - child_wall
        receipt['stage'] = 'CHILD_TERMINAL'
        if Path('SUMMARY.json').is_file():
            summary = json.loads(Path('SUMMARY.json').read_bytes())
            if summary.get('completed') is True and receipt['child_returncode'] == 0:
                evidence = summary['evidence']
                assert evidence['all_fixed_parts_required'] is True and len(evidence['parts']) == 14
                entries = {}
                for index, part in enumerate(evidence['parts']):
                    path = Path('EVIDENCE_' + str(index).zfill(2) + '.zip')
                    assert part['file'] == path.name and pin(path.read_bytes()) == {k: part[k] for k in ('bytes', 'sha256')}
                    assert path.stat().st_size <= 3 * 1024**2
                    with zipfile.ZipFile(path) as archive:
                        records = json.loads(archive.read('MANIFEST.json'))['entries']
                        assert set(archive.namelist()) == {r['name'] for r in records} | {'MANIFEST.json'}
                        for entry in records:
                            assert entry['name'] not in entries
                            assert pin(archive.read(entry['name'])) == {k: entry[k] for k in ('bytes', 'sha256')}
                            entries[entry['name']] = {'part': index, **entry}
                assert entries == {entry['name']: entry for entry in evidence['entries']}
                record = summary['result_record']
                assert entries['RESULT.json'] == record
                with zipfile.ZipFile('EVIDENCE_' + str(record['part']).zfill(2) + '.zip') as archive:
                    result = json.loads(archive.read('RESULT.json'))
                assert result['completed'] is True and len(result['profiles']) == 1
                assert sum(row['component_root_PMFS'] for row in result['profiles']) == 6
                assert sorted(result['nodes_saved']) == list(range(396))
                assert result['counts']['compiler']['compiler_nodes_completed'] == 395
                assert result['counts']['certificate']['certificate_nodes_completed'] == 396
                assert result['counts']['PMF']['PMF_metrics_completed'] == 9
                assert result['counts']['PMF']['component_PMF_mixtures_completed'] == 3
                assert result['Bayes_queries_saved'] == result['profiles'][0]['root_Bayes_queries']
                assert all('NODE_' + str(i).zfill(3) + '.json' in entries for i in range(396))
                assert 'COMPLETE_TABLE_INDEX.json' in entries and 'FIXED_POLICY_DIRECTORY.json' in entries
                receipt['scientific_completed'] = True
                receipt['complete_SUMMARY_pin'] = pin(Path('SUMMARY.json').read_bytes())
    except BaseException as exc:
        receipt['scientific_completed'] = False
        receipt['failure'] = {'type': type(exc).__name__, 'message': str(exc)[:256]}
    finally:
        missing = []
        for index in range(14):
            path = Path('EVIDENCE_' + str(index).zfill(2) + '.zip')
            if not path.exists():
                missing.append(path.name)
                atomic(path, empty_part())
        for name in ('child.stdout.txt', 'child.stderr.txt'):
            if not Path(name).exists():
                atomic(Path(name), b'')
        receipt['missing_parts_replaced_with_marked_failure_placeholders'] = missing
        if missing:
            receipt['scientific_completed'] = False
        if not Path('SUMMARY.json').exists():
            atomic(Path('SUMMARY.json'), encoded({'schema': 'joint-law-history-preparation-or-child-failure-v1',
                'completed': False, 'science_child_dispatch_bound': receipt['science_child_dispatch_bound'],
                'counts_after_unreturned_child_are_unknown': receipt['science_child_dispatch_bound'][1] != 0,
                'stage': receipt['stage'], 'failure': receipt.get('failure')}))
        usage1 = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt['whole_child_CPU_seconds'] = (usage1.ru_utime + usage1.ru_stime) - (usage0.ru_utime + usage0.ru_stime)
        receipt['parent_CPU_seconds_before_terminal_IO'] = time.process_time() - cpu
        receipt['parent_wall_seconds_before_terminal_IO'] = time.perf_counter() - wall
        receipt['all_current_artifact_pins'] = {name: pin(Path(name).read_bytes()) for name in [
            *('EVIDENCE_' + str(i).zfill(2) + '.zip' for i in range(14)),
            'SUMMARY.json', 'child.stdout.txt', 'child.stderr.txt']}
        atomic(Path('DISPATCH.json'), encoded(receipt))
    print(json.dumps({'request_id': REQUEST_ID, 'scientific_completed': receipt['scientific_completed'],
                      'exit_zero_only_means_collection_ready': True}), flush=True)


main()
