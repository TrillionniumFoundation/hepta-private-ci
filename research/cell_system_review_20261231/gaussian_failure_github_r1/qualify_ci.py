"""Fixed promoted-main Gaussian owner failure49 gate; original held-leader supervision retained."""
import hashlib
import difflib
import zipfile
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

WORK = Path(os.environ['GAUSSIAN_OWNER_BASE']).resolve(strict=True)
ROOT = Path(os.environ['GAUSSIAN_OWNER_EVIDENCE']).resolve(strict=True) / 'gate'
TARGET = Path(os.environ['CARGO_TARGET_DIR']).resolve(strict=True)
HOME_CACHE = Path(os.environ['CARGO_HOME']).resolve(strict=True)
COMPILER = Path(os.environ['GAUSSIAN_OWNER_COMPILER']).resolve(strict=True)
NATIVE = Path(os.environ['CODEX_HIA_NATIVE_LIB_DIR'])
RESOURCE = Path(os.environ['GAUSSIAN_OWNER_RESOURCE_ROOT']).resolve(strict=True)
NATIVE_HOME = RESOURCE / 'native-builds'
BAZEL_CACHE = RESOURCE / 'bazel-cache'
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
FORMAL_REPORTS = []
MUTABLE_TEXT = {}
BASE_MUTABLE_TEXT = {}
FORMATTED_STATES = []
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
    tree_budget(NATIVE_HOME, 4 * GIB)
    tree_budget(BAZEL_CACHE, 4 * GIB)
    tree_budget(RESOURCE / 'tools', 512 * MIB)
    tree_budget(RESOURCE / 'dotslash-cache', 256 * MIB)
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

def compiler_check(label):
    expected = guard.strict_json(read(ROOT.parent / 'COMPILER_SOURCE_BASELINE.json', 64 * MIB))
    require(guard.git(COMPILER, 'rev-parse', 'HEAD').decode().strip() ==
            PLAN['tools']['compiler_revision'], 'fixed official compiler revision')
    rows = guard.inventory(COMPILER, {row['path']: row for row in expected})
    require(rows == expected and not guard.git(COMPILER, 'status', '--porcelain',
            '--untracked-files=normal'), 'complete clean official compiler bytes')
    save(label + '.compiler.json', {'files': len(rows),
         'sha256': sha(json.dumps(rows, sort_keys=True).encode()),
         'complete_bytes_checked': True})


def capture_source_mutation(label):
    global EXPECTED, MUTABLE_TEXT
    capsule = guard.strict_json(read(PACKAGE / 'SOURCE_CAPSULE.json', 4 * MIB))
    overlay = {row['path'] for row in capsule['files']}
    allowed = overlay | {'MODULE.bazel.lock'}
    prior = {row['path']: row for row in EXPECTED}
    flexible = {path: ({'mode': row['mode']} if path in allowed else row)
                for path, row in prior.items()}
    rows = guard.inventory(WORK, flexible)
    after = {row['path']: row for row in rows}
    changed = [path for path in sorted(prior) if prior[path] != after[path]]
    require(set(changed) <= allowed, 'fmt/fix/lock update escaped the frozen source scope')
    deltas, patch = [], []
    next_text = {}
    for path in sorted(allowed):
        raw = read(WORK / path, 8 * MIB)
        require(path in MUTABLE_TEXT and path in BASE_MUTABLE_TEXT, 'original mutation preimage')
        next_text[path] = raw
        if path in changed:
            before = MUTABLE_TEXT[path]
            deltas.append({'path': path, 'before': prior[path], 'after': after[path]})
            patch.extend(difflib.unified_diff(before.decode().splitlines(True),
                raw.decode().splitlines(True), fromfile='a/' + path, tofile='b/' + path))
    diff = ''.join(patch).encode()
    require(len(diff) <= 8 * MIB, 'bounded complete original source diff')
    files = []
    selected = overlay | ({'MODULE.bazel.lock'} if next_text['MODULE.bazel.lock'] !=
                          BASE_MUTABLE_TEXT['MODULE.bazel.lock'] else set())
    for path in sorted(selected):
        files.append({**after[path], 'content': next_text[path].decode()})
    state = {'schema': 'hepta.gaussian.owner.formatted-source.v1', 'stage': label,
             'fixed_source_commit': PLAN['fixed_source_commit'],
             'input_capsule_sha256': PLAN['source_capsule_sha256'],
             'files': files, 'original_43_before_files': capsule['before_files'],
             'module_lock_original': BASE_MUTABLE_TEXT['MODULE.bazel.lock'].decode(),
             'changed_paths_this_phase': deltas}
    encoded = (json.dumps(state, sort_keys=True, indent=2) + '\n').encode()
    require(len(encoded) <= 8 * MIB, 'bounded complete formatted capsule')
    save(label + '.source.patch', diff)
    save(label + '.source-capsule.json', encoded)
    save(label + '.complete-source.json', rows)
    report = {'label': label, 'changed_paths': deltas,
              'final_overlay_paths': sorted(selected), 'source_file_count': len(rows),
              'capsule_sha256': sha(encoded), 'capsule_bytes': len(encoded),
              'patch_sha256': sha(diff), 'patch_bytes': len(diff)}
    save(label + '.mutation.json', report)
    EXPECTED, MUTABLE_TEXT = rows, next_text
    FORMATTED_STATES.append(report)
    monitor(force=True)
    return changed


