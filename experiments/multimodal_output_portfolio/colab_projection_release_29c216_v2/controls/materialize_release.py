"""Root-only create-only source materialization, never map activation/provider I/O."""
import argparse
import ast
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import signal
import stat
import time
import traceback
import warnings

from propose_release_map import ROOT, RELEASE_PATH, CONTROL_PATH, canonical, identity, need, parse, whole, write

START = time.monotonic()
WORK, TOTAL = 120, 180
CLOSING = False
DEADLINE = START + WORK


class WorkExpired(BaseException):
    pass


def alarm(*_):
    global CLOSING, DEADLINE
    if time.monotonic() >= START + TOTAL or CLOSING:
        os._exit(124)
    CLOSING = True
    DEADLINE = min(START + TOTAL, time.monotonic() + 60)
    signal.setitimer(signal.ITIMER_REAL, max(.000001, DEADLINE - time.monotonic()))
    raise WorkExpired('Fixed source-only materialization work deadline')


def check():
    if time.monotonic() >= DEADLINE:
        alarm()


def main():
    global CLOSING, DEADLINE
    p = argparse.ArgumentParser()
    p.add_argument('--manifest-sha256', required=True)
    p.add_argument('--output', required=True)
    args = p.parse_args()
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (90, 100))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 << 20, 8 << 20))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, max(.000001, DEADLINE - time.monotonic()))
    out = Path(args.output)
    need(out.is_absolute() and out.parent.resolve() == out.parent, 'New owned report directory')
    out.mkdir(mode=0o700, exist_ok=False)
    receipt = {'schema': 'ndu.projection-release-materialization.v1', 'passed': False,
        'installed': [], 'map_activated': False, 'model_loads': 0, 'provider_calls': 0,
        'candidate_imports': 0, 'resources': {'work': WORK, 'total': TOTAL,
        'cpu_soft': 90, 'cpu_hard': 100, 'as_bytes': 512 << 20, 'cpu_count': 1}}
    status = 1
    try:
        manifest_raw = whole(ROOT / 'metadata/RELEASE_MANIFEST.json', 1 << 20)
        need(sha256(manifest_raw).hexdigest() == args.manifest_sha256, 'Root reviewed release manifest')
        manifest = parse(manifest_raw)
        checked = {}
        for name, expected in manifest['files'].items():
            check()
            need(name.endswith('.py') and '/' not in name and '\\' not in name, 'Flat closed Python source')
            raw = whole(ROOT / 'release' / name, 2 << 20, expected)
            with warnings.catch_warnings(record=True) as ws:
                warnings.simplefilter('always')
                ast.parse(raw, filename=name); compile(raw, name, 'exec', dont_inherit=True)
            need(not ws, 'Warning-free source-only AST/compile')
            checked[name] = raw
        write(out / 'RELEASE_MANIFEST.original.json', manifest_raw)
        for target in (Path(RELEASE_PATH), Path(CONTROL_PATH)):
            check()
            need(target.parent.resolve() == target.parent and target.parent.is_dir(),
                 'Existing canonical formal release parent; no arbitrary parent creation')
            need(target.parent.stat().st_uid == os.geteuid() and not target.parent.stat().st_mode & 0o022,
                 'Owned non-group-writable formal release parent')
            target.mkdir(mode=0o700, exist_ok=False)
            fd = os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
            for name, raw in checked.items():
                check()
                file = target / name
                write(file, raw)
                with file.open('rb') as stream:
                    os.fchmod(stream.fileno(), 0o400); os.fsync(stream.fileno())
                observed = whole(file, len(raw), identity(raw))
                info = file.stat()
                row = {'path': str(file), **identity(observed), 'mode': oct(stat.S_IMODE(info.st_mode)),
                       'uid': info.st_uid, 'single_link': info.st_nlink == 1}
                receipt['installed'].append(row)
                # Every completed member has an independent durable prefix.
                write(out / ('MEMBER_%03d.json' % len(receipt['installed'])), canonical(row))
            need({p.name for p in target.iterdir()} == set(checked), 'All and only reviewed source')
        receipt.update(passed=True, release_manifest=identity(manifest_raw),
                       ast_compile_files=len(checked), installed_files=len(receipt['installed']))
        status = 0
    except BaseException as exc:
        receipt['error'] = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    if not CLOSING:
        CLOSING = True; DEADLINE = min(START + TOTAL, time.monotonic() + 60)
        signal.setitimer(signal.ITIMER_REAL, max(.000001, DEADLINE - time.monotonic()))
    check()
    write(out / 'RESULT.json', canonical(receipt))
    check()
    print(json.dumps({'passed': receipt['passed'], 'result': identity(canonical(receipt)),
                      'provider_calls': 0, 'map_activated': False}, sort_keys=True), flush=True)
    check(); os._exit(status)


if __name__ == '__main__':
    main()
