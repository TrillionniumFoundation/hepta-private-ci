"""Independent selected-input lifecycle gate: nineteen inputs and thirty-seven exact tests."""
import hashlib
import base64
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
import graph_bindings
import v8_bindings

WORK = Path(os.environ['SELECTED_LIFECYCLE_BASE']).resolve(strict=True)
ROOT = Path(os.environ['SELECTED_LIFECYCLE_EVIDENCE']).resolve(strict=True) / 'gate'
TARGET = Path(os.environ['CARGO_TARGET_DIR']).resolve(strict=True)
HOME_CACHE = Path(os.environ['CARGO_HOME']).resolve(strict=True)
RESOURCE = Path(os.environ['SELECTED_LIFECYCLE_RESOURCE_ROOT']).resolve(strict=True)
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
MUTABLE_TEXT = {}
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


def verify_tools():
    rows = guard.strict_json(read(ROOT.parent / 'ADDITIONAL_TOOL_BINDINGS.json', MIB))
    paths = guard.strict_json(read(ROOT.parent / 'TOOL_PATH_BINDINGS.json', MIB))['tools']
    for row in [*rows, *paths]:
        path = Path(row['resolved_path'])
        require(path.is_file() and path.stat().st_size == row['bytes']
                and file_digest(path) == row['sha256'], 'frozen actual tool changed')


def monitor(force=False):
    global LAST_MONITOR
    wall()
    if not force and time.monotonic() - LAST_MONITOR < 5:
        return
    for path in (ROOT, TARGET, HOME_CACHE):
        require(shutil.disk_usage(path).free >= 8 * GIB, 'remaining filesystem capacity')
    tree_budget(TARGET, 45 * GIB)
    tree_budget(HOME_CACHE, 6 * GIB)
    tree_budget(RESOURCE / 'tools', 512 * MIB)
    tree_budget(RESOURCE / 'dotslash-cache', 256 * MIB)
    tree_budget(ROOT.parent, GIB)
    for suffix in ('stdout', 'stderr'):
        require(all(p.stat().st_size <= 32 * MIB for p in ROOT.glob('*.' + suffix)), 'bounded original stream')
    LAST_MONITOR = time.monotonic()


def source_check(label):
    require(guard.git(WORK, 'rev-parse', 'HEAD').decode().strip() == PLAN['fixed_source_commit'], 'fixed source HEAD')
    rows = guard.inventory(WORK, {row['path']: row for row in EXPECTED})
    require(rows == EXPECTED, 'complete closed source identity')
    save(label + '.source.json', {'files': len(rows), 'sha256': sha(json.dumps(rows, sort_keys=True).encode()),
                                'all_source_bytes_checked': True})