def hia_source_binding():
    rows = [row for row in EXPECTED if row['path'].startswith('hia/')]
    require(rows, 'complete tracked HIA source namespace')
    return {'files': len(rows), 'sha256': sha(json.dumps(rows, sort_keys=True).encode())}


def accept_formal_build(label):
    global NATIVE_PINS
    report_raw = read(NATIVE / 'build.json', 32 * MIB)
    report = guard.strict_json(report_raw)
    lock_raw = read(WORK / 'hia/toolchain.json', MIB)
    lock = guard.strict_json(lock_raw)
    require(report['status'] == 'built' and report['build_mode'] == 'native-selfhost'
            and report['compiler_fixed_point'] is True
            and report['compiler_sha256'] == PLAN['tools']['HIA_bootstrap_sha256']
            and len(report['bootstrap_generations']) == 3
            and all(r['produced_sha256'] == PLAN['tools']['HIA_bootstrap_sha256']
                    for r in report['bootstrap_generations']), 'actual original B1/B2/B3 fixed point')
    require(len(lock['modules']) == 193 and len(set(lock['modules'])) == 193
            and set(report['modules']) == set(lock['modules'])
            and set(report['platform_components']) == {'fd_transfer', 'fd_sync'}
            and report['toolchain'] == lock and report['toolchain_lock_sha256'] == sha(lock_raw),
            'complete original 193 + 2 lock/report binding')
    require(report['gaussian_pairwise_allocator_profile'] == 'libc-calloc-free-v1',
            'explicit original owned allocator profile')
    archives = {}
    for name in ('gaussian_pairwise_frame', 'gaussian_pairwise_forecast'):
        row = report['modules'][name]
        abi = row['codex_link_abi']
        require(row['allocator_profile'] == 'libc-calloc-free-v1'
                and row['source_sha256'] == sha(read(WORK / ('hia/' + name + '.hepta'), MIB))
                and abi['symbol'] == 'codex_hia_' + name
                and abi['archive'] == 'libcodex_hia_' + name + '.a'
                and abi['archive_member'] == 'hia.o'
                and abi['defined_symbols'] == ['codex_hia_' + name]
                and sorted(abi['undefined_symbols']) == ['calloc', 'free'],
                'exact original Gaussian module ABI/import closure')
        path = NATIVE / abi['archive']
        pinned = pin_file(path, 16 * MIB)
        require(pinned['bytes'] == abi['archive_bytes'] and
                pinned['sha256'] == abi['archive_sha256'], 'original admitted archive bytes')
        archives[name] = pinned
    save(label + '.build.json', report_raw)
    NATIVE_PINS = native_inventory()
    save(label + '.native-inventory.json', NATIVE_PINS)
    result = {'label': label, 'report_sha256': sha(report_raw),
              'source_binding': hia_source_binding(), 'native_directory': str(NATIVE),
              'module_count': 193, 'platform_count': 2, 'archives': archives}
    save(label + '.formal-binding.json', result)
    FORMAL_REPORTS.append(result)
    source_check(label)
    compiler_check(label)
    return result


