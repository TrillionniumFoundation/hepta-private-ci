"""One normal user-manager service; launcher/client and science use separate groups.
Only this new pinned unit may be started or stopped. No shell, sudo, retry, remote
session, package installation, model import or acceptance-threshold change here.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import selectors
import signal
import stat
import subprocess
import sys
import time

TASK = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-p50-dyadic64-real-tree-677d-v1')
UNIT = 'hepta-p50-dyadic64-real-tree-677d-v1.service'
PYTHON = '/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python'
PY_SHA = '665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a'
ROOT = TASK/'carrier'
START = time.monotonic()
RUNNER = '/usr/bin/systemd-run'
CTL = '/usr/bin/systemctl'
PROPERTIES = ['Restart=no', 'MemoryAccounting=yes', 'CPUAccounting=yes',
    'MemoryMax=1073741824', 'MemorySwapMax=0', 'CPUQuota=100%', 'CPUQuotaPeriodSec=100ms',
    'RuntimeMaxSec=595s', 'TimeoutStartSec=10s', 'TimeoutStopSec=5s',
    'KillMode=control-group', 'SendSIGKILL=yes', 'NoNewPrivileges=yes', 'Nice=15']
UNSET = ['ATEN_CPU_CAPABILITY', 'DNNL_DEFAULT_FPMATH_MODE', 'MKL_CBWR', 'MKL_DEBUG_CPU_TYPE',
    'MKL_NUM_THREADS', 'OMP_NUM_THREADS', 'ONEDNN_DEFAULT_FPMATH_MODE', 'OPENBLAS_NUM_THREADS',
    'LD_LIBRARY_PATH', 'LD_PRELOAD', 'PYTHONPATH', 'PYTHONHOME']
SHOW = ['Id', 'Description', 'LoadState', 'ActiveState', 'SubState', 'Result', 'ExecMainCode',
    'ExecMainStatus', 'MainPID', 'ControlGroup', 'MemoryMax', 'MemorySwapMax', 'CPUQuotaPerSecUSec',
    'CPUUsageNSec', 'MemoryPeak', 'RuntimeMaxUSec', 'TimeoutStartUSec', 'TimeoutStopUSec',
    'KillMode', 'SendSIGKILL', 'Restart', 'Nice', 'CollectMode']
LABELS = ('run_version', 'ctl_version', 'unit_preflight', 'unit_final',
          'unit_cleanup_probe', 'unit_stop', 'unit_cleanup_final') + tuple('unit_initial_'+str(i) for i in range(5))
CAPS = {name+suffix: 32768 for name in LABELS for suffix in ('.stdout', '.stderr')}
CAPS.update({'science.stdout': 2 << 20, 'science.stderr': 2 << 20,
    'source.original.py': 65536, 'input.original.json': 32768,
    'COLLECTION.json': 262144, 'RECEIPT.json': 131072})
FILES, COMMANDS, READS = {}, [], {}
OWNED = False
CLIENT = None
CONFIG = None
DESCRIPTION = None
GROUP = None
OBSERVED_OWN_UNIT = False
CLEANUP_ATTEMPTED = False
COLLECTION_ATTEMPTED = False
REPORT = {'schema': 'hepta.fixed677d.episode-tree-desktop-carrier.v1', 'complete': False,
    'scientific_start_attempts': 0, 'scientific_retries': 0, 'scientific_queries_in_launcher': 0,
    'one_scientific_process_does_not_mean_one_total_process': True,
    'outer_and_scientific_cgroups_are_distinct': True,
    'aggregate_memory_claimed_as_1GiB': False, 'external_normal_terminal_required': True}


def need(ok, text):
    if not ok: raise ValueError(text)


def sha(body): return hashlib.sha256(body).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def parse(body):
    def unique(rows):
        result = {}
        for k, v in rows:
            need(k not in result, 'duplicate JSON key'); result[k] = v
        return result
    return json.loads(body, object_pairs_hook=unique,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite JSON')))


def safe(path):
    path = Path(path)
    need(path.is_absolute() and '..' not in path.parts, 'absolute canonical path')
    for item in [path]+list(path.parents): need(not item.is_symlink(), 'no symlink')
    return path


def stamp(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_mode, s.st_nlink)


def read(path, cap, expected=None):
    path = safe(path); fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        a = os.fstat(stream.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and 0 <= a.st_size <= cap, 'bounded regular file')
        body = stream.read(a.st_size+1); b = os.fstat(stream.fileno())
    need(stamp(a) == stamp(b) == stamp(path.lstat()) and len(body) == a.st_size, 'stable full saved bytes')
    pin = {'bytes': len(body), 'sha256': sha(body)}
    if expected is not None: need(all(pin[k] == expected[k] for k in pin), 'frozen complete byte identity')
    if expected is not None:
        row = {**pin, 'version': list(map(str, stamp(b)))}
        need(READS.setdefault(str(path), row) == row, 'input unchanged since first read')
    return body


def write(name, body):
    need(OWNED and name in CAPS and name not in FILES and len(body) <= CAPS[name], 'bounded own output')
    path = safe(ROOT/name)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(body); stream.flush(); os.fsync(stream.fileno())
    need(read(path, CAPS[name]) == body, 'complete carrier readback')
    FILES[name] = {'bytes': len(body), 'sha256': sha(body)}


def client_env():
    return {'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8',
            'XDG_RUNTIME_DIR': '/run/user/'+str(os.getuid())}


def drive(process, label, deadline):
    """Drain bounded bytes; raising never implies that a manager-owned unit stopped."""
    selector = selectors.DefaultSelector(); sinks = {}; counts = {}
    try:
        for suffix, pipe in (('.stdout', process.stdout), ('.stderr', process.stderr)):
            name = label+suffix; need(name in CAPS and name not in FILES, 'fixed command output name')
            fd = os.open(safe(ROOT/name), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            sinks[pipe] = (name, os.fdopen(fd, 'wb')); counts[name] = 0
            os.set_blocking(pipe.fileno(), False); selector.register(pipe, selectors.EVENT_READ)
        while selector.get_map() or process.poll() is None:
            need(time.monotonic() < deadline, 'bounded command wait')
            for key, _ in selector.select(min(0.1, max(0.001, deadline-time.monotonic()))):
                chunk = os.read(key.fileobj.fileno(), 65536)
                if not chunk:
                    selector.unregister(key.fileobj); continue
                name, sink = sinks[key.fileobj]; remaining = CAPS[name]-counts[name]
                kept = chunk[:remaining]; sink.write(kept); counts[name] += len(kept)
                need(len(kept) == len(chunk), 'command output exceeded cap; preserved bounded prefix')
        return process.wait(timeout=0.5)
    finally:
        selector.close()
        for pipe, (name, sink) in sinks.items():
            sink.flush(); os.fsync(sink.fileno()); sink.close()
            body = read(ROOT/name, CAPS[name]); FILES[name] = {'bytes': len(body), 'sha256': sha(body)}
            pipe.close()


def kill_client(process):
    if process is None or process.poll() is not None: return
    os.killpg(process.pid, signal.SIGTERM)
    try: process.wait(timeout=1)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        try: process.wait(timeout=1)
        except subprocess.TimeoutExpired: pass


def command(argv, label, seconds=4):
    started = time.monotonic(); process = None; record = {'label': label, 'argv': argv, 'returncode': None}
    try:
        need(time.monotonic()-START < 645, 'bounded lifecycle observation window')
        process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, env=client_env(), start_new_session=True, close_fds=True)
        record['returncode'] = drive(process, label, min(START+649, started+seconds))
        return record['returncode'], read(ROOT/(label+'.stdout'), 32768)
    finally:
        kill_client(process); record['wall_seconds'] = time.monotonic()-started
        COMMANDS.append(record)


def show(label):
    rc, raw = command([CTL, '--user', '--no-ask-password', '--no-pager', 'show',
        '--property='+','.join(SHOW), UNIT], label)
    values = {}
    for line in raw.decode('utf-8', 'strict').splitlines():
        if '=' in line:
            key, value = line.split('=', 1); need(key not in values, 'unique unit property'); values[key] = value
    need(values.get('LoadState') in ('loaded', 'not-found')
         and (rc == 0 or values.get('LoadState') == 'not-found'), 'normal unit status response required')
    return values


def own_unit(values):
    return values.get('Id') == UNIT and values.get('Description') == DESCRIPTION


def remember_group(values):
    global GROUP, OBSERVED_OWN_UNIT
    need(own_unit(values), 'only the newly described source/input-bound unit')
    path = values.get('ControlGroup', '')
    need(path.startswith('/') and '..' not in Path(path).parts and Path(path).name == UNIT, 'own observed cgroup')
    GROUP = path; OBSERVED_OWN_UNIT = True
    REPORT['unit_observed'] = values


def outer_snapshot():
    rows = Path('/proc/self/cgroup').read_text().splitlines()
    groups = [x[3:] for x in rows if x.startswith('0::/')]
    need(len(groups) == 1 and '..' not in Path(groups[0]).parts
         and Path(groups[0]).name.startswith('hepta-runtime-job-')
         and Path(groups[0]).name.endswith('.service') and Path(groups[0]).name != UNIT,
         'actual separate normal H job group')
    root = Path('/sys/fs/cgroup')/groups[0].lstrip('/')
    memory = (root/'memory.max').read_text().strip(); cpu = (root/'cpu.max').read_text().split()
    need(memory.isdecimal() and 0 < int(memory) <= 128 << 20 and len(cpu) == 2
         and all(x.isdecimal() for x in cpu) and 0 < int(cpu[0]) <= int(cpu[1]),
         'outer H manager group <=128MiB and <=one CPU; distinct from science')
    return {'membership': groups[0], 'memory_max_bytes': int(memory), 'cpu_max': cpu,
            'memory_swap_max': (root/'memory.swap.max').read_text().strip(),
            'this_is_not_the_scientific_group': True}


def stopped(values):
    inactive = values.get('LoadState') == 'not-found' or (
        own_unit(values) and values.get('ActiveState') in ('inactive', 'failed') and values.get('MainPID', '0') == '0')
    if GROUP is None: return False
    path = Path('/sys/fs/cgroup')/GROUP.lstrip('/')
    if not path.exists(): return inactive
    events = dict(line.split() for line in (path/'cgroup.events').read_text().splitlines())
    REPORT['last_cgroup_events'] = events
    return inactive and events.get('populated') == '0'


def cleanup():
    """Best-effort bounded stop of this unit only; unknown is never called reclaimed."""
    global CLEANUP_ATTEMPTED
    if REPORT['scientific_start_attempts'] != 1 or CLEANUP_ATTEMPTED: return False
    CLEANUP_ATTEMPTED = True
    values = show('unit_cleanup_probe')
    if stopped(values): return True
    if own_unit(values):
        if values.get('ControlGroup'): remember_group(values)
        command([CTL, '--user', '--no-ask-password', '--no-block', 'stop', UNIT], 'unit_stop', 4)
        until = min(START+642, time.monotonic()+6)
        while time.monotonic() < until:
            if CLIENT is not None and CLIENT.poll() is not None: break
            time.sleep(0.1)
        values = show('unit_cleanup_final')
        return stopped(values)
    REPORT['cleanup_not_issued_without_own_unit_identity'] = True
    return False


def collect(spec, client_code, group_stopped):
    global COLLECTION_ATTEMPTED
    need(not COLLECTION_ATTEMPTED, 'one saved-data collection attempt')
    COLLECTION_ATTEMPTED = True
    caps = spec['output_caps']; actual = {}; root = TASK/'run_01'
    need(len(caps) == 38 and sum(caps.values()) == 94896128, 'fixed38 real-column output schedule')
    if root.is_dir():
        for base, dirs, names in os.walk(root, followlinks=False):
            for name in dirs: need(not (Path(base)/name).is_symlink(), 'no output directory symlink')
            for name in names:
                need(time.monotonic()-START < 649, 'bounded collection window')
                path = Path(base)/name; rel = path.relative_to(root).as_posix()
                need(rel in caps, 'exact scientific output namespace')
                body = read(path, caps[rel]); actual[rel] = {'bytes': len(body), 'sha256': sha(body)}
    result = {'schema': 'hepta.fixed677d.episode-tree-desktop-saved-data-collection.v1', 'complete': False,
        'files': actual, 'service_client_exit': client_code, 'unit_stopped_observed': group_stopped,
        'model_or_codec_imports': 0, 'scientific_method_independently_recomputed': False}
    if 'ARTIFACT_MANIFEST.json' in actual:
        manifest = parse(read(root/'ARTIFACT_MANIFEST.json', caps['ARTIFACT_MANIFEST.json']))
        rows = manifest['files']; expected = {x['name']: {'bytes': x['bytes'], 'sha256': x['sha256']} for x in rows}
        need(len(rows) == len(expected) and manifest['manifest_excludes_itself'] is True
             and expected == {k: v for k, v in actual.items() if k != 'ARTIFACT_MANIFEST.json'}, 'all saved prefix bytes')
        result['prefix_manifest_verified'] = True
        if client_code == 0 and group_stopped:
            need(set(actual) == set(caps) and manifest['complete'] is True, 'all38 success files')
            verification = parse(read(root/'verification.json', caps['verification.json']))
            receipt = parse(read(root/'process_receipt.json', caps['process_receipt.json']))
            science = parse(read(root/'RESULT.json', caps['RESULT.json']))
            need(verification['complete'] is True and verification['program_exit_code'] == 0
                 and receipt['complete'] is True and receipt['program_exit_code'] == 0
                 and science['status'] == 'COMPLETE_FIXED_COLUMN_FORWARD_LAWS'
                 and science['full_trees'] == 22 and len(science['graphs']) == 22
                 and len(science['root_laws']) == 16 and science['weights_updated'] is False
                 and science['deployment_accepted'] is False
                 and verification['deployment_accepted'] is False
                 and receipt['deployment_accepted'] is False, 'saved normal forward-law success')
            result.update(complete=True, status=science['status'], deployment_accepted=False,
                          actual_entropy_or_deployment_verified=False)
    write('COLLECTION.json', encoded(result))
    return result['complete']


def interrupted(signum, frame): raise InterruptedError('outer carrier signal '+str(signum))


def main():
    global OWNED, CLIENT, CONFIG, DESCRIPTION
    code, spec, environment, client_code, reclaimed = 1, None, None, None, False
    try:
        p = argparse.ArgumentParser(); p.add_argument('--source-sha256', required=True)
        p.add_argument('--input-sha256', required=True); args = p.parse_args()
        need(sys.version_info[:3] == (3, 12, 3) and sys.platform == 'linux' and os.getuid() == 1000,
             'fixed normal desktop user/interpreter')
        for kind, soft, hard in ((resource.RLIMIT_AS, 128 << 20, 128 << 20),
             (resource.RLIMIT_CPU, 20, 21), (resource.RLIMIT_FSIZE, 2 << 20, 2 << 20),
             (resource.RLIMIT_NOFILE, 64, 64), (resource.RLIMIT_CORE, 0, 0)):
            old = resource.getrlimit(kind); hi = hard if old[1] == resource.RLIM_INFINITY else min(old[1], hard)
            lo = soft if old[0] == resource.RLIM_INFINITY else min(old[0], soft)
            resource.setrlimit(kind, (min(lo, hi), hi))
        for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGALRM): signal.signal(sig, interrupted)
        signal.alarm(650)
        raw = sys.stdin.buffer.read(32769)
        need(len(raw) <= 32768 and sha(raw) == args.input_sha256, 'complete frozen carrier input')
        CONFIG = parse(raw)
        need(CONFIG['schema'] == 'hepta.fixed677d.episode-tree-desktop-carrier-run.v1'
             and CONFIG['task_root'] == str(TASK) and CONFIG['unit'] == UNIT
             and CONFIG['properties'] == PROPERTIES and CONFIG['unset_environment'] == UNSET
             and CONFIG['carrier_caps'] == CAPS and CONFIG['outer_h_timeout_seconds'] == 660,
             'fixed unit, lifecycle and carrier output profile')
        need(CONFIG['launcher']['sha256'] == args.source_sha256, 'launcher source role and argv agree')
        source = read(sys.argv[0], 65536, {'bytes': CONFIG['launcher']['bytes'], 'sha256': args.source_sha256})
        need(str(Path(sys.executable).resolve()) == PYTHON, 'existing pinned carrier interpreter')
        read(PYTHON, 16 << 20, {'bytes': 8014048, 'sha256': PY_SHA})
        science_raw = read(TASK/'INPUT.json', 65536, CONFIG['science_input']); spec = parse(science_raw)
        read(TASK/'runner.py', 65536, CONFIG['runner'])
        environment = parse(read(TASK/'environment.json', 65536))
        staging = parse(read(TASK/'STAGING.json', 262144))
        need(staging['complete'] is True and staging['exit_code'] == 0
             and staging['runner'] == CONFIG['runner'] and staging['science_input'] == CONFIG['science_input'],
             'full source/input staging completed before launch')
        need(environment['complete'] is True and environment['runner_sha256'] == CONFIG['runner']['sha256']
             and environment['input_sha256'] == CONFIG['science_input']['sha256'], 'successful fixed pure-data staging')
        for tool in ('systemd-run', 'systemctl'):
            item = environment['tools'][tool]; need(item['path'] == '/usr/bin/'+tool, 'normal fixed client path')
            read(item['path'], 4 << 20, item)
        ROOT.mkdir(mode=0o700, exist_ok=False); OWNED = True
        write('source.original.py', source); write('input.original.json', raw)
        REPORT['outer_resources'] = outer_snapshot()
        REPORT['source_sha256'] = sha(source); REPORT['input_sha256'] = sha(raw)
        for path, label in ((RUNNER, 'run_version'), (CTL, 'ctl_version')):
            rc, _ = command([path, '--version'], label); need(rc == 0, 'normal client version query')
        before = show('unit_preflight')
        need(before['LoadState'] == 'not-found' and not (TASK/'run_01').exists(), 'fresh unit and scientific output; never reuse')
        DESCRIPTION = 'hepta-episode-tree-desktop:'+CONFIG['runner']['sha256']+':'+CONFIG['science_input']['sha256']
        argv = [RUNNER, '--user', '--no-ask-password', '--unit='+UNIT, '--wait', '--pipe', '--collect',
                '--service-type=exec', '--description='+DESCRIPTION, '--working-directory='+str(TASK)]
        argv += ['--property='+x for x in PROPERTIES]
        argv += ['--property=UnsetEnvironment='+' '.join(UNSET)]
        argv += ['--setenv=HOME='+str(TASK/'home'), '--setenv=TMPDIR='+str(TASK/'tmp'),
                 '--setenv=PATH='+str(Path(PYTHON).parent)+':/usr/bin:/bin',
                 '--setenv=PYTHONNOUSERSITE=1', '--setenv=PYTHONDONTWRITEBYTECODE=1']
        argv += [PYTHON, '-I', '-B', '-u', str(TASK/'runner.py'),
                 '--source-sha256', CONFIG['runner']['sha256'], '--input-sha256', CONFIG['science_input']['sha256']]
        need(time.monotonic()-START < 20, 'finite preflight before the only start')
        REPORT['argv'] = argv; REPORT['scientific_start_attempts'] = 1
        started = time.monotonic()
        with (TASK/'INPUT.json').open('rb') as science_stdin:
            CLIENT = subprocess.Popen(argv, stdin=science_stdin, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, env=client_env(), start_new_session=True, close_fds=True)
            for index in range(5):
                initial = show('unit_initial_'+str(index))
                if own_unit(initial) and initial.get('ControlGroup'):
                    remember_group(initial); break
                if CLIENT.poll() is not None: break
                if index < 4: time.sleep(2)
            need(OBSERVED_OWN_UNIT, 'bounded initial unit/cgroup observation before continuing')
            client_code = drive(CLIENT, 'science', min(START+625, started+610))
        REPORT['systemd_run_client_exit'] = client_code
        values = show('unit_final'); reclaimed = stopped(values)
        if not reclaimed: reclaimed = cleanup()
        need(reclaimed, 'unit/cgroup termination must be observed, otherwise UNKNOWN')
        if not OBSERVED_OWN_UNIT: raise ValueError('unit identity was never observed')
        for tool in ('systemd-run', 'systemctl'):
            item = environment['tools'][tool]; read(item['path'], 4 << 20, item)
        read(PYTHON, 16 << 20, {'bytes': 8014048, 'sha256': PY_SHA})
        complete = collect(spec, client_code, reclaimed)
        need(complete, 'scientific failure or incomplete saved prefix remains non-success')
        REPORT.update(complete=True, service_client_exit=client_code); code = 0
    except BaseException as exc:
        REPORT.update(complete=False, exception_type=type(exc).__name__, exception=str(exc)[:2048])
        try:
            if OWNED and REPORT['scientific_start_attempts'] == 1 and not reclaimed: reclaimed = cleanup()
        except BaseException as cleanup_error:
            REPORT['cleanup_error'] = type(cleanup_error).__name__+': '+str(cleanup_error)[:512]
        try:
            if OWNED and spec is not None and not COLLECTION_ATTEMPTED:
                collect(spec, client_code, reclaimed)
        except BaseException as collect_error:
            REPORT['collection_error'] = type(collect_error).__name__+': '+str(collect_error)[:512]
    finally:
        try: kill_client(CLIENT)
        except BaseException as exc: REPORT['client_cleanup_error'] = type(exc).__name__
        REPORT.update(unit_stopped_observed=reclaimed, unknown_lifecycle=REPORT['scientific_start_attempts'] == 1 and not reclaimed,
            client_exit_does_not_imply_unit_stopped=True, no_retry_or_old_unit_modification=True,
            wall_seconds=time.monotonic()-START, cpu_seconds=time.process_time(),
            own_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
            own_rlimit_as_bytes=128 << 20, own_cgroup_not_the_scientific_cgroup=True,
            process_exit_code=code, commands=COMMANDS, carrier_files_before_receipt=FILES.copy(),
            actual_inputs=READS, success_requires_external_normal_terminal_and_full_reception=True)
        try:
            if OWNED: write('RECEIPT.json', encoded(REPORT))
        except BaseException as exc:
            code = 2; print(json.dumps({'receipt_failure': type(exc).__name__, 'complete': False}))
        signal.alarm(0)
        print(json.dumps({'schema': REPORT['schema'], 'complete': REPORT['complete'] and code == 0,
            'exit_code': code, 'unit_stopped_observed': reclaimed, 'scientific_start_attempts': REPORT['scientific_start_attempts']}, sort_keys=True))
    raise SystemExit(code)


if __name__ == '__main__': main()
