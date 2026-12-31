"""Six isolated region edits and revocations on the pinned Android 14 JVM fixture."""
import hashlib
import json
import os
from pathlib import Path
import select
import sys
import tempfile
import time
import types

HERE = Path(__file__).resolve().parent
ROOT = '70676f8dcf4e9d6bc3c6e8d85df8fd0d989e0b6b'
PINS = {
    'mobile_next_runtime.py': '08a67ed32c16d9efc0ad09530a7dd610f8f58131deeb2fcfb7d10ac3124ea8d9',
    'mobile_next_ui.java': '67a338fc8a238cc3fe96707d560bf95f0f7f026001842f6970a010aae209e183',
    'mobile_next_jars.json': '79f69ab91a044af6f73fcc81f33d60364ec3cee4a9e51e09e03585587a51d46a',
}
REGIONS = ('AF', 'AS', 'EU', 'NA', 'OC', 'SA')
SLOTS = (4, 2, 0, 5, 3, 1)
SCHEMA = 'regional.mobile.v1'


class Invalid(ValueError):
    pass


def need(condition, code):
    if not condition:
        raise Invalid(code)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def parse(raw):
    need(len(raw) <= 4096, 'input_size')
    rows = json.loads(raw.decode('ascii'))
    need(type(rows) is list and len(rows) == 6, 'six_requests')
    order = {}
    for row in rows:
        need(type(row) is list and len(row) == 3, 'triple')
        name, old, goal = row
        need(name in REGIONS and name not in order, 'region')
        need(type(old) is type(goal) is int and 1 <= old < goal <= 999, 'inventory')
        need((goal-old) % 10 == 0, 'units')
        order[name] = (old, goal)
    need(sum(y-x for x, y in order.values()) == 260, '26_rows')
    return order


def runtime():
    for n, pin in PINS.items():
        site = HERE/n
        need(site.is_file() and not site.is_symlink(), 'runtime_file')
        data = site.read_bytes()
        need(digest(data) == pin, 'runtime_sha256')
        if n == 'mobile_next_runtime.py':
            source, path = data, str(site)
    obj = types.ModuleType('regional_runtime')
    obj.__file__ = path
    exec(compile(source, path, 'exec', dont_inherit=True), obj.__dict__)
    return obj


def layout(i):
    rest = list(REGIONS[i+1:] + REGIONS[:i])
    rest.insert(SLOTS[i], REGIONS[i])
    return rest


def expected(i, order, changed):
    result = []
    for name in layout(i):
        a, goal = order[name]
        value = goal if changed and REGIONS[i] == name else a
        result.append([name, value, 11 + REGIONS.index(name), a if changed else 0])
    return result


def table(rows):
    return ''.join('\t'.join(map(str, row))+'\n' for row in rows).encode('ascii')


def stock(folder, i):
    return folder/('stock%02d.tsv' % i)


def observe(folder, i, rows):
    path = stock(folder, i)
    need(path.is_file() and not path.is_symlink() and
         len(list(folder.glob(path.name+'*'))) == 1, 'atomic_files')
    data = path.read_bytes()
    need(data == table(rows), 'disk_mismatch')
    return digest(data)


class Session:
    """One supervised JUnit invocation. Store only fixture evidence in the result."""
    def __init__(self, app, folder, role, repo, cp):
        self.p = app.launch(folder, role, repo, cp)
        self.buf = b''
        self.junit = False

    def __enter__(self):
        return self

    def command(self, command=None, end=False):
        if command is not None:
            msg = (command+'\n').encode('ascii')
            need(self.p.stdin.write(msg) == len(msg), 'command')
            self.p.stdin.flush()
        deadline = time.monotonic() + (480 if command is None else 100)
        while True:
            if b'\n' not in self.buf:
                ttl = deadline - time.monotonic()
                need(ttl > 0 and select.select([self.p.stdout], [], [], ttl)[0], 'java_timeout')
                chunk = os.read(self.p.stdout.fileno(), 16384)
                if not chunk:
                    need(end and not self.buf.strip(), 'java_eof')
                    need(self.p.wait(timeout=45) == 0 and self.junit, 'junit_exit')
                    return
                self.buf += chunk
                need(len(self.buf) <= 262144, 'java_line')
                continue
            line, self.buf = self.buf.split(b'\n', 1)
            line = line.rstrip(b'\r')
            if line == b'OK (1 test)':
                need(end and not self.junit, 'junit_count')
                self.junit = True
            if line.startswith(b'MOBILE '):
                need(not end, 'trailing_response')
                value = line[7:].decode('ascii')
                return json.loads(value) if value.startswith('[') else value

    def __exit__(self, typ, value, traceback):
        if self.p.poll() is None:
            self.p.kill()
            self.p.wait(timeout=30)
        self.p.stdin.close()
        self.p.stdout.close()


