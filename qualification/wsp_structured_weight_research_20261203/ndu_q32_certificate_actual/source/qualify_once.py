"""Bounded one-shot build + eight synthetic methods; never an actual-data owner."""
import time
START = time.monotonic()
import ctypes
import hashlib
import json
import math
import os
from pathlib import Path
import re
import resource
import signal
import stat
import subprocess
import sys

CODE_FILES = ('Cargo.toml', 'certificate.rs', 'lib.rs', 'main.rs',
              'qualification_cases.rs', 'qualify_once.py')
AUTHORITY_FILES = ('fixed.rs', 'recursive.rs')
AUTHORITY_DIGESTS = {
    'fixed.rs': {'bytes': 935, 'sha256': 'f400db811f757422339f5800de2451a7250bc582726c70c617138461ea52ead2'},
    'recursive.rs': {'bytes': 5219, 'sha256': '8f5b71cbbc217d4b07a0d4797944eedf5d3c3bd3884cd6fbcb304a48318102fb'},
}
METHODS = (
    'q32_nearest_even_and_signed_limits', 'dag_subsolution_and_actual_strict_root',
    'dag_clip_plateau_and_wrong_value', 'ratio_reversal_and_positive_denominator',
    'transient_reset_and_divergence', 'rate_resources_connectivity_and_positive_time',
    'reference_binding_and_unbound_checkpoint', 'checked_arithmetic_and_invalid_graph')
LIMITS = {'CPU_seconds': 30, 'wall_seconds': 60, 'build_CPU_seconds': 20,
          'build_wall_seconds': 40, 'qualification_CPU_seconds': 5,
          'qualification_wall_seconds': 10, 'address_space_bytes_per_process': 2 << 30,
          'file_bytes': 8 << 20, 'output_bytes': 32 << 20,
          'terminal_reserve_bytes': 1 << 20, 'minimum_free_bytes': 2 << 30}
SCIENTIFIC_KEY = 'hepta-ndu-q32-certificate-qualification-20261203-v2'
QUAL_STATUS = 'PASS_NEW_NDU_Q32_CERTIFICATE_QUALIFICATION'
ROOT = None
CHILD = None
STEPS = []
CHILD_HISTORY_COMPLETE = True
OWNED_CHILD_ISOLATION_ESTABLISHED = False


def need(condition, message):
    if not condition:
        raise ValueError(message)


def pairs(items):
    result = {}
    for key, value in items:
        need(key not in result, 'duplicate JSON key')
        result[key] = value
    return result


def decoded(raw):
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'),
                       ensure_ascii=True, allow_nan=False) + '\n').encode('ascii')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def integer(value):
    return type(value) is int


def same_pin(actual, expected):
    need(type(expected) is dict and set(expected) == {'bytes', 'sha256'}, 'exact pin keys')
    need(integer(expected['bytes']) and expected['bytes'] >= 0, 'pin byte count')
    need(type(expected['sha256']) is str and re.fullmatch('[0-9a-f]{64}', expected['sha256']),
         'pin digest')
    need(actual == expected, 'full byte length / SHA mismatch')


def read(path, cap):
    path = Path(path)
    need(path.is_absolute(), 'absolute file path required')
    info = path.lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_size <= cap, 'regular bounded file')
    with path.open('rb') as stream:
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    need(len(raw) == info.st_size and len(raw) <= cap and
         (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns) ==
         (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), 'stable complete read')
    return raw


def pin(path, cap):
    raw = read(path, cap)
    return {'bytes': len(raw), 'sha256': sha(raw)}


def usage():
    own = resource.getrusage(resource.RUSAGE_SELF)
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    own_cpu = own.ru_utime + own.ru_stime
    child_cpu = children.ru_utime + children.ru_stime
    return {'self_CPU': own_cpu, 'reaped_children_CPU': child_cpu,
            'CPU': own_cpu + child_cpu, 'wall': time.monotonic() - START}


def costs_within(cost, cpu, wall):
    return all(type(cost[k]) in (int, float) and not isinstance(cost[k], bool)
               and math.isfinite(cost[k]) and cost[k] >= 0 for k in ('CPU', 'wall')) \
        and cost['CPU'] <= cpu and cost['wall'] <= wall


