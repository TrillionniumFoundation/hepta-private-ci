"""One bounded synthetic qualification then saved-actions/gates/support audit."""
from pathlib import Path
import hashlib
import json
import os
import resource
import signal
import sys
import time

ROOT = Path(__file__).resolve().parent
EVENT = 'wsp0b80-old196-development177-saved-risk-support-audit-once-v1'
CAP = 32 << 20
RESERVE = 1 << 20


def main(expected):
    wall = time.monotonic()
    os.umask(0o077)
    sys.set_int_max_str_digits(20000)
    resource.setrlimit(resource.RLIMIT_CPU, (30, 31))
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.getpriority(os.PRIO_PROCESS, 0) < 15:
        raise ValueError('nice15 required')
    signal.alarm(45)
    protocol_path = ROOT / 'PROTOCOL_FROZEN.json'
    if protocol_path.is_symlink() or protocol_path.stat().st_size > 128 << 10:
        raise ValueError('fixed bounded protocol')
    raw = protocol_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError('frozen protocol SHA')
    protocol = json.loads(raw)
    if (protocol['event'] != EVENT or protocol['status'] != 'FROZEN_REVIEWED_ONCE' or
            str(ROOT) != protocol['remote_root']):
        raise ValueError('fixed once-only audit identity')
    for name, ref in protocol['sources'].items():
        path = ROOT / name
        if path.is_symlink() or path.stat().st_size != ref['bytes']:
            raise ValueError('source extent ' + name)
        if hashlib.sha256(path.read_bytes()).hexdigest() != ref['sha256']:
            raise ValueError('source SHA ' + name)
    sys.path.insert(0, str(ROOT))
    # All target/stdlib dependencies load before closed file access is installed.
    from gate_support import need
    from saved_io import pin
    from audit_pipeline import run
    from qualification import run as qualify
    with (ROOT / 'ONCE.lock').open('xb') as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    output = ROOT / 'audit_once'
    output.mkdir(mode=0o700, exist_ok=False)
    allowed = set()
    opened = {}

    def budget(terminal=False):
        need(time.process_time() < (30 if terminal else 28) and
             time.monotonic() - wall < (45 if terminal else 42), 'fixed accepted resource budget')

    def hook(event, args):
        if event == 'open':
            path, mode, flags = args
            need(isinstance(path, (str, bytes, os.PathLike)), 'no arbitrary descriptor open')
            name = os.path.abspath(os.fsdecode(path))
            writing = bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
            need(name.startswith(str(output) + os.sep) if writing else name in allowed,
                 'closed saved-only input/output boundary: ' + name)
            need(name in opened or len(opened) < 4096, 'bounded open accounting')
            row = opened.setdefault(name, dict(reads=0, writes=0))
            row['writes' if writing else 'reads'] += 1
        elif event.startswith(('socket.', 'subprocess.')) or event in (
                'os.system', 'os.fork', 'os.posix_spawn', 'os.exec'):
            raise ValueError('no network or child execution')

    class Writer:
        def __init__(self):
            self.total = len(raw)
            self.rows = []
        def bytes(self, name, data, terminal=False):
            budget(terminal)
            need(type(data) is bytes and '/' not in name and name not in ('', '.', '..') and
                 len(data) <= 4 << 20 and len(self.rows) < 550 and
                 self.total + len(data) <= CAP - (0 if terminal else RESERVE),
                 'precharged output bytes/count including lock and final reserve')
            self.total += len(data)
            with (output / name).open('xb') as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            row = dict(name=name, **pin(data))
            self.rows.append(row)
            return row
        def json(self, name, value, terminal=False):
            data = (json.dumps(value, ensure_ascii=False, sort_keys=True,
                separators=(',', ':'), allow_nan=False) + '\n').encode()
            return self.bytes(name, data, terminal)

    writer = Writer()
    sys.addaudithook(hook)
    writer.json('START.json', dict(event=EVENT, protocol_sha256=expected,
        sources=protocol['sources'], metadata_inputs=protocol['metadata_inputs'],
        Python=sys.version, initial_allowed_actual_input_files=0))
    try:
        qualification = qualify()
        need(qualification['complete'] is True and qualification['actual_inputs_read'] == 0,
             'all fixed synthetic checks precede actual input release')
        writer.json('SYNTHETIC_QUALIFICATION.json', qualification)
        allowed.update(ref['path'] for ref in protocol['metadata_inputs'].values())
        result = run(protocol, allowed, writer, budget)
        result.update(event=EVENT, synthetic_qualification=qualification,
            CPU_before_result=time.process_time(), wall_before_result=time.monotonic() - wall,
            max_RSS_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        writer.json('RESULT.json', result, terminal=True)
        writer.json('OPEN_ACCOUNTING.json', opened.copy(), terminal=True)
        writer.json('OUTPUT_MANIFEST.json', writer.rows.copy(), terminal=True)
    except BaseException as error:
        frames = []
        trace = error.__traceback__
        while trace is not None and len(frames) < 64:
            frames.append(dict(file=trace.tb_frame.f_code.co_filename,
                function=trace.tb_frame.f_code.co_name, line=trace.tb_lineno))
            trace = trace.tb_next
        writer.json('STOPPED.json', dict(complete=False, type=type(error).__name__,
            error=str(error)[:2000], frames=frames, CPU=time.process_time(),
            wall=time.monotonic() - wall), terminal=True)
        print(json.dumps(dict(event=EVENT, complete=False, error_type=type(error).__name__)),
              file=sys.stderr, flush=True)
        return 1
    print(json.dumps(dict(event=EVENT, CPU_after_fsync=time.process_time(),
        wall_after_fsync=time.monotonic() - wall,
        output_bytes_including_lock=writer.total)), flush=True)
    budget(terminal=True)
    signal.alarm(0)
    return 0


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('exact frozen protocol SHA required')
    raise SystemExit(main(sys.argv[1]))
