"""Run the frozen driver under Python API guards and retain their observations."""
import json
import os
from pathlib import Path
import runpy
import sys


def main():
    source = Path(__file__).resolve().parent
    if len(sys.argv) != 7 or sys.argv[1] != '--audit' or sys.argv[3] != '--output' or sys.argv[5] != '--pins':
        raise RuntimeError('exact child argument layout required')
    audit_path = Path(sys.argv[2])
    output, pins = sys.argv[4], sys.argv[6]
    denied = {}

    def guard(event, arguments):
        if event.startswith('socket.') or event in (
            'os.system', 'os.fork', 'os.forkpty', 'os.posix_spawn',
            'os.exec', 'subprocess.Popen', 'pty.spawn',
        ):
            denied[event] = denied.get(event, 0) + 1
            raise RuntimeError('forbidden worker network/process API: ' + event)

    sys.addaudithook(guard)
    sys.argv = [str(source / 'run_study.py'), '--output', output, '--pins', pins]
    try:
        runpy.run_path(str(source / 'run_study.py'), run_name='__main__')
    finally:
        record = {
            'schema': 'occupancy-python-api-guard-observation-v1',
            'pid': os.getpid(), 'blocked_api_attempts': denied,
            'scope': 'Python audit events after guard installation; not an OS syscall isolation claim',
            'additional_worker_processes_permitted': 0,
        }
        data = (json.dumps(record, sort_keys=True, indent=2) + '\n').encode()
        if len(data) > 16384:
            raise RuntimeError('guard observation exceeds bound')
        with audit_path.open('xb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())


if __name__ == '__main__':
    main()
