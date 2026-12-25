"""Stdlib pre-import admission and one process-group run, with no retry."""
import argparse
import hashlib
import io
import json
import os
import platform
import signal
import subprocess
import sys
import time
import traceback
import zipfile
from pathlib import Path

ARCHIVE_CAP = 128*1024*1024


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save(path, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)+'\n').encode('utf-8')
    with path.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())


def environment():
    executable = Path(sys.executable).resolve()
    return {'python': sys.version, 'executable': str(executable),
            'executable_sha256': sha(executable.read_bytes()),
            'platform': platform.platform(), 'machine': platform.machine(),
            'host': platform.node(), 'implementation': platform.python_implementation()}


def source_admission(source, expected, destination):
    raw = (source/'SOURCE_MANIFEST.json').read_bytes()
    if sha(raw) != expected:
        raise ValueError('Expected source manifest SHA mismatch before science import')
    manifest = json.loads(raw)
    members = manifest['files']
    if not members or len(members) > 32:
        raise ValueError('Source member count is outside its declared limit')
    originals = {}
    for name, record in members.items():
        if Path(name).name != name or name == 'SOURCE_MANIFEST.json':
            raise ValueError('Source member path is invalid')
        data = (source/name).read_bytes()
        if len(data) != record['bytes'] or sha(data) != record['sha256']:
            raise ValueError('Source member mismatch before scientific Python launch: '+name)
        if name == 'supervise.py' and data != Path(__file__).read_bytes():
            raise ValueError('Running supervisor is not the frozen source member')
        originals[name] = data
    destination.mkdir()
    for name, data in {**originals, 'SOURCE_MANIFEST.json': raw}.items():
        with (destination/name).open('xb') as stream:
            stream.write(data)
        if (destination/name).read_bytes() != data:
            raise OSError('Source copy readback differs')
    return manifest


def qualified_original(directory, expected, current_environment, current_manifest_raw):
    receipt = json.loads((directory/'ARCHIVE_RECEIPT.json').read_text())
    raw = (directory/'real_envelope.original.zip').read_bytes()
    if len(raw) != receipt['bytes'] or sha(raw) != receipt['sha256'] or not receipt['within_transport_cap']:
        raise ValueError('Original qualification archive identity or transport gate failed')
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        archive_names = archive.namelist()
        if len(archive_names) != len(set(archive_names)):
            raise ValueError('Qualification archive has duplicate member names')
        manifest = json.loads(archive.read('MANIFEST.json'))
        source_raw = archive.read('source/SOURCE_MANIFEST.json')
        if sha(source_raw) != expected or source_raw != current_manifest_raw:
            raise ValueError('Qualification archived source manifest differs')
        current_members = json.loads(current_manifest_raw)['files']
        expected_names = {'source/'+name for name in current_members} | {'source/SOURCE_MANIFEST.json'}
        if {name for name in archive_names if name.startswith('source/')} != expected_names:
            raise ValueError('Qualification archived source closure differs')
        for name in sorted(expected_names):
            data = archive.read(name)
            record = {'bytes': len(data), 'sha256': sha(data)}
            if manifest[name] != record:
                raise ValueError('Qualification source original-manifest mismatch')
            if name != 'source/SOURCE_MANIFEST.json' and current_members[name.removeprefix('source/')] != record:
                raise ValueError('Qualification source member differs from current frozen source')
        names = ('EXECUTION.json', 'work/RESULT.json', 'work/ENVIRONMENT.json')
        values = {}
        for name in names:
            data = archive.read(name)
            if manifest[name] != {'bytes': len(data), 'sha256': sha(data)}:
                raise ValueError('Qualification original member identity mismatch')
            values[name] = json.loads(data)
    execution, result = values['EXECUTION.json'], values['work/RESULT.json']
    if (execution['child_exit_code'] != 0 or execution['timed_out'] or result['status'] != 'qualified'
            or execution['provisional_exit_code'] != 0 or not execution.get('termination_confirmed')
            or 'executor_error' in execution):
        raise ValueError('A successful first qualification is required')
    if result['mode'] != 'qualification' or result['source_manifest_sha256'] != expected:
        raise ValueError('Qualification mode/source mismatch')
    if values['work/ENVIRONMENT.json'] != current_environment:
        raise ValueError('Qualification and evaluation must use the same actual environment')
    return {'archive_sha256': receipt['sha256'], 'qualified_source_manifest_sha256': expected,
            'source_member_count': len(current_members), 'archived_source_closure_verified': True,
            'arithmetic': result['arithmetic'], 'semantics': result['semantics'], 'refusals': result['refusals']}


