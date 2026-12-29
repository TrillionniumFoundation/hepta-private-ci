"""Bounded current-environment observation. No model, candidate, or native call."""
from pathlib import Path
import hashlib
import json
import os
import resource
import signal
import sys
import time
import traceback

ROOT = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-shared-W-iterative-J-29c21622-v1')
SOURCE = ROOT / 'source_package'
SOURCE_SHA = 'b60f618621feca5e2917fe5b393478d5a3de390426948ea01a06db9d19bb2553'
OUTPUT = ROOT / 'preflight_current_environment_v1'
WORK, CLOSE, TOTAL = 420, 60, 480
CAP = 128 << 20


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode('ascii')


def main():
    began = time.monotonic()
    closing_at = None
    sys.dont_write_bytecode = True
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (16 << 30, 16 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (240, 300))
    resource.setrlimit(resource.RLIMIT_FSIZE, (32 << 20, 32 << 20))

    def hard(*unused):
        os._exit(124)

    def closing():
        nonlocal closing_at
        if closing_at is None:
            closing_at = min(began + TOTAL, time.monotonic() + CLOSE)
        signal.signal(signal.SIGALRM, hard)
        signal.signal(signal.SIGXCPU, hard)
        left = closing_at - time.monotonic()
        if left <= 0:
            hard()
        signal.setitimer(signal.ITIMER_REAL, left)

    def expired(*unused):
        closing()
        raise TimeoutError('Current environment observation work deadline')

    def check():
        if closing_at is not None:
            if time.monotonic() >= closing_at:
                hard()
        elif time.monotonic() >= began + WORK:
            expired()

    signal.signal(signal.SIGALRM, expired)
    signal.signal(signal.SIGXCPU, expired)
    signal.setitimer(signal.ITIMER_REAL, WORK)
    error = None
    created = False
    total = 0
    saved = {}
    records = []
    before = environment = numeric = resources = after = None

    def sync(path):
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def put(name, raw):
        nonlocal total
        check()
        if type(raw) is not bytes or len(raw) > 32 << 20 or total + len(raw) > CAP:
            raise ValueError('Bounded complete observation originals')
        path = OUTPUT / name
        if path.resolve() != path:
            raise ValueError('No output alias')
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            body = memoryview(raw)
            while body:
                n = os.write(fd, body)
                if n <= 0:
                    raise OSError('Short observation write')
                body = body[n:]
            os.fsync(fd)
        finally:
            os.close(fd)
        sync(path.parent)
        if path.read_bytes() != raw:
            raise ValueError('Complete durable observation readback')
        total += len(raw)
        return {'path': str(path), **pin(raw)}

    def packed(value):
        if type(value) is bytes:
            key = hashlib.sha256(value).hexdigest()
            if key not in saved:
                saved[key] = put('blobs/' + key + '.bin', value)
            return {'type': 'bytes', 'original': saved[key]}
        if value is None or type(value) in (str, bool, int):
            return {'type': type(value).__name__, 'value': value}
        if type(value) is float:
            if not __import__('math').isfinite(value):
                raise ValueError('Finite metadata float')
            return {'type': 'float', 'hex': value.hex()}
        if type(value) in (tuple, list):
            return {'type': type(value).__name__, 'items': [packed(x) for x in value]}
        if type(value) is dict:
            return {'type': 'dict', 'items': [[packed(k), packed(v)] for k, v in value.items()]}
        raise TypeError('Observation retains only primitive metadata and complete byte bodies')

    def retain(label, value):
        if len(records) >= 128 or type(label) is not str:
            raise ValueError('Finite named metadata captures')
        sequence = len(records) + 1
        raw = encode({'label': label, 'value': packed(value)})
        record = put('records/%04d.json' % sequence, raw)
        records.append({'sequence': sequence, 'label': label, **record})
        return {'durable': True, 'sequence': sequence, 'sha256': record['sha256']}

    try:
        allowed = os.sched_getaffinity(0)
        if 23 not in allowed:
            raise ValueError('Declared observer CPU23 is not available')
        os.sched_setaffinity(0, {23})
        if SOURCE.resolve(strict=True) != SOURCE or OUTPUT.exists() or OUTPUT.is_symlink():
            raise ValueError('Actual installed source and new observation namespace')
        source_raw = (SOURCE / 'SOURCE_MANIFEST.json').read_bytes()
        if pin(source_raw)['sha256'] != SOURCE_SHA:
            raise ValueError('Externally reviewed complete source manifest')
        manifest = json.loads(source_raw)
        for name in ('source/iw_contract.py', 'source/iw_sources.py', 'templates/BINDING.template.json'):
            if pin((SOURCE / name).read_bytes()) != manifest['files'][name]:
                raise ValueError('Exact source bootstrap metadata')
        OUTPUT.mkdir(mode=0o700)
        created = True
        (OUTPUT / 'blobs').mkdir(mode=0o700)
        (OUTPUT / 'records').mkdir(mode=0o700)
        sync(OUTPUT)
        sync(ROOT)
        binding_raw = (SOURCE / 'templates/BINDING.template.json').read_bytes()
        binding = json.loads(binding_raw)
        put('BINDING_TEMPLATE.original.json', binding_raw)
        put('SOURCE_MANIFEST.original.json', source_raw)
        fs = os.statvfs(ROOT)
        meminfo = Path('/proc/meminfo').read_bytes()
        mem = {line.split(':')[0]: int(line.split()[1]) * 1024
               for line in meminfo.decode().splitlines() if line.split()[-1] == 'kB'}
        resources = {'free_disk_bytes': fs.f_bavail * fs.f_frsize,
                     'required_free_disk_bytes': 64 << 30,
                     'memory_available_bytes': mem['MemAvailable'],
                     'candidate_address_space_cap_bytes': 16 << 30,
                     'observer_affinity': sorted(os.sched_getaffinity(0)),
                     'resource_values_are_observations_not_reservations': True}
        put('MEMINFO.original.txt', meminfo)
        put('RESOURCES.json', encode(resources))
        if resources['free_disk_bytes'] < 64 << 30 or resources['memory_available_bytes'] < 20 << 30:
            raise ValueError('Current environment/resource observation is not sufficient for this run')
        sys.path.insert(0, str(SOURCE / 'source'))
        import iw_sources
        before = iw_sources.configure(SOURCE, SOURCE_SHA, binding['provider_root'], binding['replay_provider_root'])
        put('SOURCE_BEFORE.json', encode(before))
        import sw_environment
        numeric = sw_environment.ndu_environment(binding['numeric_inputs']['current_environment'], retain=retain)
        torch, np, environment = sw_environment.cached_environment(
            binding['provider_root'], binding['replay_provider_root'], binding['preparation'], retain=retain, check=check)
        sw_environment.cached_environment(binding['provider_root'], binding['replay_provider_root'],
                                         binding['preparation'], retain=retain, check=check, before=environment)
        after = iw_sources.after(SOURCE, SOURCE_SHA, binding)
        if before['own'] != after['own'] or before['inherited']['replay_provider']['actual_inventory'] != after['replay']:
            raise ValueError('Complete source closure changed')
        put('SOURCE_AFTER.json', encode(after))
        for record in list(saved.values()) + records:
            check()
            if pin(Path(record['path']).read_bytes()) != {k: record[k] for k in ('bytes', 'sha256')}:
                raise ValueError('Complete retained metadata original changed')
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    closing()
    result = {'schema': 'root.iterative-J.current-environment-observation.v1',
              'passed': error is None, 'error': error, 'source_manifest_sha256': SOURCE_SHA,
              'resources': resources, 'numeric_environment': numeric, 'combined_environment': environment,
              'retained_complete_byte_originals': list(saved.values()), 'metadata_records': records,
              'model_forward_calls': 0, 'projection_calls': 0, 'candidate_calls': 0,
              'native_calls': 0, 'target_reads': 0, 'environment_mutated': False,
              'scientific_or_performance_outcome_claimed': False,
              'elapsed_seconds': time.monotonic() - began}
    if created:
        result_pin = put('RESULT.json', encode(result))
    else:
        result_pin = None
    check()
    print(json.dumps({'passed': result['passed'], 'error': error, 'result': result_pin}, sort_keys=True), flush=True)
    check()
    os._exit(0 if result['passed'] else 1)


if __name__ == '__main__':
    main()