def selected_listing():
    raw = read(ROOT / 'list_selected.stdout', 32 * MIB)
    data = guard.strict_json(raw)
    expected = {(row['binary_id'], row['name']) for row in PLAN['required_tests']}
    require(len(expected) == 34, '34 distinct required package/test identities')
    packages = {row[0] for row in expected}
    require(set(data['rust-suites']) == packages, 'exact two library suites')
    cases, ignored, excluded, products = [], [], [], []
    for binary_id in sorted(packages):
        suite = data['rust-suites'][binary_id]
        require(suite['binary-id'] == binary_id and suite['kind'] == 'lib'
                and suite['status'] == 'listed', 'actual selected library target')
        path = Path(suite['binary-path'])
        require(path.resolve(strict=True).is_relative_to(TARGET), 'test product in own target')
        products.append(pin_file(path, 2 * GIB))
        for name, row in suite['testcases'].items():
            item = {'binary_id': binary_id, 'name': name}
            require(type(row['ignored']) is bool, 'original ignored flag')
            match = row['filter-match']['status']
            require(match in ('matches', 'mismatch'), 'explicit filter outcome')
            if row['ignored']:
                ignored.append(item)
            elif match == 'matches':
                cases.append(item)
            else:
                excluded.append(item)
    actual = {(row['binary_id'], row['name']) for row in cases}
    require(actual == expected and len(cases) == 34, 'every exact required test discovered')
    require(data['test-count'] == len(cases) + len(ignored) + len(excluded),
            'complete unfiltered library inventory separately accounted')
    value = {'cases': sorted(cases, key=lambda r: (r['binary_id'], r['name'])),
             'ignored_by_nextest': ignored, 'excluded_by_expression': excluded,
             'summary_skipped_count': len(ignored) + len(excluded),
             'complete_inventory_count': data['test-count'], 'selected_count': 34,
             'products': products, 'listing_sha256': sha(raw),
             'listing_bytes': len(raw), 'not_test_execution': True}
    save('list_selected.inventory.private.json', value)
    return value


def bind_worker_artifacts():
    raw = read(ROOT / 'build_worker.stdout', 32 * MIB)
    records = [guard.strict_json(line.encode()) for line in raw.decode().splitlines() if line]
    require(records and records[-1].get('reason') == 'build-finished'
            and records[-1].get('success') is True, 'original Cargo completion')
    expected = {
        'codex_hepta_infer_worker_host': ('hepta-infer-worker-host/src/lib.rs', 'lib', 'gaussian-pairwise-worker'),
        'codex_hepta_neuron': ('hepta-neuron/src/lib.rs', 'lib', 'gaussian-pairwise-native'),
        'hepta-infer-worker': ('hepta-infer-worker-host/src/bin/hepta-infer-worker.rs', 'bin', 'gaussian-pairwise-worker'),
    }
    accepted = []
    for name, (relative, kind, feature) in expected.items():
        rows = [r for r in records if r.get('reason') == 'compiler-artifact'
                and r['target']['name'] == name and kind in r['target']['kind']
                and Path(r['target']['src_path']) == WORK / 'codex-rs' / relative]
        require(len(rows) == 1, 'one same-source product for ' + name)
        row = rows[0]
        require(not row['profile']['test'] and feature in row['features'], 'actual production feature')
        if kind == 'bin':
            require(Path(row['executable']) == TARGET / 'debug/hepta-infer-worker',
                    'ordinary final-bin product path')
        accepted.append(row)
    worker = pin_file(TARGET / 'debug/hepta-infer-worker', 512 * MIB)
    require(os.access(worker['path'], os.X_OK), 'executable ordinary compiler output')
    save('BUILD_FEATURE_ARTIFACT_BINDINGS.private.json', accepted)
    save('WORKER_PRODUCT.json', worker)
    return worker


def verify_tools():
    rows = guard.strict_json(read(ROOT.parent / 'ADDITIONAL_TOOL_BINDINGS.json', MIB))
    paths = guard.strict_json(read(ROOT.parent / 'TOOL_PATH_BINDINGS.json', MIB))['tools']
    for row in [*rows, *paths]:
        path = Path(row['resolved_path'])
        require(path.is_file() and path.stat().st_size == row['bytes']
                and file_digest(path) == row['sha256'], 'frozen actual tool changed')