def capture_source_mutation(label):
    global EXPECTED, MUTABLE_TEXT
    capsule = guard.strict_json(read(PACKAGE / 'SOURCE_CAPSULE.json', 4 * MIB))
    source_paths = {row['path'] for row in capsule['files']}
    allowed = set(PLAN['source_mutations']['allowed'])
    context = set(PLAN['immutable_context_paths'])
    require(source_paths == set(PLAN['allowed_overlay_paths']) and len(source_paths) == 19
            and len(allowed) == 14 and len(context) == 5 and not allowed & context
            and allowed | context == source_paths, 'exact mutable and immutable source scopes')
    prior = {row['path']: row for row in EXPECTED}
    rows = guard.inventory(WORK, {path: {} for path in prior})
    after = {row['path']: row for row in rows}
    changed = [path for path in sorted(prior) if prior[path] != after[path]]
    escaped = sorted(set(changed) - allowed)
    changed_modes = [path for path in sorted(prior) if prior[path]['mode'] != after[path]['mode']]
    save(label + '.complete-source.json', rows)
    save(label + '.observed-mutation.json', {
        'label': label, 'changed_paths': [{'path': path, 'before': prior[path], 'after': after[path]}
                                          for path in changed],
        'out_of_scope_paths': escaped, 'mode_changed_paths': changed_modes,
        'accepted': False, 'expected_source_updated': False})
    capture_paths = sorted(source_paths | set(escaped))
    require(sum(after[path]['bytes'] for path in capture_paths) <= 8 * MIB,
            'bounded full mutation payload; observed identities already saved')
    deltas, patch, next_text, files, unexpected, nontext = [], [], {}, [], [], []
    for path in capture_paths:
        target = WORK / path
        raw = os.readlink(target).encode() if after[path]['mode'] == '120000' else read(target, 8 * MIB)
        require(len(raw) == after[path]['bytes'] and sha(raw) == after[path]['sha256']
                and guard.blob(raw) == after[path]['git_blob']
                and guard.file_row(WORK, path) == after[path], 'observed source stable through capture')
        if path in escaped:
            unexpected.append({'path': path, 'before': prior[path], 'after': after[path],
                               'content_encoding': 'base64', 'content': base64.b64encode(raw).decode()})
        if path not in source_paths:
            continue
        require(path in MUTABLE_TEXT, 'original complete source preimage')
        next_text[path] = raw
        if path in changed:
            deltas.append({'path': path, 'before': prior[path], 'after': after[path]})
        try:
            text = raw.decode()
        except UnicodeDecodeError:
            nontext.append(path)
            files.append({**after[path], 'content_encoding': 'base64',
                          'content': base64.b64encode(raw).decode()})
            continue
        if path in changed:
            patch.extend(difflib.unified_diff(MUTABLE_TEXT[path].decode().splitlines(True),
                text.splitlines(True), fromfile='a/' + path, tofile='b/' + path))
        files.append({**after[path], 'content': text})
    diff = ''.join(patch).encode()
    require(len(diff) <= 8 * MIB, 'bounded complete original source diff')
    accepted = not escaped and not changed_modes and not nontext
    state = {'schema': 'hepta.selected-lifecycle.formatted-source.r0', 'stage': label,
             'fixed_source_commit': PLAN['fixed_source_commit'],
             'input_capsule_sha256': PLAN['source_capsule_sha256'],
             'files': files, 'original_eight_before_files': capsule['before_files'],
             'mutable_paths': sorted(allowed), 'immutable_context_paths': sorted(context),
             'changed_paths_this_phase': deltas, 'out_of_scope_paths': escaped,
             'mode_changed_paths': changed_modes, 'non_utf8_paths': nontext, 'scope_accepted': accepted}
    encoded = (json.dumps(state, sort_keys=True, indent=2) + '\n').encode()
    require(len(encoded) <= 12 * MIB, 'bounded complete formatted or rejected source capsule')
    save(label + '.source.patch', diff)
    save(label + '.source-capsule.json', encoded)
    save(label + '.unexpected-source-capture.json', {'files': unexpected,
         'complete': True, 'raw_payload_bytes': sum(after[path]['bytes'] for path in escaped),
         'not_authorized_mutations': True})
    report = {'label': label, 'changed_paths': deltas, 'final_overlay_paths': sorted(source_paths),
              'mutable_paths': sorted(allowed), 'immutable_context_paths': sorted(context),
              'source_file_count': len(rows), 'capsule_sha256': sha(encoded), 'capsule_bytes': len(encoded),
              'patch_sha256': sha(diff), 'patch_bytes': len(diff),
              'out_of_scope_paths': escaped, 'mode_changed_paths': changed_modes,
              'non_utf8_paths': nontext, 'scope_accepted': accepted}
    save(label + '.mutation.json', report)
    require(accepted, 'fmt/fix escaped fourteen-source, original mode or UTF-8 scope')
    EXPECTED, MUTABLE_TEXT = rows, next_text
    FORMATTED_STATES.append(report)
    monitor(force=True)
    return changed


