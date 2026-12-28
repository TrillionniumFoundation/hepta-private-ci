"""Read the complete current prepared tree and report exact differences."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

START = time.monotonic()
SOURCE = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-desktop-projection-29c21622-v5/source')
SOURCE_SHA = '08d556f631d689cfe848875113219d45bd98290c4d4d29dea8ea05c7f3c4607a'
OUTPUT = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-replay-environment-difference-29c21622-v1')


def expired(*unused):
    raise TimeoutError('Bounded read-only environment comparison')


def main():
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (180, 200))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 << 20, 16 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.umask(0o077)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, 300)
    claimed = False
    result = {'schema': 'ndu.environment-difference.observation.v1',
              'passed': False, 'scientific_calls': 0,
              'environment_modified': False, 'old_failed_replay_admitted': False}
    try:
        if SOURCE.resolve() != SOURCE or OUTPUT.resolve() != OUTPUT or OUTPUT.exists():
            raise ValueError('Canonical source and create-only observation')
        OUTPUT.mkdir(mode=0o700); claimed = True
        sys.path.insert(0, str(SOURCE / 'controls'))
        import desktop_io as io
        import desktop_contract as dc
        import desktop_environment as de
        before = io.source(SOURCE, SOURCE_SHA)
        contract, _ = dc.contract(SOURCE)
        origin = dc.PREPARATION / 'SHARED_INVENTORY.json'
        origin_raw = io.read(origin, 16 << 20)
        original = io.parse(origin_raw)
        actual = de.inventory(dc.SHARED, contract['limits'], lambda: None)
        actual_raw = io.canonical(actual)
        wanted = {x['path']: x for x in original['files']}
        got = {x['path']: x for x in actual['files']}
        differences = []
        for name in sorted(set(wanted) | set(got)):
            a, b = wanted.get(name), got.get(name)
            if a != b:
                differences.append({'path': name, 'original': a, 'current': b,
                    'changed_fields': sorted(k for k in set(a or {}) | set(b or {})
                                             if (a or {}).get(k) != (b or {}).get(k))})
        if io.source(SOURCE, SOURCE_SHA) != before or io.read(origin, 16 << 20) != origin_raw:
            raise ValueError('Admitted source/original inventory changed during observation')
        actual_pin = io.write(OUTPUT / 'CURRENT_INVENTORY.json', actual_raw, 16 << 20)
        diff_pin = io.write(OUTPUT / 'DIFFERENCES.json', io.canonical(differences), 16 << 20)
        result.update(passed=True, source_manifest_sha256=SOURCE_SHA,
            original_inventory={'path': str(origin), **io.pin(origin_raw)},
            current_inventory=actual_pin, differences=diff_pin,
            difference_count=len(differences),
            all_path_type_and_content_equal=(set(wanted) == set(got) and all(
                {k:v for k,v in wanted[n].items() if k in ('path','type','bytes','sha256','link_text','target')}
                == {k:v for k,v in got[n].items() if k in ('path','type','bytes','sha256','link_text','target')}
                for n in wanted)),
            old_directory_entries=original['directory_entries'],
            current_directory_entries=actual['directory_entries'],
            old_total_bytes=original['total_file_bytes'],
            current_total_bytes=actual['total_file_bytes'])
    except BaseException as exc:
        result['error'] = {'type': type(exc).__name__, 'message': str(exc),
                           'traceback': traceback.format_exc()}
    signal.setitimer(signal.ITIMER_REAL, 20)
    result['wall_seconds'] = time.monotonic() - START
    usage = resource.getrusage(resource.RUSAGE_SELF)
    result['cpu_user_seconds'] = usage.ru_utime
    result['cpu_system_seconds'] = usage.ru_stime
    raw = (json.dumps(result, sort_keys=True, separators=(',', ':')) + '\n').encode()
    if claimed:
        with (OUTPUT / 'RESULT.json').open('xb') as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
    print(raw.decode(), end='', flush=True)
    os._exit(0 if result['passed'] else 1)


if __name__ == '__main__':
    main()