def custody_products(worker, fault):
    inputs = {}
    for record in FORMAL_REPORTS:
        rows = guard.strict_json(read(ROOT / (record['label'] + '.native-inventory.json'), 64 * MIB))
        for row in rows:
            path = Path(row['path'])
            require(path.is_relative_to(NATIVE_HOME), 'formal output namespace')
            name = 'native/' + path.relative_to(NATIVE_HOME).as_posix()
            require(name not in inputs, 'unique complete formal product')
            inputs[name] = row
    inputs['worker/hepta-infer-worker'] = worker
    inputs['fault/gaussian_calloc_null.so'] = fault
    output = ROOT / 'CLOSED_PRODUCTS.zip'
    require(not output.exists(), 'create-only product custody')
    with zipfile.ZipFile(output, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for name, row in sorted(inputs.items()):
            monitor()
            path = Path(row['path'])
            require(pin_file(path, 2 * GIB) == row, 'original product before custody')
            digest = hashlib.sha256()
            total = 0
            with path.open('rb') as source, archive.open(name, 'w', force_zip64=True) as target:
                for chunk in iter(lambda: source.read(MIB), b''):
                    digest.update(chunk)
                    total += len(chunk)
                    target.write(chunk)
                    wall()
                    require(output.stat().st_size <= 256 * MIB, 'closed product archive cap')
            require(total == row['bytes'] and digest.hexdigest() == row['sha256']
                    and pin_file(path, 2 * GIB) == row, 'complete original custody bytes')
        manifest = (json.dumps({'schema': 'hepta.gaussian.owner.closed-products.v1',
                    'members': inputs, 'test_binary_full_bytes_included': False},
                    sort_keys=True, indent=2) + '\n').encode()
        require(len(manifest) <= 8 * MIB, 'closed product manifest cap')
        archive.writestr('MANIFEST.json', manifest)
    require(output.stat().st_size <= 256 * MIB, 'complete product archive cap')
    with output.open('rb') as stream:
        os.fsync(stream.fileno())
    with zipfile.ZipFile(output) as archive:
        require(len(archive.infolist()) == len(inputs) + 1, 'complete unique member count')
        for name, row in inputs.items():
            h, total = hashlib.sha256(), 0
            with archive.open(name) as stream:
                for chunk in iter(lambda: stream.read(MIB), b''):
                    h.update(chunk)
                    total += len(chunk)
                    wall()
            require(total == row['bytes'] and h.hexdigest() == row['sha256'],
                    'closed product complete readback/CRC')
        require(archive.read('MANIFEST.json') == manifest, 'manifest exact readback')
    result = pin_file(output, 256 * MIB)
    save('CLOSED_PRODUCTS.json', {'archive': result, 'payload_members': len(inputs),
         'member_count': len(inputs) + 1, 'all_members_readback_and_crc': True,
         'test_ELF_bytes_retained': False, 'test_ELF_identity_in_listing': True})
    monitor(force=True)
    return result


def execute(label):
    row = PLAN['commands'][label]
    replacements = {'@EVIDENCE@': str(ROOT), '@SOURCE@': str(WORK),
                    '@COMPILER@': str(COMPILER), '@NATIVE@': str(NATIVE)}
    argv = []
    for value in row['argv']:
        for old, new in replacements.items():
            value = value.replace(old, new)
        argv.append(value)
    cwd = WORK if label in ('bazel_lock_update', 'bazel_lock_check', 'registration_tests') else WORK / 'codex-rs'
    try:
        return run(label, argv, row['timeout_seconds'], cwd=cwd)
    finally:
        # A failed official build still leaves its original structured report.
        # Copy it without claiming that its unfinished outputs were admitted.
        if label in ('build_hia_initial', 'build_hia_final'):
            report_path = NATIVE / 'build.json'
            if report_path.is_file():
                save(label + '.produced-build-report.original.json', read(report_path, 32 * MIB))


def run_mutation(label):
    code = execute(label)
    changed = capture_source_mutation(label)
    require(code == 0, label + ' failed; original partial source delta retained')
    return changed


def main():
    global NATIVE, NATIVE_PINS, MUTABLE_TEXT, BASE_MUTABLE_TEXT
    require(sys.platform == 'linux' and len(os.sched_getaffinity(0)) >= 2, 'Linux two-CPU availability')
    os.sched_setaffinity(0, set(sorted(os.sched_getaffinity(0))[:2]))
    require(os.environ.get('GITHUB_RUN_ATTEMPT') == '1', 'one first-attempt CI identity')
    require(os.environ['CARGO_NET_OFFLINE'] == 'true', 'offline Cargo qualification phase')
    require(os.environ.get('EXPECTED_CONTROL_SHA') == os.environ['GITHUB_SHA']
            and os.environ.get('QUALIFICATION_KEY') == PLAN['qualification_key'],
            'explicit original control identity')
    require(sha(read(PACKAGE / 'SOURCE_CAPSULE.json', 4 * MIB)) == PLAN['source_capsule_sha256'],
            'exact current production plus failure49 source capsule')
    require(not ROOT.exists() and not NATIVE.exists(), 'create-only evidence and native output')
    ROOT.mkdir(mode=0o700)
    save('INTENT.json', {'protocol_sha256': sha(read(PACKAGE / 'PROTOCOL.json', MIB)),
         'runner_sha256': sha(read(Path(__file__), MIB)), 'commit': os.environ['GITHUB_SHA'],
         'run_id': os.environ['GITHUB_RUN_ID'], 'attempt': os.environ['GITHUB_RUN_ATTEMPT'],
         'qualification_key': PLAN['qualification_key'],
         'scope': 'new fixed-production Gaussian owner failure49 / required-34 CI; not a prior run retry',
         'source': PLAN['fixed_source_commit']})
    capsule = guard.strict_json(read(PACKAGE / 'SOURCE_CAPSULE.json', 4 * MIB))
    allowed = {row['path'] for row in capsule['files']} | {'MODULE.bazel.lock'}
    MUTABLE_TEXT = {path: read(WORK / path, 8 * MIB) for path in allowed}
    BASE_MUTABLE_TEXT = dict(MUTABLE_TEXT)
    source_check('PRE')
    compiler_check('PRE')
    verify_tools()
    for label, required in (('rustc_version', 'rustc 1.96.0'), ('cargo_version', 'cargo 1.96.0'),
                            ('just_version', 'just 1.58.0'), ('nextest_version', 'cargo-nextest 0.9.143'),
                            ('bazel_version', 'bazel 9.2.0')):
        require(execute(label) == 0, 'tool identity command')
        require(required in read(ROOT / (label + '.stdout'), MIB).decode(), 'pinned release identity')
    run_mutation('fmt_initial')
    run_mutation('bazel_lock_update')
    require(execute('bazel_lock_check') == 0, 'original required Bazel lock check')
    source_check('LOCK_CHECKED')
    initial_hia = hia_source_binding()
    require(execute('build_hia_initial') == 0, 'initial original formal HIA build')
    formal = accept_formal_build('build_hia_initial')
    require(execute('metadata') == 0, 'full locked offline metadata')
    source_check('METADATA')
    run_mutation('scoped_fix')
    run_mutation('fmt_final')
    require(execute('fmt_check') == 0, 'original final format check')
    source_check('FORMATTED')
    if hia_source_binding() != initial_hia:
        NATIVE = NATIVE_HOME / 'final'
        require(not NATIVE.exists(), 'new final HIA identity')
        NATIVE_PINS = None
        ENV['CODEX_HIA_NATIVE_LIB_DIR'] = str(NATIVE)
        require(execute('build_hia_final') == 0, 'new formatted-source formal HIA build')
        formal = accept_formal_build('build_hia_final')
    else:
        require(formal['source_binding'] == hia_source_binding(), 'unchanged formal HIA binding')
        save('FINAL_FORMAL_REUSE.json', {'same_current_hia_bytes': True,
             'formal_report_sha256': formal['report_sha256'],
             'not_prior_CI_or_remote_qualification': True})
    require(execute('scoped_clippy') == 0, 'original strict scoped Clippy')
    source_check('CLIPPY')
    require(execute('registration_tests') == 0, 'original four registration tests')
    registration_logs = (read(ROOT / 'registration_tests.stdout', 32 * MIB) +
                         read(ROOT / 'registration_tests.stderr', 32 * MIB)).decode(errors='replace')
    require(re.search(r'Ran 4 tests in', registration_logs) is not None
            and 'OK' in registration_logs.splitlines(), 'all four registration tests actually executed')
    source_check('REGISTRATION')
    require(execute('build_worker') == 0, 'ordinary same-source final-bin build')
    worker = bind_worker_artifacts()
    source_check('WORKER_BUILD')
    fixture_source = read(WORK / 'codex-rs/hepta-infer-worker-host/tests/fixtures/gaussian_calloc_null.c', MIB)
    require(len(fixture_source) == 664 and guard.blob(fixture_source) ==
            '3c96a908fb13982edf67b75c7c90e7d4a232c84c', 'exact original test-only allocator fixture')
    require(execute('build_fault_fixture') == 0, 'original private fault fixture compilation')
    fault = pin_file(ROOT / 'gaussian_calloc_null.so', MIB)
    frame_archive = formal['archives']['gaussian_pairwise_frame']
    ENV.update(HEPTA_TEST_GAUSSIAN_WORKER_EXE=worker['path'],
               HEPTA_TEST_GAUSSIAN_WORKER_SHA256=worker['sha256'],
               HEPTA_TEST_GAUSSIAN_ARCHIVE_SHA256=frame_archive['sha256'],
               HEPTA_TEST_GAUSSIAN_FAULT_SO=fault['path'],
               HEPTA_TEST_GAUSSIAN_FAULT_SHA256=fault['sha256'])
    save('TEST_PRODUCT_ENVIRONMENT.private.json', {key: value for key, value in ENV.items()
         if key.startswith('HEPTA_TEST_GAUSSIAN_') or key == 'CODEX_HIA_NATIVE_LIB_DIR'})
    require(execute('list_selected') == 0, 'original complete selected listing')
    inventory = selected_listing()
    products = [worker, fault, frame_archive, *inventory['products']]
    verify_products(products)
    source_check('LISTING')
    save('PRODUCTS_BEFORE_TESTS.json', products)
    # Preserve all completed production/native products before the first Rust
    # test can fail; a failed test never erases its exact executable evidence.
    archive = custody_products(worker, fault)
    verify_products(products)
    source_check('BEFORE_TEST_CUSTODY')
    compiler_check('BEFORE_TEST_CUSTODY')
    verify_tools()
    previous = previous_junit_identity()
    code = execute('selected_tests')
    result = collect_tests('selected_tests', inventory, code, previous)
    require(result['accepted'], 'exact selected tests/JUnit/log acceptance')
    verify_products(products)
    source_check('FINAL')
    compiler_check('FINAL')
    verify_tools()
    require(pin_file(Path(archive['path']), 256 * MIB) == archive,
            'original pre-test closed product archive unchanged')
    verify_products(products)
    source_check('CUSTODY')
    compiler_check('CUSTODY')
    verify_tools()
    monitor(force=True)
    save('CALLS.json', CALLS)
    save('RESULT.json', {'schema': 'hepta.gaussian.owner.github-result.v1', 'status': 'passed',
         'fixed_source_commit': PLAN['fixed_source_commit'], 'initial_overlay_count': 49,
         'required_selected_tests': 34, 'actual_selected_passes': result['passed_case_count'],
         'actual_complete_library_inventory': inventory['complete_inventory_count'],
         'registration_tests': 4, 'formal_builds': FORMAL_REPORTS,
         'formatted_states': FORMATTED_STATES, 'tests': TEST_RESULTS,
         'products_archive': archive, 'final_source_and_products_unchanged': True,
         'test_binary_full_bytes_archived': False,
         'product_limits': PLAN['unchanged_product_limits'],
         'all_native_call_counts_not_inferred_from_test_count': True,
         'old_CI_or_remote_result_reused': False, 'main_modified': False,
         'elapsed_before_publication_seconds': time.monotonic() - START,
         'acceptance_requires_outer_upload_success_and_no_FAILURE': True})
    monitor(force=True)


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
             'tests_observed_before_failure': TEST_RESULTS, 'formatted_states': FORMATTED_STATES,
             'formal_builds': FORMAL_REPORTS,
             'complete_products_archive_available': (ROOT / 'CLOSED_PRODUCTS.json').is_file(),
             'unfinished_build_bytes_not_claimed_admitted': True,
             'elapsed_seconds': time.monotonic() - START})
        raise