def budget():
    need(costs_within(usage(), 30, 60), 'whole observed CPU/wall cap')


def alarm(_signum, _frame):
    raise TimeoutError('absolute owner wall deadline')


def fsync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def inventory():
    if ROOT is None:
        return {}
    found = {}
    total = 0
    for parent, dirs, files in os.walk(ROOT, followlinks=False):
        for name in dirs:
            info = (Path(parent) / name).lstat()
            need(stat.S_ISDIR(info.st_mode), 'owned tree directory type')
        for name in files:
            path = Path(parent) / name
            info = path.lstat()
            need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, 'owned output regular / single-link')
            total += info.st_size
            found[str(path.relative_to(ROOT))] = info.st_size
    need(total <= LIMITS['output_bytes'], 'complete output extent')
    return {'bytes': total, 'files': found}


def put(relative, raw):
    need(ROOT is not None and type(raw) is bytes, 'owned output bytes')
    rel = Path(relative)
    need(not rel.is_absolute() and '..' not in rel.parts, 'owned relative path')
    need(len(raw) <= LIMITS['file_bytes'], 'single output cap')
    before = inventory()
    need(before['bytes'] + len(raw) <= LIMITS['output_bytes'], 'output before write cap')
    path = ROOT / rel
    need(path.parent.is_dir() and not path.parent.is_symlink(), 'owned existing parent')
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    need(read(path, LIMITS['file_bytes']) == raw, 'output complete readback')
    fsync_dir(path.parent)
    inventory()
    return {'path': str(path), 'bytes': len(raw), 'sha256': sha(raw)}


def own_children():
    """Only this process's task children, never host-wide process enumeration."""
    main_children = Path('/proc/self/task') / str(os.getpid()) / 'children'
    need(main_children.is_file(), 'observable current main-thread children interface required')
    paths = list(Path('/proc/self/task').glob('*/children'))
    need(main_children in paths, 'nonempty task catalogue must cover current main thread')
    found = set()
    for path in paths:
        found.update(int(value) for value in path.read_text().split())
    return sorted(found)


def establish_child_isolation():
    global OWNED_CHILD_ISOLATION_ESTABLISHED
    need(own_children() == [], 'fresh owner has no preexisting children')
    libc = ctypes.CDLL(None, use_errno=True)
    need(libc.prctl(36, 1, 0, 0, 0) == 0, 'establish owned child subreaper')
    OWNED_CHILD_ISOLATION_ESTABLISHED = True


def stop_owned_child():
    global CHILD, CHILD_HISTORY_COMPLETE
    if CHILD is None:
        return {'needed': False, 'complete': CHILD_HISTORY_COMPLETE}
    process = CHILD
    deadline = time.monotonic() + 5
    detail = {'needed': True, 'pid': process.pid, 'complete': False,
              'cleanup_scope': 'own successful Popen group and fresh-owner adopted children only',
              'arbitrary_descendant_absence_attested': False, 'adopted_reaped': []}
    try:
        need(OWNED_CHILD_ISOLATION_ESTABLISHED, 'owned child isolation before cleanup')
        if process.poll() is None or own_children():
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        process.wait(timeout=max(0.001, deadline-time.monotonic()))
        detail['returncode'] = process.returncode
        while True:
            while True:
                try:
                    pid, status = os.waitpid(-1, os.WNOHANG)
                except ChildProcessError:
                    pid = 0
                if not pid:
                    break
                detail['adopted_reaped'].append({'pid': pid, 'wait_status': status})
            remaining = own_children()
            if not remaining or time.monotonic() >= deadline:
                detail['remaining_owned_children'] = remaining
                break
            for pid in remaining:
                try:
                    os.kill(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            time.sleep(min(0.01, max(0., deadline-time.monotonic())))
        detail['complete'] = process.returncode is not None and not detail['remaining_owned_children']
    except BaseException as exc:
        detail['error'] = type(exc).__name__ + ': ' + str(exc)
    CHILD_HISTORY_COMPLETE &= detail['complete']
    CHILD = None
    return detail


def child_limits(cpu):
    def apply():
        resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu + 1))
        resource.setrlimit(resource.RLIMIT_AS, (LIMITS['address_space_bytes_per_process'],) * 2)
        resource.setrlimit(resource.RLIMIT_FSIZE, (LIMITS['file_bytes'],) * 2)
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    return apply


