"""Commit-bound current120 4+1 gate; retained Linux held-leader supervision."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import stat
import subprocess
import sys
import time
import traceback
import xml.etree.ElementTree as ET
import source_guard as guard

WORK = Path(os.environ['CURRENT120_BASE']).resolve(strict=True)
ROOT = Path(os.environ['CURRENT120_EVIDENCE']).resolve(strict=True) / 'gate'
TARGET = Path(os.environ['CARGO_TARGET_DIR']).resolve(strict=True)
HOME_CACHE = Path(os.environ['CARGO_HOME']).resolve(strict=True)
COMPILER = Path(os.environ['CURRENT120_COMPILER']).resolve(strict=True)
NATIVE = Path(os.environ['CODEX_HIA_NATIVE_LIB_DIR'])
PACKAGE = Path(__file__).resolve().parent
MIB = 1024**2
GIB = 1024**3
START = time.monotonic()
DEADLINE = START + 7185
CHILD = HELD = None
REAPED = False
OBSERVATIONS = []
SCAN_COUNT = SCAN_BYTES = 0
CALLS = []
TEST_RESULTS = []
LAST_MONITOR = 0.0
NATIVE_PINS = None
ENV = os.environ.copy()
PLAN = guard.strict_json(guard.read(PACKAGE / 'PROTOCOL.json', MIB))
EXPECTED = guard.strict_json(guard.read(ROOT.parent / 'SOURCE_EXPECTED.json', 64 * MIB))


def require(value, message):
    if not value:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def signature(state):
    return {'dev': state.st_dev, 'ino': state.st_ino, 'mode': stat.S_IMODE(state.st_mode),
            'bytes': state.st_size, 'mtime_ns': state.st_mtime_ns}


def read(path, maximum):
    return guard.read(path, maximum)


def save(name, value):
    guard.save(ROOT / name, value)


def wall():
    require(time.monotonic() < DEADLINE, 'absolute CI gate deadline')


def file_digest(path):
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode), 'regular product')
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(MIB), b''):
            h.update(block)
    require(signature(path.lstat()) == signature(before), 'product changed while hashing')
    return h.hexdigest()


def pin_file(path, cap):
    state = path.lstat()
    require(stat.S_ISREG(state.st_mode) and state.st_size <= cap, 'bounded regular product')
    return {'path': str(path), 'bytes': state.st_size, 'sha256': file_digest(path),
            'signature': signature(state)}


def verify_products(rows):
    for row in rows:
        require(pin_file(Path(row['path']), 2 * GIB) == row, 'consumed product identity changed')


def tree_budget(path, cap):
    if not path.exists():
        return {'files': 0, 'bytes': 0, 'transient_missing': 0}
    count = total = missing = 0
    for parent, directories, files in os.walk(path, followlinks=False):
        for name in directories + files:
            try:
                state = (Path(parent) / name).lstat()
            except FileNotFoundError:
                # Only mutable build/cache trees use this capacity estimate.
                missing += 1
                continue
            count += 1
            total += state.st_size if stat.S_ISREG(state.st_mode) else 0
            require(count <= 500000 and total <= cap, 'mutable resource capacity: ' + str(path))
    return {'files': count, 'bytes': total, 'transient_missing': missing}


def monitor(force=False):
    global LAST_MONITOR
    wall()
    if not force and time.monotonic() - LAST_MONITOR < 5:
        return
    for path in (ROOT, TARGET, HOME_CACHE):
        require(shutil.disk_usage(path).free >= 8 * GIB, 'remaining filesystem capacity')
    tree_budget(TARGET, 45 * GIB)
    tree_budget(HOME_CACHE, 6 * GIB)
    tree_budget(NATIVE, 4 * GIB)
    tree_budget(ROOT.parent, 512 * MIB)
    for suffix in ('stdout', 'stderr'):
        require(all(p.stat().st_size <= 32 * MIB for p in ROOT.glob('*.' + suffix)), 'bounded original stream')
    LAST_MONITOR = time.monotonic()


def source_check(label):
    require(guard.git(WORK, 'rev-parse', 'HEAD').decode().strip() == PLAN['fixed_source_commit'], 'fixed source HEAD')
    rows = guard.inventory(WORK, {row['path']: row for row in EXPECTED})
    require(rows == EXPECTED, 'complete closed source identity')
    save(label + '.source.json', {'files': len(rows), 'sha256': sha(json.dumps(rows, sort_keys=True).encode()),
                                'all_source_bytes_checked': True})
    if NATIVE_PINS is not None:
        require(native_inventory() == NATIVE_PINS, 'original complete native output changed')


def native_inventory():
    rows = []
    total = 0
    for path in sorted(NATIVE.rglob('*')):
        if path.is_dir():
            require(not path.is_symlink(), 'native output no directory alias')
            continue
        row = pin_file(path, 2 * GIB)
        rows.append(row)
        total += row['bytes']
        require(total <= 4 * GIB and len(rows) <= 500000, 'complete native output capacity')
    return rows


def observer_alarm(number,frame):
    raise TimeoutError("bounded procfs observation exceeded 0.5s")

def process_stat(pid):
    raw=(Path("/proc")/str(pid)/"stat").read_bytes()
    require(len(raw)<=4096,"proc stat bound")
    tail=raw[raw.rfind(b")")+2:].split()
    require(len(tail)>=20,"complete proc stat")
    return {"pid":pid,"state":tail[0].decode("ascii"),"ppid":int(tail[1]),
            "pgid":int(tail[2]),"sid":int(tail[3]),"start_ticks":int(tail[19]),
            "stat_bytes":len(raw)}

def group_snapshot():
    global SCAN_COUNT,SCAN_BYTES
    require(CHILD is not None and not REAPED and HELD is not None,"original leader held")
    before=time.monotonic()
    require(signal.getitimer(signal.ITIMER_REAL)==(0.0,0.0),"no inherited observer alarm")
    old_handler=signal.signal(signal.SIGALRM,observer_alarm)
    signal.setitimer(signal.ITIMER_REAL,0.5)
    members=[];scanned=0;byte_count=0
    try:
        leader=process_stat(CHILD.pid)
        require(leader["start_ticks"]==HELD["start_ticks"]
                and leader["pgid"]==leader["sid"]==CHILD.pid,"held leader identity")
        entries=os.listdir("/proc")
        require(len(entries)<=65536,"procfs entry bound")
        for name in entries:
            if not name.isdecimal():continue
            try: row=process_stat(int(name))
            except FileNotFoundError:continue
            scanned+=1;byte_count+=row["stat_bytes"]
            require(byte_count<=8*MIB and time.monotonic()-before<0.5,"procfs complete scan bound")
            if row["pgid"]==CHILD.pid:
                require(row["sid"]==CHILD.pid,"original group/session identity")
                members.append(row)
        require(any(r["pid"]==CHILD.pid for r in members),"held leader remains visible")
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        signal.signal(signal.SIGALRM,old_handler)
    SCAN_COUNT+=1;SCAN_BYTES+=byte_count
    row={"at_seconds":time.monotonic()-START,"elapsed_seconds":time.monotonic()-before,
         "scanned_processes":scanned,"stat_bytes":byte_count,"members":members}
    OBSERVATIONS.append(row)
    require(len(OBSERVATIONS)<=4096,"group observation count")
    return members

def exited_without_reap():
    require(CHILD is not None and not REAPED,"live original child handle")
    event=os.waitid(os.P_PID,CHILD.pid,os.WEXITED|os.WNOHANG|os.WNOWAIT)
    if event is not None:
        require(event.si_pid==CHILD.pid,"waitid exact original child")
    return event

def signal_original_group(number):
    require(CHILD is not None and HELD is not None and not REAPED,"pre-reap signal only")
    leader=process_stat(CHILD.pid)
    require(leader["start_ticks"]==HELD["start_ticks"] and leader["pgid"]==CHILD.pid
            and leader["sid"]==CHILD.pid,"pre-signal original identity")
    os.killpg(CHILD.pid,number)

def reap_only_after_observed_empty():
    global REAPED
    require(exited_without_reap() is not None,"original leader has exited")
    for _ in range(2):
        members=group_snapshot()
        require(not [r for r in members if r["pid"]!=CHILD.pid],"no other observed original-group members")
    # No use of numeric PGID after this wait; the unreaped leader held it before.
    code=CHILD.wait(timeout=1)
    REAPED=True
    return code

def cleanup_original():
    result = {'leader_reaped': REAPED, 'original_group_observed_empty': False, 'unknown': False}
    if CHILD is None or REAPED:
        return result
    try:
        if HELD is None:
            os.kill(CHILD.pid, signal.SIGKILL)
            result.update(owned_pid_kill_attempted=True, unknown=True,
                          error='original group identity never captured; no numeric group signal')
            return result
        end = time.monotonic() + 8
        signal_original_group(signal.SIGTERM)
        term_at = time.monotonic()
        sent_kill = False
        while time.monotonic() < end:
            event = exited_without_reap()
            members = group_snapshot()
            others = [r for r in members if r['pid'] != CHILD.pid]
            if event is not None and not others:
                result.update(returncode=reap_only_after_observed_empty(),
                              leader_reaped=True, original_group_observed_empty=True)
                return result
            if not sent_kill and time.monotonic() - term_at >= 0.5:
                signal_original_group(signal.SIGKILL)
                sent_kill = True
            time.sleep(0.05)
        raise TimeoutError('original group cleanup did not close within eight seconds')
    except BaseException as error:
        result.update(unknown=True, error=type(error).__name__ + ': ' + str(error))
        return result

def run(label, argv, seconds, cwd=WORK / 'codex-rs'):
    global CHILD, HELD, REAPED, OBSERVATIONS, SCAN_COUNT, SCAN_BYTES
    monitor(force=True)
    require(CHILD is None or REAPED, 'one unreaped original child at a time')
    require(signal.getsignal(signal.SIGCHLD) in (signal.SIG_DFL, None), 'default wait ownership')
    CHILD = HELD = None
    REAPED = False
    OBSERVATIONS = []
    SCAN_COUNT = SCAN_BYTES = 0
    started = time.monotonic()
    absolute = min(DEADLINE - 15, started + seconds)
    require(absolute > started, 'command window already closed')
    intent = {'label': label, 'argv': [str(x) for x in argv], 'cwd': str(cwd),
              'absolute_deadline_relative_to_start': absolute - START,
              'timeout_seconds': seconds, 'start_new_session': True,
              'held_original_leader': True, 'automatic_retries': 0}
    save(label + '.intent.private.json', intent)
    failure = cleanup = None
    code = None
    with (ROOT / (label + '.stdout')).open('xb') as out, (ROOT / (label + '.stderr')).open('xb') as err:
        try:
            CHILD = subprocess.Popen([str(x) for x in argv], cwd=cwd, env=ENV,
                                     stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                     close_fds=True, start_new_session=True)
            HELD = process_stat(CHILD.pid)
            require(HELD['pgid'] == HELD['sid'] == CHILD.pid and HELD['ppid'] == os.getpid(),
                    'original direct child group identity')
            save(label + '.child.private.json', HELD)
            last_scan = 0.0
            while True:
                monitor()
                require(time.monotonic() < absolute, 'original command deadline')
                event = exited_without_reap()
                if event is not None:
                    members = group_snapshot()
                    require(not [r for r in members if r['pid'] != CHILD.pid],
                            'leader exited leaving original group members')
                    code = reap_only_after_observed_empty()
                    break
                if time.monotonic() - last_scan >= 5:
                    group_snapshot()
                    last_scan = time.monotonic()
                time.sleep(0.2)
        except BaseException as error:
            failure = {'type': type(error).__name__, 'error': str(error), 'traceback': traceback.format_exc()}
        finally:
            if CHILD is not None and not REAPED:
                cleanup = cleanup_original()
            out.flush()
            err.flush()
            os.fsync(out.fileno())
            os.fsync(err.fileno())
    receipt = dict(intent, returncode=code, child=HELD, reaped=REAPED,
                   elapsed_seconds=time.monotonic() - started,
                   failure=failure, cleanup=cleanup, group_observations=OBSERVATIONS,
                   scans=SCAN_COUNT, stat_bytes=SCAN_BYTES,
                   descendant_escape_isolation_qualified=False,
                   complete_original_group_closed=bool(REAPED and failure is None))
    for suffix in ('stdout', 'stderr'):
        path = ROOT / (label + '.' + suffix)
        receipt[suffix] = {'bytes': path.stat().st_size, 'sha256': sha(read(path, 32 * MIB))}
    save(label + '.receipt.private.json', receipt)
    CALLS.append(receipt)
    if failure is not None:
        raise RuntimeError(label + ' supervisor failed: ' + failure['error'])
    return code

def summary_matches(line, count, ignored):
    suffix = rf', {ignored} skipped' if ignored else r'(?:, 0 skipped)?'
    match = re.search(rf'^\s*Summary\s+\[[^\]\r\n]+\]\s+{count} tests? run:\s*{count} passed'
                      rf'(?: \((?P<slow>[0-9]+) slow\))?{suffix}\s*$', line)
    return match is not None and (match.group('slow') is None or int(match.group('slow')) <= count)

def collect_tests(label, inventory, returncode, previous_junit):
    path = WORK / 'codex-rs/target/nextest/local/junit.xml'
    state = path.lstat()
    data = read(path, 16 * MIB)
    identity = {'signature': signature(state), 'bytes': len(data), 'sha256': sha(data)}
    require(previous_junit is None or identity != previous_junit, 'JUnit was not refreshed')
    save(label + '.junit.xml', data)
    tree = ET.fromstring(data)
    cases = list(tree.iter('testcase'))
    expected = sorted((r['binary_id'], r['name']) for r in inventory['cases'])
    actual = sorted((c.attrib['classname'], c.attrib['name']) for c in cases)
    forbidden = {'failure', 'error', 'skipped', 'rerunFailure', 'rerunError', 'flakyFailure', 'flakyError'}
    failed = [{'binary_id': c.attrib.get('classname'), 'name': c.attrib.get('name'),
               'kinds': [n.tag for n in c.iter() if n.tag in forbidden]}
              for c in cases if any(n.tag in forbidden for n in c.iter())]
    logs = read(ROOT / (label + '.stdout'), 32 * MIB).decode(errors='replace') + '\n' + read(ROOT / (label + '.stderr'), 32 * MIB).decode(errors='replace')
    logs = re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]', '', logs)
    passes = [l for l in logs.splitlines() if re.search(r'^\s*PASS\s+\[', l)]
    summaries = [l for l in logs.splitlines() if 'Summary' in l and re.search(r'\btests? run:', l)]
    complete = actual == expected and len(set(actual)) == len(actual)
    accepted = (returncode == 0 and complete and not failed and tree.attrib.get('tests') == str(len(actual))
                and all(tree.attrib.get(k) == '0' for k in ('errors', 'failures', 'skipped'))
                and len(passes) == len(actual) and any(summary_matches(l, len(actual), inventory.get('summary_skipped_count', len(inventory['ignored_by_nextest']))) for l in summaries))
    result = {'label': label, 'accepted': accepted, 'command_exit': returncode,
              'complete_listing_accounted': complete, 'junit_case_count': len(actual),
              'passed_case_count': len(actual) - len(failed), 'failures': failed,
              'actual_case_identities': actual, 'ignored_by_nextest': inventory['ignored_by_nextest'],
              'parent_helper_executions_not_inferred_from_ignored_flag': True,
              'explicit_filtered_cases': inventory.get('excluded_by_expression', []),
              'summary_lines': summaries, 'log_PASS_lines': len(passes), 'junit': identity,
              'retry_option': 0}
    TEST_RESULTS.append(result)
    save(label + '.verification.private.json', result)
    save('ACTUAL_TEST_RESULTS_' + label + '.private.json', TEST_RESULTS)
    return result

def previous_junit_identity():
    path = WORK / 'codex-rs/target/nextest/local/junit.xml'
    if not path.exists():
        return None
    b = read(path, 16 * MIB)
    return {'signature': signature(path.lstat()), 'bytes': len(b), 'sha256': sha(b)}

def physical_listing(plan):
    raw = read(ROOT / 'list_physical.stdout', 32 * MIB)
    data = json.loads(raw)
    binary_id = plan['physical_binary_id']
    require(set(data['rust-suites']) == {binary_id}, 'only full physical integration target')
    suite = data['rust-suites'][binary_id]
    require(suite['binary-id'] == binary_id and suite['kind'] == 'test'
            and suite['status'] == 'listed', 'actual physical target kind')
    path = Path(suite['binary-path'])
    require(path.resolve(strict=True).is_relative_to(TARGET.resolve(strict=True)), 'physical product in owned target')
    product = pin_file(path, 2 * GIB)
    cases = []
    ignored = []
    for name, row in suite['testcases'].items():
        item = {'binary_id': binary_id, 'name': name}
        require(type(row['ignored']) is bool and row['filter-match']['status'] == 'matches',
                'physical target has no expression filtering')
        (ignored if row['ignored'] else cases).append(item)
    require(sorted(row['name'] for row in cases) == plan['required_physical_tests']
            and len(cases) == 1 and not ignored and data['test-count'] == 1,
            'entire original physical integration target exact identity')
    value = {'cases': cases, 'ignored_by_nextest': ignored, 'excluded_by_expression': [],
             'summary_skipped_count': 0, 'products': [product],
             'listing_sha256': sha(raw), 'listing_bytes': len(raw), 'not_test_execution': True}
    save('list_physical.inventory.private.json', value)
    return value

def selected_neuron_listing(plan):
    raw = read(ROOT / 'list_neuron.stdout', 32 * MIB)
    data = json.loads(raw)
    binary_id = 'codex-hepta-neuron'
    require(set(data['rust-suites']) == {binary_id}, 'only current Neuron lib selected')
    suite = data['rust-suites'][binary_id]
    require(suite['binary-id'] == binary_id and suite['kind'] == 'lib'
            and suite['status'] == 'listed', 'actual Neuron lib kind')
    path = Path(suite['binary-path'])
    require(path.resolve(strict=True).is_relative_to(TARGET.resolve(strict=True)), 'own target product')
    cases, ignored, excluded = [], [], []
    for name, row in suite['testcases'].items():
        item = {'binary_id': binary_id, 'name': name}
        require(type(row['ignored']) is bool, 'original ignored flag')
        if row['ignored']:
            ignored.append(item)
        elif row['filter-match']['status'] == 'matches':
            cases.append(item)
        else:
            require(row['filter-match']['status'] == 'mismatch', 'known filter status')
            excluded.append(item)
    require(sorted(row['name'] for row in cases) == sorted(plan['required_neuron_tests'])
            and len(cases) == 4, 'exact four planned owner-boundary cases')
    require(data['test-count'] == len(cases) + len(ignored) + len(excluded), 'complete actual listing accounted')
    value = {'cases': sorted(cases, key=lambda row: row['name']), 'ignored_by_nextest': ignored,
             'excluded_by_expression': excluded, 'summary_skipped_count': len(ignored) + len(excluded),
             'products': [pin_file(path, 2 * GIB)], 'listing_sha256': sha(raw),
             'listing_bytes': len(raw), 'not_test_execution': True}
    save('list_neuron.inventory.private.json', value)
    return value

def build_artifact_bindings():
    raw = read(ROOT / 'build_codex.stdout', 32 * MIB)
    records = [json.loads(line) for line in raw.decode().splitlines() if line]
    require(records and records[-1].get('reason') == 'build-finished'
            and records[-1].get('success') is True, 'complete Cargo build success record')
    expected = {
        'codex_hepta_infer_worker_host': ('hepta-infer-worker-host/src/lib.rs', 'lib', 'gaussian-pairwise-worker'),
        'codex_hepta_neuron': ('hepta-neuron/src/lib.rs', 'lib', 'hia-native'),
        'codex': ('cli/src/main.rs', 'bin', None),
    }
    accepted = []
    for name, (relative, kind, feature) in expected.items():
        rows = [r for r in records if r.get('reason') == 'compiler-artifact'
                and r['target']['name'] == name and kind in r['target']['kind']
                and Path(r['target']['src_path']) == WORK / 'codex-rs' / relative]
        require(len(rows) == 1, 'one actual source-bound Cargo artifact for ' + name)
        row = rows[0]
        require(not row['profile']['test'], 'production library or binary build')
        if feature is not None:
            require(feature in row['features'], 'required feature actually enabled for ' + name)
        else:
            require(Path(row['executable']) == TARGET / 'debug/codex', 'actual new Codex product path')
        accepted.append(row)
    save('BUILD_FEATURE_ARTIFACT_BINDINGS.private.json', accepted)
    return accepted

def execute(label):
    row = PLAN['commands'][label]
    replacements = {'@EVIDENCE@': str(ROOT), '@SOURCE@': str(WORK),
                    '@COMPILER@': str(COMPILER), '@NATIVE@': str(NATIVE)}
    argv = []
    for value in row['argv']:
        for old, new in replacements.items():
            value = value.replace(old, new)
        argv.append(value)
    return run(label, argv, row['timeout_seconds'])


def main():
    global NATIVE_PINS
    require(sys.platform == 'linux' and len(os.sched_getaffinity(0)) >= 2, 'Linux two-CPU availability')
    os.sched_setaffinity(0, set(sorted(os.sched_getaffinity(0))[:2]))
    require(os.environ.get('GITHUB_RUN_ATTEMPT') == '1', 'one first-attempt CI identity')
    require(os.environ['CARGO_NET_OFFLINE'] == 'true', 'offline qualification phase')
    require(sha(read(PACKAGE / 'SOURCE_CAPSULE.json', 4 * MIB)) == PLAN['source_capsule_sha256'], 'exact capsule')
    require(not ROOT.exists() and not NATIVE.exists(), 'new evidence and native output')
    ROOT.mkdir(mode=0o700)
    save('INTENT.json', {'protocol_sha256': sha(read(PACKAGE / 'PROTOCOL.json', MIB)),
         'runner_sha256': sha(read(Path(__file__), MIB)), 'commit': os.environ['GITHUB_SHA'],
         'run_id': os.environ['GITHUB_RUN_ID'], 'attempt': os.environ['GITHUB_RUN_ATTEMPT'],
         'scope': 'new GitHub 4+1; not a remote h retry', 'source': PLAN['fixed_source_commit']})
    source_check('PRE')
    for label, required in (('rustc_version', 'rustc 1.96.0'), ('cargo_version', 'cargo 1.96.0'),
                            ('just_version', 'just 1.58.0'), ('nextest_version', 'cargo-nextest 0.9.143')):
        require(execute(label) == 0, 'tool identity command')
        require(required in read(ROOT / (label + '.stdout'), MIB).decode(), 'pinned release identity')
    require(execute('build_hia') == 0, 'complete original HIA native build')
    report = guard.strict_json(read(NATIVE / 'build.json', 32 * MIB))
    require(report['status'] == 'built' and report['build_mode'] == 'native-selfhost'
            and report['compiler_fixed_point'] is True
            and report['compiler_sha256'] == PLAN['tools']['HIA_bootstrap_sha256']
            and len(report['modules']) == 192
            and len(report['bootstrap_generations']) == 3
            and all(r['produced_sha256'] == PLAN['tools']['HIA_bootstrap_sha256']
                    for r in report['bootstrap_generations']),
            'original lock, complete modules and actual B1/B2/B3')
    save('HIA_BUILD.json', read(NATIVE / 'build.json', 32 * MIB))
    NATIVE_PINS = native_inventory()
    save('NATIVE_OUTPUTS.json', NATIVE_PINS)
    require(guard.git(COMPILER, 'rev-parse', 'HEAD').decode().strip() == PLAN['tools']['compiler_revision']
            and not guard.git(COMPILER, 'status', '--porcelain', '--untracked-files=normal'), 'compiler source unchanged')
    for label in ('metadata', 'fmt_check', 'clippy', 'build_codex'):
        require(execute(label) == 0, label + ' failed')
        source_check(label)
    build_artifact_bindings()
    codex = pin_file(TARGET / 'debug/codex', 2 * GIB)
    require(os.access(codex['path'], os.X_OK), 'same-source executable Codex')
    ENV['HEPTA_COGNITIVE_TEST_CODEX_EXE'] = codex['path']
    save('CODEX_PRODUCT.json', codex)
    listings = {}
    for label, parser in (('list_neuron', selected_neuron_listing), ('list_physical', physical_listing)):
        require(execute(label) == 0, label + ' failed')
        listings[label] = parser(PLAN)
        verify_products([codex])
        source_check(label)
    products = [codex] + listings['list_neuron']['products'] + listings['list_physical']['products']
    save('PRODUCTS_BEFORE_TESTS.json', products)
    for label, listing in (('neuron_tests', 'list_neuron'), ('physical_tests', 'list_physical')):
        verify_products(products)
        previous = previous_junit_identity()
        code = execute(label)
        result = collect_tests(label, listings[listing], code, previous)
        require(result['accepted'], label + ' exact case/JUnit/log failure')
        verify_products(products)
        source_check(label)
    source_check('FINAL')
    verify_products(products)
    monitor(force=True)
    save('CALLS.json', CALLS)
    save('RESULT.json', {'schema': 'hepta.current120.github-result.v1', 'status': 'passed',
         'test_cases_passed': 5, 'neuron_passed': 4, 'physical_passed': 1,
         'tests': TEST_RESULTS, 'full_source_unchanged': True, 'products_unchanged': True,
         'old_2395_reexecuted': False, 'remote_UNKNOWN_changed': False,
         'elapsed_before_publication_seconds': time.monotonic() - START,
         'acceptance_requires_outer_upload_success_and_no_FAILURE': True})
    wall()


if __name__ == '__main__':
    try:
        main()
    except BaseException as error:
        ROOT.mkdir(mode=0o700, exist_ok=True)
        cleanup = cleanup_original() if CHILD is not None and not REAPED else None
        if not (ROOT / 'CALLS.json').exists():
            save('CALLS.json', CALLS)
        save('FAILURE.json', {'status': 'failed', 'type': type(error).__name__, 'error': str(error),
             'traceback': traceback.format_exc(), 'cleanup': cleanup,
             'tests_observed_before_failure': TEST_RESULTS, 'elapsed_seconds': time.monotonic() - START})
        raise
