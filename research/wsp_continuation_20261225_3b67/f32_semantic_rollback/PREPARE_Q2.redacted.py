#!/usr/bin/env python3
"""Stage reviewed q2 bytes and qualify existing required dependencies; no science."""
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import subprocess
import sys
import time
import traceback

ROOT = Path('${OPERATOR_HOME}/hepta-wsp-3b67/native_route_v1/semantic_loop_recovery_v2')
PREVIOUS = ROOT.parent / 'semantic_loop_v1/run_q1'
PROTOCOL_SHA = '131262915b77f52017407dd00a87448787469cf830b09756c7d61888cfe2f98a'


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def original_zero_state():
    raw = (PREVIOUS / 'RESULT.private.json').read_bytes()
    need(pin(raw) == {'bytes': 8449, 'sha256': '7f0d871ca3037b95ada2e128080809e449cd82490bf84336ab8a041edc41a558'}, 'immutable q1 failure')
    result = json.loads(raw)
    need(result['passed'] is False and result['native_calls'] == [] and result['evaluations'] == [], 'q1 never reached model or owned call')
    need((PREVIOUS / 'services/compile_admission.jsonl').read_bytes() == b'', 'no compile admission record')
    database = PREVIOUS / 'services/patch/state.sqlite3'
    wal = database.with_name(database.name + '-wal')
    need(not wal.exists() or wal.stat().st_size == 0, 'q1 database fully checkpointed before immutable observation')
    before = pin(database.read_bytes())
    connection = sqlite3.connect('file:' + str(database) + '?mode=ro&immutable=1', uri=True)
    try:
        connection.execute('PRAGMA query_only=ON')
        counts = {name: connection.execute('SELECT COUNT(*) FROM ' + name).fetchone()[0]
                  for name in ('contexts', 'requests', 'costs', 'execution_budgets', 'slots', 'leases')}
    finally:
        connection.close()
    need(all(value == 0 for value in counts.values()), 'no previous execution or lease')
    need(pin(database.read_bytes()) == before, 'original database unchanged')
    need(not (ROOT.parent.parent / 'fsloop1-session').exists(), 'unused original session namespace')
    return {'result': pin(raw), 'database': before, 'counts': counts, 'compile_journal_bytes': 0}


def write_new(path, data):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def main():
    os.umask(0o077)
    sys.dont_write_bytecode = True
    started = time.monotonic()
    result = {'schema': 'hepta.semantic-loop-q2-environment-preparation.v1', 'passed': False,
              'owned_HIA_calls': 0, 'model_forwards': 0, 'new_downloads': 0,
              'global_environment_modified': False, 'original_Torch_modified': False}
    try:
        supplied = sys.stdin.buffer.read(262145)
        need(len(supplied) <= 262144, 'bounded preparation payload')
        bundle = json.loads(supplied)
        rows = bundle['files']
        need(8 <= len(rows) <= 20 and len({row['path'] for row in rows}) == len(rows), 'bounded distinct files')
        content = {}
        for row in rows:
            name = Path(row['path'])
            need(not name.is_absolute() and '..' not in name.parts, 'relative staging member')
            raw = row['content'].encode()
            need(pin(raw) == {key: row[key] for key in ('bytes', 'sha256')}, 'member byte identity')
            content[row['path']] = raw
        need(hashlib.sha256(content['PROTOCOL.json']).hexdigest() == PROTOCOL_SHA, 'reviewed recovery protocol')
        p = json.loads(content['PROTOCOL.json'])
        for name, expected in p['new_sources'].items():
            need(pin(content[name]) == expected, 'reviewed source: ' + name)
        for name, expected in p['local_inputs'].items():
            need(pin(content[name]) == expected, 'reviewed input: ' + name)
        result['previous_zero_state'] = original_zero_state()
        memory = {key: int(value.split()[0]) * 1024 for key, value in
                  (line.split(':', 1) for line in Path('/proc/meminfo').read_text().splitlines())}
        result['MemAvailable_before'] = memory['MemAvailable']
        need(memory['MemAvailable'] >= p['resources']['minimum_host_memory_bytes'], 'memory headroom')
        fs = os.statvfs(ROOT.parent)
        result['home_free_bytes_before'] = fs.f_bavail * fs.f_frsize
        need(result['home_free_bytes_before'] >= 6 * 1024**3, 'preserve shared home headroom')
        ROOT.mkdir(mode=0o700, exist_ok=False)
        need(ROOT.resolve(strict=True) == ROOT, 'canonical private recovery root')
        for name, raw in content.items():
            write_new(ROOT / name, raw)
        inventory = json.loads(content['reference/COORDINATOR_SYSTEM_DEPENDENCIES.json'])
        need(inventory['base'] == '/usr/lib/python3/dist-packages', 'original administrator package source')
        need(p['coordinator_dependencies']['total_bytes'] <= 2 * 1024**2, 'small dependency closure')
        dependency_root = ROOT / 'dependencies'
        dependency_root.mkdir(mode=0o700)
        copied = {}
        for name in p['coordinator_dependencies']['active_files']:
            source = Path(inventory['base']) / name
            info = source.lstat()
            need(source.resolve(strict=True) == source and stat.S_ISREG(info.st_mode), 'ordinary original package file')
            data = source.read_bytes()
            expected = {key: inventory['files'][name][key] for key in ('bytes', 'sha256')}
            need(pin(data) == expected, 'unchanged current dependency source: ' + name)
            write_new(dependency_root / name, data)
            need(pin((dependency_root / name).read_bytes()) == expected and pin(source.read_bytes()) == expected,
                 'identical copy; original package unchanged')
            copied[name] = expected
        result['copied_files'] = copied
        result['copied_bytes'] = sum(value['bytes'] for value in copied.values())
        temporary = ROOT / 'preflight_tmp'
        temporary.mkdir(mode=0o700)
        command = ['/usr/bin/python3', '-I', '-S', str(ROOT / 'COORDINATOR_BOOTSTRAP.py'),
                   '--protocol', str(ROOT / 'PROTOCOL.json'), '--check-only']
        result['dependency_check_command'] = command
        with (ROOT / 'DEPENDENCY_CHECK.stdout.log').open('xb') as stdout, (ROOT / 'DEPENDENCY_CHECK.stderr.log').open('xb') as stderr:
            completed = subprocess.run(command, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                timeout=60, env={'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8', 'TMPDIR': str(temporary)})
        result['dependency_check_exit_code'] = completed.returncode
        need(completed.returncode == 0, 'isolated required dependency check')
        report = json.loads((ROOT / 'DEPENDENCY_CHECK.stdout.log').read_bytes())
        need(report['passed'] is True and report['owned_HIA_calls'] == 0 and report['model_forwards'] == 0,
             'actual dependency-only qualification')
        result['dependency_check'] = report
        need(original_zero_state() == result['previous_zero_state'], 'q1 evidence unchanged after preparation')
        need(not Path(p['operation_root']).exists(), 'no scientific run during preparation')
        result['passed'] = True
    except BaseException as error:
        result.update(error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc())
    result['wall_seconds'] = time.monotonic() - started
    raw = (json.dumps(result, sort_keys=True, indent=2) + '\n').encode()
    destination = ROOT / 'PREPARE_RESULT.json' if ROOT.exists() else ROOT.parent / 'SEMANTIC_Q2_PREPARE_FAILED.json'
    write_new(destination, raw)
    print(json.dumps({'passed': result['passed'], 'result': pin(raw), 'path': str(destination),
                      'wall_seconds': result['wall_seconds']}, sort_keys=True), flush=True)
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