def selected_listing():
    raw = read(ROOT / 'list_selected.stdout', 32 * MIB)
    data = guard.strict_json(raw)
    expected = {(row['binary_id'], row['name']) for row in PLAN['required_tests']}
    require(len(expected) == 37, 'thirty-seven distinct exact test identities')
    wanted = {row['package_name']: row for row in PLAN['library_packages']}
    require(set(data['rust-suites']) == set(wanted) and len(wanted) == 2, 'exact Agentd and Eval library suites')
    graph = guard.strict_json(read(ROOT / 'ACTUAL_CARGO_GRAPH.json', 16 * MIB))
    require(Path(data['rust-build-meta']['target-directory']).resolve(strict=True) == TARGET,
            'actual listing in independent target')
    cases, ignored, excluded, products, bindings = [], [], [], [], []
    for binary_id in sorted(wanted):
        spec, suite = wanted[binary_id], data['rust-suites'][binary_id]
        require(suite['binary-id'] == binary_id and suite['kind'] == 'lib' and suite['status'] == 'listed'
                and suite['package-name'] == binary_id and suite['binary-name'] == spec['target_name']
                and suite['package-id'] == graph['selected_root_packages'][binary_id]['id']
                and Path(suite['cwd']) == (WORK / spec['manifest_relative']).parent,
                'actual same-source selected library target')
        path = Path(suite['binary-path'])
        require(path.resolve(strict=True).is_relative_to(TARGET), 'test product in own target')
        product = pin_file(path, 2 * GIB)
        products.append(product)
        bindings.append({'binary_id': binary_id, 'archive_member': spec['archive_member'], 'product': product})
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
    require({(r['binary_id'], r['name']) for r in cases} == expected and len(cases) == 37,
            'all thirty-seven exact tests discovered once')
    require(data['test-count'] == len(cases) + len(ignored) + len(excluded), 'complete two-library inventory')
    require(len({(row['signature']['dev'], row['signature']['ino']) for row in products}) == 2,
            'two distinct actual test products')
    value = {'cases': sorted(cases, key=lambda r: (r['binary_id'], r['name'])),
             'ignored_by_nextest': ignored, 'excluded_by_expression': excluded,
             'summary_skipped_count': len(ignored) + len(excluded),
             'complete_inventory_count': data['test-count'], 'selected_count': 37,
             'products': products, 'product_bindings': bindings,
             'listing_sha256': sha(raw), 'listing_bytes': len(raw), 'not_test_execution': True}
    save('list_selected.inventory.private.json', value)
    return value


def bind_library():
    return graph_bindings.bind_libraries(WORK, TARGET, PLAN, ROOT, pin_file)


