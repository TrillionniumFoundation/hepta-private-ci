"""Isolated, failure-preserving transport wrapper for one frozen audio seed.

The scientific model, protocol and input bytes are never edited here.
build_transport.py appends one explicit run_seed(seed, specification) call.
Provider account/profile/job identifiers deliberately do not appear here.
"""
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import resource
import signal
import stat
import subprocess
import sys
import time
import zipfile


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True,
                                    allow_nan=False)+'\n')


def _regular(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError('Expected a regular verified transport file: '+path.name)


def run_seed(seed, specification):
    started = time.perf_counter()
    child_cpu_start = resource.getrusage(resource.RUSAGE_CHILDREN)
    bundle_sha = specification['bundle_sha256']
    artifact = Path.cwd()/f'audio_population_seed_{seed}.zip'
    work = Path('/content/hcsn_audio_population_runs')/bundle_sha/f'seed_{seed}'
    receipt = {
        'scope': 'One immutable real-audio calibration/development seed; wrapper performs no optimization or data decoding of its own.',
        'seed': seed, 'bundle_sha256': bundle_sha,
        'scientific_source_manifest_sha256': specification['source_manifest_sha256'],
        'training_protocol_sha256': specification['training_protocol_sha256'],
        'phase': 'assembly', 'scientific_child_started': False,
        'scientific_complete': False, 'automatic_retry': False,
    }
    child = None
    package = None
    owned_workspace = False
    try:
        if seed not in specification['seeds_in_order']:
            raise ValueError('Seed is outside the frozen execution plan.')
        if artifact.exists():
            raise FileExistsError('Refuse to overwrite an existing declared artifact.')
        inputs = Path('/content/hcsn_audio_population_inputs')/bundle_sha
        pieces = []
        for chunk in specification['chunks']:
            path = inputs/chunk['name']
            _regular(path)
            data = path.read_bytes()
            if len(data) != chunk['bytes'] or hashlib.sha256(data).hexdigest() != chunk['sha256']:
                raise ArithmeticError('Transport chunk identity mismatch: '+chunk['name'])
            pieces.append(data)
        archive = b''.join(pieces)
        if len(archive) != specification['bundle_bytes'] or hashlib.sha256(archive).hexdigest() != bundle_sha:
            raise ArithmeticError('Complete frozen package identity mismatch.')
        work.parent.mkdir(parents=True, exist_ok=True)
        work.mkdir(exist_ok=False)
        owned_workspace = True
        _json(work/'RUN_STARTED.json', {'seed': seed, 'bundle_sha256': bundle_sha,
                                      'duplicate_execution_forbidden': True})
        package = work/'package'
        package.mkdir()
        with zipfile.ZipFile(io.BytesIO(archive)) as z:
            for info in z.infolist():
                name = PurePosixPath(info.filename)
                if name.is_absolute() or '..' in name.parts or stat.S_ISLNK(info.external_attr >> 16):
                    raise ValueError('Unsafe archive member.')
            z.extractall(package)
        manifest_path = package/'audio_population/SOURCE_MANIFEST.json'
        protocol_path = package/'audio_population/TRAINING_PROTOCOL.json'
        if _sha(manifest_path) != specification['source_manifest_sha256']:
            raise ArithmeticError('Scientific source manifest mismatch.')
        if _sha(protocol_path) != specification['training_protocol_sha256']:
            raise ArithmeticError('Scientific training protocol mismatch.')
        manifest = json.loads(manifest_path.read_text())
        for name, expected in manifest['source_sha256'].items():
            if _sha(package/name) != expected:
                raise ArithmeticError('Scientific source role mismatch: '+name)
        protocol = json.loads(protocol_path.read_text())
        for name, expected in protocol['input_sha256'].items():
            if _sha(package/'inputs'/name) != expected:
                raise ArithmeticError('Scientific input role mismatch: '+name)
        receipt['verified_source_roles'] = len(manifest['source_sha256'])
        receipt['verified_input_names'] = sorted(protocol['input_sha256'])
        receipt['assembly_wall_seconds'] = time.perf_counter()-started
        receipt['phase'] = 'scientific_child'
        environment = os.environ.copy()
        environment.update(OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1',
                           MKL_NUM_THREADS='1', PYTHONDONTWRITEBYTECODE='1')
        command = [sys.executable, '-B', 'audio_population/run_audio_comparison.py',
                   '--data', 'inputs', '--output', f'run_{seed}', '--seed', str(seed)]
        scientific_start = time.perf_counter()
        with (work/'stdout.log').open('wb') as stdout, (work/'stderr.log').open('wb') as stderr:
            child = subprocess.Popen(command, cwd=package, env=environment,
                                     stdout=stdout, stderr=stderr, start_new_session=True)
            receipt['scientific_child_started'] = True
            try:
                returncode = child.wait(timeout=specification['child_wall_timeout_seconds'])
                receipt['child_timeout'] = False
            except subprocess.TimeoutExpired:
                receipt['child_timeout'] = True
                receipt['timeout_signals'] = []
                for sig, grace in [(signal.SIGINT, specification['interrupt_grace_seconds']),
                                   (signal.SIGTERM, specification['terminate_grace_seconds']),
                                   (signal.SIGKILL, specification['kill_grace_seconds'])]:
                    if child.poll() is not None:
                        break
                    os.killpg(child.pid, sig)
                    receipt['timeout_signals'].append(sig.name)
                    try:
                        child.wait(timeout=grace)
                    except subprocess.TimeoutExpired:
                        pass
                returncode = child.poll()
                if returncode is None:
                    raise RuntimeError('Scientific process did not terminate within the packaging reserve.')
        receipt['scientific_child_wall_seconds'] = time.perf_counter()-scientific_start
        receipt['child_returncode'] = returncode
        output = package/f'run_{seed}'
        receipt['scientific_complete'] = bool(returncode == 0 and (output/'RESULTS.json').is_file()
                                              and not (output/'FAILURE.json').exists())
        if (output/'RESULTS.json').is_file():
            result = json.loads((output/'RESULTS.json').read_text())
            receipt['final_population_mesh_passed'] = result['final_population_mesh']['passed']
            receipt['fit_actual_cpu'] = {arm: row['actual_fit_cpu'] for arm, row in result['fit'].items()}
            receipt['fit_updates'] = {arm: row['updates'] for arm, row in result['fit'].items()}
        receipt['phase'] = 'packaging'
    except BaseException as exc:
        receipt['wrapper_exception_type'] = type(exc).__name__
        receipt['wrapper_exception_message'] = str(exc).replace(str(work), '<seed-workspace>')
        receipt['scientific_complete'] = False
    finally:
        if child is not None and child.poll() is None:
            try:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait(timeout=5)
            except BaseException:
                receipt['child_cleanup_unconfirmed'] = True
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt['child_process_cpu_including_interpreter_startup'] = (
            usage.ru_utime+usage.ru_stime-child_cpu_start.ru_utime-child_cpu_start.ru_stime)
        receipt['wrapper_wall_until_packaging'] = time.perf_counter()-started
        receipt['time_scope'] = 'Child process CPU includes interpreter startup; inner FULL_CLOCK retains its own declared main scope. Wrapper wall includes assembly and waiting but excludes final zip writing and cloud transfer.'
        files = {}
        if owned_workspace:
            for name in ['RUN_STARTED.json', 'stdout.log', 'stderr.log']:
                path = work/name
                if path.is_file() and not path.is_symlink():
                    files[name] = path
            output = package/f'run_{seed}' if package is not None else None
            if output is not None and output.is_dir():
                for path in sorted(output.rglob('*')):
                    if path.is_file() and not path.is_symlink():
                        files['scientific/'+str(path.relative_to(output))] = path
        receipt['artifact_inventory'] = {
            name: {'bytes': path.stat().st_size, 'sha256': _sha(path)}
            for name, path in files.items()}
        if artifact.exists():
            print(json.dumps({'seed': seed, 'artifact_already_exists': True,
                              'scientific_complete': False, 'receipt': receipt}, sort_keys=True))
            raise RuntimeError('Existing artifact was preserved; no overwrite or duplicate fit.')
        with zipfile.ZipFile(artifact, 'x', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            z.writestr('WRAPPER_RECEIPT.json', json.dumps(receipt, indent=2, sort_keys=True)+'\n')
            for name, path in files.items():
                z.write(path, name)
        print(json.dumps({'seed': seed, 'scientific_complete': receipt['scientific_complete'],
                          'artifact': artifact.name, 'artifact_bytes': artifact.stat().st_size,
                          'artifact_sha256': _sha(artifact),
                          'phase': receipt['phase']}, sort_keys=True))
    if not receipt['scientific_complete']:
        raise RuntimeError('Scientific seed did not complete; failure/partial artifact retained.')
