"""Draft isolated phase bootstrap; execute only after the entire bundle is reviewed."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import runpy
import sys
import time

PROFILES = {
    'fetch': {'cpu_soft_seconds': 20, 'cpu_hard_seconds': 25, 'wall_seconds': 60,
              'address_space_bytes': 512 << 20, 'file_bytes': 32 << 20},
    'science': {'cpu_soft_seconds': 450, 'cpu_hard_seconds': 460, 'wall_seconds': 480,
                'address_space_bytes': 8 << 30, 'file_bytes': 32 << 20}}


def identity(path):
    raw = Path(path).read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def emit(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    try:
        with Path(path).open('xb') as stream:
            stream.write(raw)
            stream.flush()
    except BaseException as error:
        print(json.dumps({'bootstrap_receipt_write_failed': type(error).__name__, 'record': value},
                         sort_keys=True, allow_nan=False), flush=True)
        raise


def lower(kind, soft, hard):
    before_soft, before_hard = resource.getrlimit(kind)
    cap = lambda old, new: new if old == resource.RLIM_INFINITY else min(old, new)
    hard = cap(before_hard, hard)
    resource.setrlimit(kind, (min(cap(before_soft, soft), hard), hard))
    return list(resource.getrlimit(kind))


def main(args):
    source, cache, out = map(lambda p: Path(p).resolve(), (args.source, args.cache, args.out))
    profile = PROFILES[args.phase]
    with (source / 'EXECUTION_PROTOCOL.json').open('rb') as stream:
        protocol_raw = stream.read(65537)
    if len(protocol_raw) > 65536 or json.loads(protocol_raw)['phase_resources'][args.phase] != profile:
        raise ValueError('phase_resource_declaration_changed')
    os.umask(0o077)
    limits = {'CPU': lower(resource.RLIMIT_CPU, profile['cpu_soft_seconds'], profile['cpu_hard_seconds']),
        'AS': lower(resource.RLIMIT_AS, profile['address_space_bytes'], profile['address_space_bytes']),
        'FSIZE': lower(resource.RLIMIT_FSIZE, profile['file_bytes'], profile['file_bytes']),
        'CORE': lower(resource.RLIMIT_CORE, 0, 0), 'NOFILE': lower(resource.RLIMIT_NOFILE, 128, 128)}
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.nice(0) < 15:
        os.nice(15 - os.nice(0))
    before = identity(__file__)
    emit(out / 'PROCESS_LIMITS.json', {'schema': 'hepta.greedy-model.phase-limits.v1',
        'phase': args.phase, 'profile': profile, 'actual_rlimits': limits,
        'affinity': sorted(os.sched_getaffinity(0)), 'nice': os.nice(0),
        'python': sys.version, 'bootstrap_source': before,
        'limits_applied_before_scientific_imports': True, 'cgroup_enforced': False,
        'address_space_is_not_RSS_quota': True})
    if args.phase == 'fetch':
        sys.argv = [str(source / 'public_checkpoint_fetch.py'), '--cache', str(cache), '--out', str(out)]
        runpy.run_path(sys.argv[0], run_name='__main__')
        return
    # Empty task-owned HF caches; HOME is inherited and is never reassigned.
    hf = out / 'empty_hf_cache'
    hf.mkdir(mode=0o700, exist_ok=False)
    os.environ.update(HF_HOME=str(hf), HF_HUB_CACHE=str(hf / 'hub'), HF_HUB_OFFLINE='1',
                      TRANSFORMERS_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1', CUDA_VISIBLE_DEVICES='')
    for key in ('OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'NUMEXPR_NUM_THREADS',
                'VECLIB_MAXIMUM_THREADS', 'BLIS_NUM_THREADS', 'RAYON_NUM_THREADS'):
        os.environ[key] = '1'
    os.environ['TOKENIZERS_PARALLELISM'] = 'false'
    counts = {'network_attempts': 0, 'subprocess_attempts': 0,
              'unexpected_weight_open_attempts': 0, 'allowed_checkpoint_open_events': 0}
    expected_model = cache / 'model.safetensors'
    def audit(event, values):
        if event in ('socket.connect', 'socket.connect_ex', 'socket.getaddrinfo', 'socket.bind'):
            counts['network_attempts'] += 1
            raise RuntimeError('offline_science_network_forbidden')
        if event in ('subprocess.Popen', 'os.system', 'os.posix_spawn', 'os.posix_spawnp') or event.startswith('os.exec'):
            counts['subprocess_attempts'] += 1
            raise RuntimeError('offline_science_subprocess_forbidden')
        if event == 'open' and values and isinstance(values[0], (str, bytes)):
            path = Path(os.fsdecode(values[0]))
            if path.suffix.lower() in ('.safetensors', '.bin', '.pt', '.pth'):
                if path.resolve() != expected_model:
                    counts['unexpected_weight_open_attempts'] += 1
                    raise RuntimeError('offline_science_unexpected_weight_path')
                counts['allowed_checkpoint_open_events'] += 1
    sys.addaudithook(audit)
    sys.path.insert(0, str(source / 'science'))
    prepared = source / 'prepared'
    protocol = source / 'SCIENTIFIC_PROTOCOL.json'
    source_manifest = source / 'science/SOURCE_MANIFEST.json'
    sys.argv = [str(source / 'science/run_greedy_replay.py'), '--cache', str(cache),
        '--prepared', str(prepared), '--assets-manifest', str(prepared / 'ORIGINAL_ASSETS_MANIFEST.json'),
        '--model-assets-manifest', str(source / 'MODEL_LOAD_ASSETS.json'),
        '--source-manifest', str(source_manifest), '--source-sha256', identity(source_manifest)['sha256'],
        '--protocol', str(protocol), '--protocol-sha256', identity(protocol)['sha256'],
        '--out', str(out / 'science')]
    started, code, error = time.monotonic(), None, None
    try:
        runpy.run_path(sys.argv[0], run_name='__main__')
        code = 0
    except SystemExit as exc:
        code = exc.code if type(exc.code) is int else 1 if exc.code else 0
        raise
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'reason': 'see_owned_child_stderr'}
        raise
    finally:
        emit(out / 'OFFLINE_GUARD.json', {'schema': 'hepta.greedy-model.offline-guard.v1',
            'scope': 'Python audit events supplement reviewed source; not an OS/native-library security proof.',
            'observed_counts': counts, 'entry_exit_code': code, 'entry_exception': error,
            'elapsed_seconds_before_receipt': time.monotonic() - started,
            'source_before': before, 'source_after': identity(__file__),
            'pretrained_loading_api_invoked_by_reviewed_runner': False,
            'tokenizer_instances_constructed_by_reviewed_runner': 0,
            'checkpoint_file_hash_verified_by_runner': 'see_scientific_result_not_inferred_from_open_events'})


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--phase', choices=('fetch', 'science'), required=True)
    for name in ('source', 'cache', 'out'):
        parser.add_argument('--' + name, required=True)
    main(parser.parse_args())