def archive_attempt(root):
    members = {}
    for path in sorted(root.rglob('*')):
        if path.is_file() and path.name not in ('real_envelope.original.zip', 'ARCHIVE_RECEIPT.json'):
            data = path.read_bytes()
            members[str(path.relative_to(root))] = {'bytes': len(data), 'sha256': sha(data)}
    manifest_raw = (json.dumps(members, sort_keys=True, indent=2)+'\n').encode('utf-8')
    archive_path = root/'real_envelope.original.zip'
    with zipfile.ZipFile(archive_path, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
        for name in members:
            archive.write(root/name, name)
        archive.writestr('MANIFEST.json', manifest_raw)
    raw = archive_path.read_bytes()
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        if archive.testzip() is not None:
            raise OSError('Original ZIP CRC verification failed')
        for name, record in members.items():
            data = archive.read(name)
            if record != {'bytes': len(data), 'sha256': sha(data)}:
                raise OSError('Original ZIP member readback failed')
    receipt = {'filename': archive_path.name, 'bytes': len(raw), 'sha256': sha(raw),
               'payload_files': len(members), 'manifest_sha256': sha(manifest_raw),
               'transport_cap_bytes': ARCHIVE_CAP, 'within_transport_cap': len(raw) <= ARCHIVE_CAP,
               'full_original_preserved': True, 'automatic_retries': 0}
    save(root/'ARCHIVE_RECEIPT.json', receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', required=True)
    parser.add_argument('--expected-manifest-sha', required=True)
    parser.add_argument('--published-commit', required=True)
    parser.add_argument('--mode', choices=('qualification', 'evaluate_fit'), required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--input-archive')
    parser.add_argument('--qualification')
    args = parser.parse_args()
    if len(args.published_commit) != 40 or any(c not in '0123456789abcdef' for c in args.published_commit):
        parser.error('A complete published immutable commit pin is required')
    if args.mode == 'qualification' and (args.input_archive or args.qualification):
        parser.error('Qualification cannot read original fit data or reuse a previous result')
    if args.mode == 'evaluate_fit' and not (args.input_archive and args.qualification):
        parser.error('Evaluation requires both original fit input and successful qualification')
    root = Path(args.output).resolve()
    root.mkdir(parents=True, exist_ok=False)
    started, process = time.monotonic(), None
    record = {'mode': args.mode, 'published_commit': args.published_commit,
              'source_manifest_sha256': args.expected_manifest_sha,
              'execution_profile': 'actual_local_stdlib_CPU_single_process',
              'automatic_retries': 0, 'child_exit_code': None, 'timed_out': False,
              'environment': environment()}
    exit_code = 1
    try:
        source_admission(Path(args.source), args.expected_manifest_sha, root/'source')
        save(root/'PREIMPORT_ADMISSION.json', {'all_source_members_verified': True,
             'source_manifest_sha256': args.expected_manifest_sha, 'environment': record['environment']})
        command = [sys.executable, str(root/'source/run_envelope.py'), '--mode', args.mode,
                   '--output', str(root/'work'), '--source-manifest-sha', args.expected_manifest_sha]
        if args.mode == 'evaluate_fit':
            prior = qualified_original(Path(args.qualification), args.expected_manifest_sha,
                                       record['environment'], (root/'source/SOURCE_MANIFEST.json').read_bytes())
            save(root/'QUALIFICATION_ADMISSION.json', prior)
            binding = json.loads((root/'source/INPUT_BINDING.json').read_text())
            original = Path(args.input_archive)
            if original.stat().st_size != binding['archive']['bytes']:
                raise ValueError('Frozen fit-only archive size mismatch')
            raw = original.read_bytes()
            if sha(raw) != binding['archive']['sha256']:
                raise ValueError('Frozen fit-only archive identity mismatch')
            input_copy = root/'fit16_source.original.zip'
            with input_copy.open('xb') as stream:
                stream.write(raw)
            command += ['--input-archive', str(input_copy)]
        limit = 120 if args.mode == 'qualification' else 600
        record['wait_budget_seconds'] = limit
        record['budget_scope'] = 'Popen call through bounded wait; preservation and archive time reported separately'
        save(root/'CHILD_INTENT.json', {'argv': command, 'wait_budget_seconds': limit,
             'start_new_session': True, 'threads': 1, 'automatic_retries': 0})
        environment_vars = dict(os.environ)
        environment_vars.update({'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONNOUSERSITE': '1',
            'OMP_NUM_THREADS': '1', 'OPENBLAS_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1'})
        environment_vars.pop('PYTHONPATH', None)
        with (root/'stdout.original.txt').open('xb') as stdout, (root/'stderr.original.txt').open('xb') as stderr:
            launch_started = time.monotonic()
            process = subprocess.Popen(command, cwd=root/'source', env=environment_vars,
                                       stdout=stdout, stderr=stderr, start_new_session=True)
            try:
                process.wait(timeout=max(0, limit-(time.monotonic()-launch_started)))
            except subprocess.TimeoutExpired:
                record['timed_out'] = True
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait(timeout=5)
            record['child_exit_code'] = process.returncode
            record['launch_and_wait_seconds'] = time.monotonic()-launch_started
            record['termination_confirmed'] = process.poll() is not None
        result_path = root/'work/RESULT.json'
        if process.returncode == 0 and not record['timed_out'] and result_path.exists():
            result = json.loads(result_path.read_text())
            expected = ('qualified',) if args.mode == 'qualification' else ('excluded_real_profile', 'not_excluded')
            if result['status'] not in expected or result['source_manifest_sha256'] != args.expected_manifest_sha:
                raise ValueError('Scientific result does not satisfy the declared terminal contract')
            record['result_status'] = result['status']
            exit_code = 0
        else:
            record['result_status'] = 'invalid_or_incomplete'
    except BaseException as error:
        record['executor_error'] = {'type': type(error).__name__, 'message': str(error),
                                    'traceback': traceback.format_exc()}
    finally:
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                record['termination_confirmed'] = False
            else:
                record['termination_confirmed'] = True
                record['child_exit_code'] = process.returncode
        record['executor_before_archive_seconds'] = time.monotonic()-started
        record['provisional_exit_code'] = exit_code
        save(root/'EXECUTION.json', record)
        receipt = archive_attempt(root)
        if not receipt['within_transport_cap']:
            exit_code = 1
        save(root/'OUTCOME.json', {'exit_code': exit_code, 'archive_sha256': receipt['sha256'],
             'executor_total_seconds': time.monotonic()-started, 'originals_retained': True})
    return exit_code


if __name__ == '__main__':
    raise SystemExit(main())
