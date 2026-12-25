"""One bounded CPU invocation of the unchanged, C-frozen SCAN final reader.

Input restoration may replay only the published, hash-locked weight program.
There is no optimizer, LLM call, new candidate search or change to F evaluation.
Existing F_started.json always prevents another evaluation.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parent
STAGE = 'startup'
COMMANDS = []


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(path):
    value = hashlib.sha256()
    with Path(path).open('rb') as file:
        for part in iter(lambda: file.read(1 << 20), b''):
            value.update(part)
    return value.hexdigest()


def new_json(path, data):
    body = (json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    with path.open('xb') as file:
        file.write(body)
        file.flush()
        os.fsync(file.fileno())
    path.chmod(0o400)
    return hashlib.sha256(body).hexdigest()


def command(name, args, *, cwd=None, env=None, timeout=300):
    stdout, stderr = ROOT / (name + '.stdout'), ROOT / (name + '.stderr')
    started = time.monotonic()
    with stdout.open('xb') as out, stderr.open('xb') as err:
        process = subprocess.Popen(args, cwd=cwd, env=env, stdout=out, stderr=err,
                                   start_new_session=True)
        try:
            code = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            raise RuntimeError(name + ' exceeded its bounded timeout')
    row = {'name': name, 'argv': [str(x) for x in args], 'exit_code': code,
           'seconds': time.monotonic() - started,
           'stdout_sha256': digest(stdout), 'stderr_sha256': digest(stderr),
           'stdout_bytes': stdout.stat().st_size, 'stderr_bytes': stderr.stat().st_size}
    COMMANDS.append(row)
    print(json.dumps({'stage_completed': name, **row}), flush=True)
    require(code == 0, name + ' failed with exit code ' + str(code))
    return stdout


def checked_copy(source, target, expected, extent):
    require(source.is_file() and source.stat().st_size == extent, 'source archive extent differs')
    require(digest(source) == expected, 'source archive identity differs')
    with source.open('rb') as src, target.open('xb') as dst:
        shutil.copyfileobj(src, dst, 1 << 20)
        dst.flush()
        os.fsync(dst.fileno())
    require(target.stat().st_size == extent and digest(target) == expected, 'copied archive differs')
    target.chmod(0o400)


def source_ok(path, commit):
    if not (path / '.git').exists():
        return False
    result = subprocess.run(['git', '-C', str(path), 'rev-parse', 'HEAD'],
                            capture_output=True, text=True, timeout=30, check=False)
    if result.returncode or result.stdout.strip() != commit:
        return False
    return subprocess.run(['git', '-C', str(path), 'diff', '--quiet', 'HEAD', '--'],
                          capture_output=True, timeout=30, check=False).returncode == 0


def copy_public_downloads(source, target):
    # Only the explicitly named public input tree; never a home-directory search.
    files = [path for path in source.rglob('*') if path.is_file()]
    require(len(files) <= 512, 'public cache exceeds bounded file count')
    require(all(not path.is_symlink() for path in files), 'public cache has symlinked files')
    require(sum(path.stat().st_size for path in files) <= 256 << 20, 'public cache exceeds 256 MiB')
    for path in files:
        dest = target / path.relative_to(source)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with path.open('rb') as src, dest.open('xb') as dst:
            shutil.copyfileobj(src, dst, 1 << 20)
    return len(files)


def main(expected_manifest):
    global STAGE
    require(not sys.flags.optimize, 'frozen assertions require ordinary Python')
    manifest_path = ROOT / 'input_manifest.json'
    require(digest(manifest_path) == expected_manifest, 'input manifest identity differs')
    manifest = json.loads(manifest_path.read_bytes())
    require(manifest['schema'] == 'wsp.scan.final64.inputs.v1', 'wrong input manifest')
    require(ROOT == Path(manifest['final_root']), 'remote directory differs')
    require(not (ROOT / 'F_started.json').exists(),
            'F already started: reconcile the original durable job; never rerun')
    require(not (ROOT / 'F_result.json').exists(), 'final result already exists')
    require(sys.version_info >= (3, 12), 'Python >=3.12 is required before F')
    os.environ.update(OPENBLAS_NUM_THREADS='2', OMP_NUM_THREADS='2', MKL_NUM_THREADS='2')
    import numpy as np
    require(tuple(int(x) for x in np.__version__.split('.')[:2]) >= (2, 3),
            'NumPy >=2.3 is required before F')
    env = dict(os.environ)
    env.update(OPENBLAS_NUM_THREADS='2', OMP_NUM_THREADS='2', MKL_NUM_THREADS='2',
               PYTHONDONTWRITEBYTECODE='1', HF_ENDPOINT='https://huggingface.co')
    versions = {'python': sys.version, 'executable': sys.executable, 'numpy': np.__version__,
                'cpu_threads': 2, 'memory_max_bytes_requested': 4 << 30}
    new_json(ROOT / 'environment.json', versions)
    frozen = ROOT / 'frozen'
    identities = {'selection_64.json': manifest['selection_sha256'],
                  'all-collected-artifacts.json': manifest['archive_discovery_sha256'],
                  'recover_public_inputs.py': manifest['recovery_sha256'],
                  'read_final.py': manifest['reader_sha256']}
    for name, expected in identities.items():
        require(digest(frozen / name) == expected, 'frozen input changed: ' + name)
    require(digest(Path(manifest['remote_reader'])) == manifest['reader_sha256'],
            'the original remote frozen reader changed')

    STAGE = 'archive_copy'
    artifacts = ROOT / 'artifacts'
    artifacts.mkdir()
    require([row['shard'] for row in manifest['shards']] == list(range(8)), 'eight archives required')
    for row in manifest['shards']:
        checked_copy(Path(row['source_path']), artifacts / (str(row['shard']) + '.npz'),
                     row['archive_sha256'], row['bytes'])

    STAGE = 'official_source'
    source = next((Path(p) for p in manifest['source_candidates']
                   if source_ok(Path(p), manifest['official_source_commit'])), None)
    reused_source = source is not None
    if source is None:
        source = ROOT / 'WeightCode'
        require(not source.exists(), 'partial source checkout retained; inspect before another action')
        command('git_clone', ['git', '-c', 'http.sslVerify=true', 'clone', '--no-checkout',
                             '--', manifest['official_source_url'], str(source)], timeout=240)
        command('git_checkout', ['git', '-C', str(source), 'checkout', '--detach',
                                manifest['official_source_commit']], timeout=120)
    require(source_ok(source, manifest['official_source_commit']), 'official source is not pinned and clean')

    STAGE = 'public_input_recovery'
    public = ROOT / 'public-inputs'
    public.mkdir()
    cache = next((Path(p) / 'downloads' for p in manifest['input_candidates']
                  if (Path(p) / 'downloads').is_dir()), None)
    cache_files = copy_public_downloads(cache, public / 'downloads') if cache else 0
    env['PYTHONPATH'] = str(source)
    command('public_replay', [sys.executable, '-B', str(frozen / 'recover_public_inputs.py'),
                             str(source), str(public), '--action', 'replay',
                             '--receipt', str(ROOT / 'public_replay.json')], env=env, timeout=900)
    replay = json.loads((ROOT / 'public_replay.json').read_bytes())
    require(replay['source_commit'] == manifest['official_source_commit']
            and replay['script_sha256'] == manifest['recovery_sha256']
            and replay['base_params_sha256'] == manifest['base_params_sha256'],
            'public input replay provenance differs')
    require(replay['replay']['child_sha256'] == manifest['direct_params_sha256']
            and replay['replay']['n_changed'] == 257, 'official direct child differs')

    STAGE = 'pre_F_identity_checks'
    sys.path.insert(0, str(source))
    spec = importlib.util.spec_from_file_location('frozen_scan_final_reader', frozen / 'read_final.py')
    reader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reader)
    chosen = reader.manifest(frozen / 'selection_64.json', manifest['selection_sha256'])
    for row in manifest['shards']:
        require(chosen['sources'][str(row['shard'])]['params_sha256'] == row['archive_sha256'],
                'archive is not in the C-frozen selection')
    from weightcode.baselines.instance_io import load_instance
    from weightcode.common.identity import params_sha256
    from weightcode.examples.scan import INSTANCE_ID
    instance = load_instance(public / 'downloads/hf/weights/instances' / INSTANCE_ID)
    require(params_sha256(instance.params) == chosen['base'], 'base identity differs')
    for parts in chosen['groups'].values():
        for row in parts.values():
            if row['params_sha256'] == chosen['base']:
                continue
            with np.load(artifacts / (str(row['shard']) + '.npz'), allow_pickle=False) as archive:
                values = {key: archive[row['prefix'] + key] for key in instance.params}
            require(params_sha256(values) == row['params_sha256'], 'chosen model identity differs')
            require(all(value.shape == instance.params[key].shape and np.isfinite(value).all()
                        for key, value in values.items()), 'chosen model shape/finite check failed')

    started_record = {'schema': 'wsp.scan.final64.started.v1',
                      'selection_commit': manifest['selection_commit'],
                      'selection_sha256': manifest['selection_sha256'],
                      'input_manifest_sha256': expected_manifest,
                      'wrapper_sha256': digest(Path(__file__)),
                      'reader_sha256': manifest['reader_sha256'],
                      'recovery_sha256': manifest['recovery_sha256'],
                      'public_replay_sha256': digest(ROOT / 'public_replay.json'),
                      'idempotency_key': manifest['evaluation_idempotency_key'],
                      'source_commit': manifest['official_source_commit'],
                      'archives': manifest['shards'], 'environment': versions,
                      'unix_time': time.time(), 'process_pid': os.getpid(),
                      'new_optimizer': False, 'new_llm_discovery': False,
                      'fairness_scope': manifest['fairness_scope']}
    start_sha = new_json(ROOT / 'F_started.json', started_record)
    STAGE = 'frozen_final_evaluation'
    final_output = command('F_reader', [sys.executable, '-B', str(frozen / 'read_final.py'),
                                      str(frozen / 'selection_64.json'), manifest['selection_sha256'],
                                      str(public), str(artifacts)], env=env, timeout=1200)
    result_bytes = final_output.read_bytes()
    result = json.loads(result_bytes)
    require(result['F_evaluated'] is True and result['selection_sha256'] == manifest['selection_sha256'],
            'final output is not bound to the frozen selection')
    require(all(row['metrics']['new']['n'] == 2568 and row['metrics']['old']['n'] == 1000
                for row in result['results'].values()), 'official final population changed')
    with (ROOT / 'F_result.json').open('xb') as output:
        output.write(result_bytes)
        output.flush()
        os.fsync(output.fileno())
    (ROOT / 'F_result.json').chmod(0o400)
    for row in manifest['shards']:
        require(digest(Path(row['source_path'])) == row['archive_sha256']
                and digest(artifacts / (str(row['shard']) + '.npz')) == row['archive_sha256'],
                'archive changed during read')
    require(source_ok(source, manifest['official_source_commit']), 'source changed during read')
    completed = {'schema': 'wsp.scan.final64.completed.v1', 'passed': True,
                 'F_started_sha256': start_sha, 'F_result_sha256': digest(ROOT / 'F_result.json'),
                 'F_result_bytes': len(result_bytes), 'unique_models': result['unique_models'],
                 'selection_sha256': manifest['selection_sha256'],
                 'idempotency_key': manifest['evaluation_idempotency_key'],
                 'commands': COMMANDS, 'reused_official_source': reused_source,
                 'reused_public_cache_files': cache_files,
                 'new_optimizer': False, 'new_llm_discovery': False,
                 'fairness_scope': manifest['fairness_scope']}
    completed_sha = new_json(ROOT / 'F_completed.json', completed)
    print(json.dumps({'complete': True, 'F_completed_sha256': completed_sha, **completed}), flush=True)


if __name__ == '__main__':
    try:
        require(len(sys.argv) == 2, 'expected input-manifest SHA argument')
        main(sys.argv[1])
    except BaseException as error:
        failure = {'schema': 'wsp.scan.final64.failure.v1', 'stage': STAGE,
                   'error_type': type(error).__name__, 'error': str(error),
                   'F_started': (ROOT / 'F_started.json').exists(),
                   'commands': COMMANDS, 'automatic_retry': False}
        if not (ROOT / 'failure.json').exists():
            new_json(ROOT / 'failure.json', failure)
        print(json.dumps(failure, sort_keys=True), flush=True)
        raise