def run(argv, label, wall, cpu, environment):
    global CHILD
    need(OWNED_CHILD_ISOLATION_ESTABLISHED, 'owned child admission before every launch')
    budget()
    before = usage()
    record = {'label': label, 'argv': argv, 'attempted': False, 'reaped': False,
              'complete': False, 'pid': None}
    STEPS.append(record)
    out_path, err_path = ROOT / (label + '.stdout'), ROOT / (label + '.stderr')
    with out_path.open('xb') as stdout, err_path.open('xb') as stderr:
        process = subprocess.Popen(argv, cwd=ROOT / 'build_source', env=environment,
                                   stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                   start_new_session=True, preexec_fn=child_limits(cpu))
        CHILD = process
        record.update(attempted=True, pid=process.pid)
        process.wait(timeout=min(wall, max(0.001, 60 - (time.monotonic() - START))))
        record.update(returncode=process.returncode, reaped=True)
        stdout.flush(); os.fsync(stdout.fileno())
        stderr.flush(); os.fsync(stderr.fileno())
    record['remaining_owned_children'] = own_children()
    record['arbitrary_descendant_absence_attested'] = False
    need(record['remaining_owned_children'] == [], 'unexpected adopted child after direct child exit')
    CHILD = None
    stdout = read(out_path, LIMITS['file_bytes'])
    stderr = read(err_path, LIMITS['file_bytes'])
    record['stdout'] = {'bytes': len(stdout), 'sha256': sha(stdout)}
    record['stderr'] = {'bytes': len(stderr), 'sha256': sha(stderr)}
    after = usage()
    record['observed_scope_cost'] = {'CPU': after['CPU'] - before['CPU'],
                                    'wall': after['wall'] - before['wall']}
    need(costs_within(record['observed_scope_cost'], cpu, wall), 'child phase observed cap')
    need(process.returncode == 0, label + ' nonzero exit')
    record['complete'] = True
    put(label + '.receipt.json', canonical(record))
    budget()
    return stdout


def verified_sources(protocol, source_root):
    expected = protocol['source_pins']
    need(type(expected) is dict and set(expected) == set(CODE_FILES), 'closed six source files')
    actual = {}
    for name in CODE_FILES:
        raw = read(source_root / name, 2 << 20)
        actual[name] = {'bytes': len(raw), 'sha256': sha(raw)}
        same_pin(actual[name], expected[name])
    need(set(protocol['authority_pins']) == set(AUTHORITY_FILES), 'two original authority files')
    for name in AUTHORITY_FILES:
        descriptor = protocol['authority_pins'][name]
        need(set(descriptor) == {'path', 'bytes', 'sha256'}, 'original authority descriptor')
        expected_pin = {k: descriptor[k] for k in ('bytes', 'sha256')}
        same_pin(expected_pin, AUTHORITY_DIGESTS[name])
        same_pin(pin(Path(descriptor['path']), 2 << 20), expected_pin)
    return actual