def custody_test_product(inventory):
    bindings = inventory['product_bindings']
    require(len(bindings) == len(inventory['products']) == 2, 'two original test executables')
    members = {row['archive_member']: row['product'] for row in bindings}
    require(set(members) == {'test/agentd-lib', 'test/eval-lib'}, 'exact test product namespace')
    require(sum(row['bytes'] for row in members.values()) <= 4 * GIB, 'total test product raw capacity')
    output = ROOT / 'CLOSED_TEST_PRODUCT.zip'
    require(not output.exists(), 'create-only original test product custody')
    with zipfile.ZipFile(output, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for name, row in sorted(members.items()):
            require(pin_file(Path(row['path']), 2 * GIB) == row, 'original executable before custody')
            h, count = hashlib.sha256(), 0
            with Path(row['path']).open('rb') as source, archive.open(name, 'w', force_zip64=True) as target:
                for block in iter(lambda: source.read(MIB), b''):
                    target.write(block)
                    h.update(block)
                    count += len(block)
                    wall()
                    require(output.stat().st_size <= 512 * MIB, 'test product archive capacity')
            require(count == row['bytes'] and h.hexdigest() == row['sha256'],
                    'complete original test executable bytes')
        manifest = (json.dumps({'members': members, 'new_HIA_native_calls': 0},
                              sort_keys=True, indent=2) + '\n').encode()
        archive.writestr('MANIFEST.json', manifest)
    require(output.stat().st_size <= 512 * MIB, 'closed test archive capacity')
    with output.open('rb') as stream:
        os.fsync(stream.fileno())
    with zipfile.ZipFile(output) as archive:
        require(set(archive.namelist()) == set(members) | {'MANIFEST.json'}
                and len(archive.namelist()) == 3, 'complete unique test product namespace')
        for name, row in sorted(members.items()):
            info = archive.getinfo(name)
            require(info.file_size == row['bytes'], 'exact original member size')
            h, count = hashlib.sha256(), 0
            with archive.open(name) as source:
                for block in iter(lambda: source.read(MIB), b''):
                    h.update(block)
                    count += len(block)
                    wall()
                    require(count <= row['bytes'], 'bounded archive member readback')
            require(count == row['bytes'] and h.hexdigest() == row['sha256'],
                    'full original test archive readback and CRC')
        require(archive.read('MANIFEST.json') == manifest, 'exact closed test manifest')
    verify_products(inventory['products'])
    result = pin_file(output, 512 * MIB)
    save('CLOSED_TEST_PRODUCT.json', {'archive': result, 'payload_members': 2, 'member_count': 3,
                                   'all_members_readback_and_crc': True})
    monitor(force=True)
    return result


def execute(label):
    row = PLAN['commands'][label]
    argv = [value.replace('@EVIDENCE@', str(ROOT)) for value in row['argv']]
    return run(label, argv, row['timeout_seconds'], cwd=WORK / 'codex-rs')


def run_mutation(label):
    code = execute(label)
    changed = capture_source_mutation(label)
    require(code == 0, label + ' failed; complete partial original source delta retained')
    return changed


def main():
    global MUTABLE_TEXT
    require(PLAN['status'] == 'frozen_for_root_review_and_single_execution', 'unbound draft is not executable')
    require(sys.platform == 'linux' and len(os.sched_getaffinity(0)) >= 2, 'Linux two-CPU availability')
    os.sched_setaffinity(0, set(sorted(os.sched_getaffinity(0))[:2]))
    require(os.environ.get('GITHUB_RUN_ATTEMPT') == '1' and os.environ['CARGO_NET_OFFLINE'] == 'true',
            'first attempt, offline Cargo qualification')
    require(os.environ.get('EXPECTED_CONTROL_SHA') == os.environ['GITHUB_SHA']
            and os.environ.get('QUALIFICATION_KEY') == PLAN['qualification_key'], 'original control identity')
    require(sha(read(PACKAGE / 'SOURCE_CAPSULE.json', 4 * MIB)) == PLAN['source_capsule_sha256'],
            'exact nineteen-source capsule')
    require(not ROOT.exists(), 'create-only selected lifecycle evidence')
    ROOT.mkdir(mode=0o700)
    save('INTENT.json', {'protocol_sha256': sha(read(PACKAGE / 'PROTOCOL.json', MIB)),
         'runner_sha256': sha(read(Path(__file__), MIB)), 'commit': os.environ['GITHUB_SHA'],
         'run_id': os.environ['GITHUB_RUN_ID'], 'attempt': os.environ['GITHUB_RUN_ATTEMPT'],
         'qualification_key': PLAN['qualification_key'], 'source': PLAN['fixed_source_commit'],
         'scope': 'fourteen owned sources and five installed context files; seventeen Agentd and twenty Eval exact tests; no HIA, worker or adoption'})
    require(len(PLAN['allowed_overlay_paths']) == 19 and len(PLAN['source_mutations']['allowed']) == 14,
            'exact complete source and mutation scope')
    MUTABLE_TEXT = {path: read(WORK / path, 8 * MIB) for path in PLAN['allowed_overlay_paths']}
    source_check('PRE')
    verify_tools()
    v8_bindings.verify(ROOT.parent, ENV)
    for label, expected in (('rustc_version', 'rustc 1.96.0'), ('cargo_version', 'cargo 1.96.0'),
                            ('just_version', 'just 1.58.0'), ('nextest_version', 'cargo-nextest 0.9.143')):
        require(execute(label) == 0 and expected in read(ROOT / (label + '.stdout'), MIB).decode(),
                'original exact command-tool release')
    run_mutation('fmt_initial')
    require(execute('metadata') == 0, 'complete locked offline metadata')
    source_check('METADATA')
    require(execute('dependency_tree') == 0, 'complete same-root normal/build/dev dependency tree')
    graph_bindings.bind_graph(WORK, PLAN, ROOT)
    source_check('DEPENDENCY_TREE')
    run_mutation('scoped_fix')
    run_mutation('fmt_final')
    require(execute('fmt_check') == 0, 'original final format check')
    source_check('FORMATTED')
    require(execute('scoped_clippy') == 0, 'original scoped Agentd and Eval Clippy including tests')
    source_check('CLIPPY')
    require(execute('build_library') == 0, 'ordinary same-source two-library build')
    library_products = bind_library()
    source_check('LIBRARY_BUILD')
    require(execute('list_selected') == 0, 'actual complete two-library test listing')
    inventory = selected_listing()
    # Earlier normal library metadata may legitimately be rewritten when Cargo
    # builds the dev/test graph. The two consumed test executables are pinned
    # only after this actual listing, then fully retained before execution.
    products = inventory['products']
    verify_products(products)
    source_check('LISTING')
    save('PRODUCTS_BEFORE_TESTS.json', products)
    closed = custody_test_product(inventory)
    source_check('BEFORE_TEST_CUSTODY')
    verify_products(products)
    verify_tools()
    v8_bindings.verify(ROOT.parent, ENV)
    previous = previous_junit_identity()
    code = execute('selected_tests')
    result = collect_tests('selected_tests', inventory, code, previous)
    require(result['accepted'], 'thirty-seven exact lifecycle and upstream tests/JUnit/log acceptance')
    verify_products(products)
    source_check('FINAL')
    verify_tools()
    v8_bindings.verify(ROOT.parent, ENV)
    require(pin_file(Path(closed['path']), 512 * MIB) == closed, 'complete pre-test archive unchanged')
    source_check('CUSTODY')
    monitor(force=True)
    require(len(CALLS) == 14 and {r['label'] for r in CALLS} == set(PLAN['commands']),
            'all fourteen exact original commands closed once')
    save('CALLS.json', CALLS)
    save('RESULT.json', {'schema': 'hepta.selected-lifecycle.github-result.r0', 'status': 'passed',
         'fixed_source_commit': PLAN['fixed_source_commit'], 'source_input_count': 19,
         'owned_candidate_count': 14, 'immutable_installed_context_count': 5,
         'required_selected_tests': 37, 'actual_selected_passes': result['passed_case_count'],
         'actual_complete_library_inventory': inventory['complete_inventory_count'],
         'formatted_states': FORMATTED_STATES, 'tests': TEST_RESULTS,
         'ordinary_library_build_stage_products': library_products,
         'test_product_archive': closed, 'final_source_and_products_unchanged': True,
         'new_HIA_compile_calls': 0, 'new_HIA_VM_calls': 0, 'new_HIA_native_calls': 0,
         'worker_dispatches': 0, 'gaussian_migration_installs': 0, 'old_result_reused': False, 'main_modified': False,
         'synthetic_functional_rows_are_not_new_scientific_samples': True,
         'point_in_time_trust_does_not_authorize_later_adoption': True,
         'semantic_fmt_fix_review_still_required_before_promotion': True,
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
             'complete_test_archive_available': (ROOT / 'CLOSED_TEST_PRODUCT.json').exists(),
             'new_HIA_calls': 0, 'elapsed_seconds': time.monotonic() - START})
        raise