def screen(nodes, rows, armed, before=None):
    """'enter' changes visible input only. Row total refreshes on reopen."""
    need(type(nodes) is list and len(nodes) == 8, 'controls')
    for j, v in enumerate(nodes):
        need(type(v) is dict and type(v.get('rect')) is list, 'view')
        r = v['rect']
        need(len(r) == 4 and all(type(k) is int for k in r) and r[0] < r[2] and r[1] < r[3], 'bounds')
        enabled = armed if j == 7 else not armed
        need(v.get('enabled') is enabled and type(v.get('clickable')) is bool, 'enable')
        if j < 6:
            name, a, b, _ = rows[j]
            total = (before[j][1] if before is not None else a) + b
            need(v.get('kind') == 'EditText' and v.get('label') == name, 'label')
            for field, x in zip(('stock','reserve','sum'), (a,b,total)):
                need(type(v.get(field)) is int and v[field] == x, 'stock')
        else:
            need(v.get('kind') == 'Button' and v.get('label') == ('Save','Undo')[j-6], 'button')
    return nodes


def locate(nodes, label):
    matches = [j for j,v in enumerate(nodes) if v['label'] == label and
               v['enabled'] and v['clickable']]
    need(len(matches) == 1, 'ambiguous_or_disabled')
    return matches[0]


def exercise(folder, order, repo, app, log):
    cp = app.deps(repo)
    app.compile_ui(folder, cp)
    for i in range(6):
        with stock(folder, i).open('xb') as dst:
            dst.write(table(expected(i, order, False)))
    for phase in ('save', 'revoke'):
        log['stage'] = phase
        with Session(app, folder, phase, repo, cp) as vm:
            need(vm.command() == 'ready 34', 'sdk')
            for i, name in enumerate(REGIONS):
                log['current'] = name
                a, b = expected(i, order, False), expected(i, order, True)
                op = 'open %02d' % i
                if phase == 'save':
                    entry = dict(region=name, file=i, initial=observe(folder, i, a))
                    log['cases'].append(entry)
                    v = screen(vm.command(op), a, False)
                    entry['open'] = v
                    slot = locate(v, name)
                    target = order[name][1]
                    entry['slot'] = slot
                    u = screen(vm.command('enter %d %d' % (slot,target)), b, False, a)
                    entry['typed'] = u
                    entry['before_save'] = observe(folder, i, a)
                    need(vm.command('tap %d' % locate(u, 'Save')) == 'written 1', 'save')
                    need(vm.command('close') == 'closed', 'close_save')
                    entry['saved'] = observe(folder, i, b)
                    log['saved'] += 1
                else:
                    entry = log['cases'][i]
                    entry['restart'] = observe(folder, i, b)
                    v = screen(vm.command(op), b, True)
                    entry['loaded'] = v
                    need(vm.command('tap %d' % locate(v, 'Undo')) == 'written 1', 'undo')
                    need(vm.command('close') == 'closed', 'close_undo')
                    entry['undo'] = observe(folder, i, a)
                    u = screen(vm.command(op), a, False)
                    entry['final'] = u
                    need(u[7]['enabled'] is False, 'repeated_undo')
                    need(vm.command('close') == 'closed', 'close_restored')
                    entry['restored'] = observe(folder, i, a)
                    log['restored'] += 1
            vm.command('quit', end=True)
            log['junit'].append(phase)
        for i in range(6):
            observe(folder, i, expected(i, order, phase == 'save'))
    need(log['restored'] == log['saved'] == 6, 'incomplete')


def main():
    report = dict(schema=SCHEMA, source=ROOT, planned=6, stage='validate', ok=False,
                  junit=[], saved=0, restored=0, cases=[])
    try:
        need(len(sys.argv) == 2, 'usage_deps')
        raw = sys.stdin.buffer.read(4097)
        order = parse(raw)
        report['input'] = digest(raw)
        report['stage'] = 'runtime'
        app = runtime()
        app.offline()
        repo = Path(sys.argv[1]).resolve(strict=True)
        with tempfile.TemporaryDirectory(prefix='mobile-next-regional-') as d:
            folder = Path(d)
            exercise(folder, order, repo, app, report)
        need(not folder.exists(), 'cleanup')
        del report['current']
        report.update(ok=True, stage='complete', removed=True)
    except Exception as exc:
        report['error'] = str(exc) if isinstance(exc, Invalid) else type(exc).__name__
    print(json.dumps(report, sort_keys=True, separators=(',',':')))
    return 0 if report['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