def main():
    global ROOT
    result = {'schema': 'hepta.ndu.q32-certificate.qualification-owner.v2', 'status': 'FAILED',
              'scientific_key': SCIENTIFIC_KEY, 'steps': STEPS, 'builds_started': 0,
              'qualifications_started': 0, 'new_actual_checkpoint_experiments': 0,
              'new_actual_worlds': 0, 'new_NN': 0, 'new_DP': 0, 'new_solver': 0,
              'new_gradients': 0, 'qualification_result': None, 'error': None}
    original_error = None
    try:
        signal.signal(signal.SIGALRM, alarm)
        signal.setitimer(signal.ITIMER_REAL, max(0.001, 60 - (time.monotonic() - START)))
        resource.setrlimit(resource.RLIMIT_CPU, (30, 31))
        resource.setrlimit(resource.RLIMIT_AS, (LIMITS['address_space_bytes_per_process'],) * 2)
        resource.setrlimit(resource.RLIMIT_FSIZE, (LIMITS['file_bytes'],) * 2)
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        need(__debug__ and sys.flags.isolated and sys.dont_write_bytecode, 'fixed -I -B, no -O entry')
        need(len(sys.argv) == 2, 'one frozen protocol argument')
        protocol_path = Path(sys.argv[1])
        protocol_raw = read(protocol_path, 2 << 20)
        protocol = decoded(protocol_raw)
        need(protocol['schema'] == 'hepta.ndu.q32-certificate.qualification-protocol.v2'
             and protocol['status'] == 'FROZEN_NEW_NDU_Q32_QUALIFICATION'
             and protocol['scientific_key'] == SCIENTIFIC_KEY, 'frozen identity')
        need(protocol['limits'] == LIMITS and
             all(integer(x) for x in protocol['limits'].values()), 'exact fixed budget')
        need(protocol['methods'] == list(METHODS) and protocol['expected_verifier_calls'] == 25
             and protocol['expected_accepted_calls'] == 11 and protocol['expected_rejected_calls'] == 14,
             'fixed eight methods and 25 calls')
        need(type(protocol['reviews']) is list and len(protocol['reviews']) >= 1,
             'frozen source review receipt')
        for review in protocol['reviews']:
            need(set(review) == {'path', 'bytes', 'sha256'}, 'review source pin')
            same_pin(pin(Path(review['path']), 2 << 20),
                     {k: review[k] for k in ('bytes', 'sha256')})
        source_root = Path(protocol['source_root'])
        need(source_root == Path(__file__).resolve().parent, 'actual owner directory binding')
        sources = verified_sources(protocol, source_root)
        python = protocol['python']
        need(set(python) == {'path', 'bytes', 'sha256'}, 'interpreter pin fields')
        need(Path(sys.executable).resolve() == Path(python['path']), 'exact interpreter')
        same_pin(pin(Path(python['path']), 64 << 20), {k: python[k] for k in ('bytes', 'sha256')})
        compiler = protocol['compiler']
        need(set(compiler) == {'path', 'bytes', 'sha256'}, 'compiler pin fields')
        compiler_path = Path(compiler['path'])
        same_pin(pin(compiler_path, 128 << 20), {k: compiler[k] for k in ('bytes', 'sha256')})
        need(os.access(compiler_path, os.X_OK), 'compiler executable')
        target = Path(protocol['output_root'])
        need(target.is_absolute() and target.parent.is_dir(), 'absolute owned output parent')
        available = os.statvfs(target.parent)
        result['storage_preflight'] = {'parent': str(target.parent), 'device': target.parent.stat().st_dev,
            'free_bytes': available.f_bavail * available.f_frsize}
        need(result['storage_preflight']['device'] == protocol['required_storage_st_dev'] == 66306, 'fixed ai395 work volume')
        need(available.f_bavail * available.f_frsize >= LIMITS['minimum_free_bytes'], 'free-space admission')
        target.mkdir(mode=0o700)
        ROOT = target
        for name in ('build_source', 'tmp'):
            (ROOT / name).mkdir(mode=0o700)
        reserve = ROOT / '.terminal-reserve'
        reserve_bytes = hashlib.shake_256(b'hepta.ndu.q32-certificate.reserve.v2').digest(LIMITS['terminal_reserve_bytes'])
        with reserve.open('xb') as stream:
            need(stream.write(reserve_bytes) == len(reserve_bytes), 'complete reserve write')
            stream.flush()
            os.fsync(stream.fileno())
        need(read(reserve, LIMITS['terminal_reserve_bytes']) == reserve_bytes and
             reserve.stat().st_blocks * 512 >= LIMITS['terminal_reserve_bytes'], 'physically allocated full reserve readback')
        result['reserve_before_children'] = {'bytes': len(reserve_bytes), 'sha256': sha(reserve_bytes),
            'allocated_bytes': reserve.stat().st_blocks * 512, 'fsync_and_readback': True}
        fsync_dir(ROOT)
        allowed_cpus = sorted(os.sched_getaffinity(0))
        need(bool(allowed_cpus), 'CPU affinity domain')
        os.sched_setaffinity(0, {allowed_cpus[0]})
        need(os.sched_getaffinity(0) == {allowed_cpus[0]}, 'one CPU affinity')
        result['affinity'] = [allowed_cpus[0]]
        establish_child_isolation()
        result['owned_child_isolation_established'] = OWNED_CHILD_ISOLATION_ESTABLISHED
        result['arbitrary_descendant_absence_attested'] = False
        result['protocol'] = {'path': str(protocol_path), 'bytes': len(protocol_raw), 'sha256': sha(protocol_raw)}
        result['source_pins'] = sources
        result['compiler'] = compiler
        result['python'] = python
        result['python_version'] = sys.version
        need(sys.implementation.name == 'cpython' and sys.version_info[:3] == (3,14,4), 'bound metadata profile Python3.14.4')
        for name in ('certificate.rs', 'qualification_cases.rs', 'main.rs'):
            put('build_source/' + name, read(source_root / name, 2 << 20))
        environment = {'PATH': '/usr/bin:/bin', 'LANG': 'C', 'LC_ALL': 'C',
                       'TMPDIR': str(ROOT / 'tmp'), 'CARGO_NET_OFFLINE': 'true',
                       'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1',
                       'MKL_NUM_THREADS': '1', 'NUMEXPR_NUM_THREADS': '1'}
        result['child_environment'] = environment
        build_before = usage()
        version = run([str(compiler_path), '--version', '--verbose'], 'compiler_version', 5, 5, environment)
        match = re.match(rb'rustc (\d+)\.(\d+)\.(\d+)(?:\s|[-.])', version)
        need(match is not None and (int(match.group(1)), int(match.group(2))) >= (1, 74),
             'Rust >=1.74 standard-library API')
        result['compiler_version_stdout'] = {'bytes': len(version), 'sha256': sha(version)}
        result['build_dispatch_intents'] = 1
        binary = ROOT / 'ndu-q32-qualification'
        argv = [str(compiler_path), '--edition=2021', '-C', 'opt-level=2', '-C', 'codegen-units=1',
                '-C', 'overflow-checks=yes', '-C', 'panic=abort',
                str(ROOT / 'build_source' / 'main.rs'), '-o', str(binary)]
        run(argv, 'build', 40, 20, environment)
        after_build = usage()
        result['build_including_version_cost'] = {'CPU': after_build['CPU'] - build_before['CPU'],
                                                  'wall': after_build['wall'] - build_before['wall']}
        need(costs_within(result['build_including_version_cost'], 20, 40), 'complete build/version envelope')
        result['binary'] = {'path': str(binary), **pin(binary, 8 << 20)}
        result['qualification_dispatch_intents'] = 1
        q_stdout = run([str(binary), '--qualify', str(ROOT / 'qualification')],
                       'qualification', 10, 5, environment)
        q_raw = read(ROOT / 'qualification' / 'RESULT.json', 1 << 20)
        need(q_stdout == q_raw, 'complete original qualification stdout equality')
        q = decoded(q_raw)
        need(q['schema'] == 'hepta.ndu.q32-certificate.qualification.v1' and q['status'] == QUAL_STATUS,
             'qualification PASS result')
        for key, expected in {'completed_methods': 8, 'verifier_calls': 25,
                              'accepted_verifier_calls': 11, 'rejected_verifier_calls': 14,
                              'direct_RNE_helper_calls_when_complete': 7,
                              'checked_overflow_calls_when_complete': 3,
                              'new_actual_checkpoint_experiments': 0, 'new_actual_worlds': 0,
                              'new_NN': 0, 'new_DP': 0, 'new_solver': 0, 'new_gradients': 0}.items():
            need(integer(q[key]) and q[key] == expected, 'exact qualification count: ' + key)
        need(q['error'] is None, 'qualification has no concealed error')
        trace = read(ROOT / 'qualification' / 'QUALIFICATION_TRACE.txt', 4 << 20)
        for i, method in enumerate(METHODS, 1):
            need(trace.count(('BEGIN_METHOD %d %s\n' % (i, method)).encode()) == 1 and
                 trace.count(('PASS_METHOD %d %s' % (i, method)).encode()) == 1, 'eight complete method markers')
        result['qualification_result'] = {'path': str(ROOT / 'qualification' / 'RESULT.json'),
                                           'bytes': len(q_raw), 'sha256': sha(q_raw)}
        result['qualification_trace'] = {'bytes': len(trace), 'sha256': sha(trace)}
        need(verified_sources(protocol, source_root) == sources, 'complete post-source identity')
        same_pin(pin(compiler_path, 128 << 20), {k: compiler[k] for k in ('bytes', 'sha256')})
        same_pin(pin(Path(python['path']), 64 << 20), {k: python[k] for k in ('bytes', 'sha256')})
        need(read(protocol_path, 2 << 20) == protocol_raw, 'frozen protocol unchanged')
        result['output_before_terminal'] = inventory()
        budget()
        result['status'] = QUAL_STATUS
    except BaseException as exc:
        signal.setitimer(signal.ITIMER_REAL, 0)
        original_error = type(exc).__name__ + ': ' + str(exc)
        result['error'] = original_error
        result['status'] = 'FAILED'
        result['cleanup'] = stop_owned_child()
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    result['observed_children_scope_complete'] = CHILD_HISTORY_COMPLETE
    result['owned_child_isolation_established'] = OWNED_CHILD_ISOLATION_ESTABLISHED
    result['arbitrary_descendant_absence_attested'] = False
    result['builds_started'] = sum(1 for s in STEPS if s['label'] == 'build' and s['attempted'])
    result['qualifications_started'] = sum(1 for s in STEPS if s['label'] == 'qualification' and s['attempted'])
    result['cost_before_terminal_commit'] = usage()
    result['cost_scope'] = ('self plus reaped child CPU; wall since first time import; '
                            'stored snapshot precedes final storage; stdout final observation follows '
                            'all result writes/readbacks/fsync, excludes stdout write and process exit; '
                            'original outer PTY receipt is additionally required')
    result_pin = None
    terminal_error = None
    if ROOT is not None:
        try:
            remaining = 60 - (time.monotonic() - START)
            need(remaining > 0, 'absolute deadline before terminal commit')
            signal.setitimer(signal.ITIMER_REAL, remaining)
            reserve = ROOT / '.terminal-reserve'
            if reserve.exists():
                reserve.unlink()
                fsync_dir(ROOT)
            raw = canonical(result)
            need(len(raw) <= LIMITS['terminal_reserve_bytes'], 'terminal reserved extent')
            result_pin = put('RESULT.json', raw)
            fsync_dir(ROOT)
        except BaseException as exc:
            terminal_error = type(exc).__name__ + ': ' + str(exc)
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
    final_cost = usage()
    complete = result['status'] == QUAL_STATUS and result_pin is not None and terminal_error is None \
        and CHILD_HISTORY_COMPLETE and OWNED_CHILD_ISOLATION_ESTABLISHED and costs_within(final_cost, 30, 60)
    stdout = {'schema': 'hepta.ndu.q32-certificate.qualification-owner-terminal.v2',
              'status': QUAL_STATUS if complete else 'FAILED', 'scientific_key': SCIENTIFIC_KEY,
              'result': result_pin, 'cost_after_result_durability': final_cost,
              'observed_budget_pass': costs_within(final_cost, 30, 60),
              'observed_children_scope_complete': CHILD_HISTORY_COMPLETE,
              'failed_work_prefix_if_result_unavailable': None if result_pin is not None else {
                  'steps': STEPS, 'builds_started': result['builds_started'],
                  'qualifications_started': result['qualifications_started'],
                  'cleanup': result.get('cleanup')},
              'error': original_error, 'terminal_error': terminal_error}
    sys.stdout.buffer.write(canonical(stdout))
    sys.stdout.buffer.flush()
    return 0 if complete else 2


if __name__ == '__main__':
    raise SystemExit(main())
