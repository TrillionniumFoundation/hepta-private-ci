"""Persist one bounded actual child execution and its disjoint resource spans."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time


def save(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write('\n'); stream.flush(); os.fsync(stream.fileno())


def resources(who):
    value = resource.getrusage(who)
    return dict(user_seconds=value.ru_utime, system_seconds=value.ru_stime,
                maximum_rss_raw=value.ru_maxrss)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--cwd', type=Path, required=True)
    p.add_argument('--seconds', type=int, required=True)
    p.add_argument('--pin', action='append', default=[])
    p.add_argument('command', nargs=argparse.REMAINDER)
    args = p.parse_args()
    assert 1 <= args.seconds <= 3600 and args.command[0] == '--'
    command = args.command[1:]; assert command and Path(command[0]).is_absolute()
    pins = {}
    for value in args.pin:
        expected, name = value.split(':', 1); path = Path(name)
        observed = hashlib.sha256(path.read_bytes()).hexdigest()
        assert expected == observed
        pins[str(path)] = observed
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / 'INTENT.json', dict(command=command, cwd=str(args.cwd),
         timeout_seconds=args.seconds, source_pins=pins, platform=sys.platform,
         environment_thread_caps={name:'2' for name in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']},
         unrelated_concurrent_host_work_may_exist=True))
    started = time.perf_counter_ns()
    before = {name:resources(who) for name,who in [('self',resource.RUSAGE_SELF),('children',resource.RUSAGE_CHILDREN)]}
    timed_out = False
    with (args.out / 'stdout.txt').open('xb') as so, (args.out / 'stderr.txt').open('xb') as se:
        env = dict(os.environ, OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2', MKL_NUM_THREADS='2')
        child = subprocess.Popen(command, cwd=args.cwd, env=env, stdout=so, stderr=se, start_new_session=True)
        try:
            returncode = child.wait(timeout=args.seconds)
        except subprocess.TimeoutExpired:
            timed_out = True; os.killpg(child.pid, signal.SIGKILL); returncode = child.wait()
    elapsed = time.perf_counter_ns() - started
    after = {name:resources(who) for name,who in [('self',resource.RUSAGE_SELF),('children',resource.RUSAGE_CHILDREN)]}
    result = dict(returncode=returncode, timed_out=timed_out, elapsed_ns=elapsed,
                  before=before, after=after, child_cpu_seconds=sum(after['children'][k]-before['children'][k]
                    for k in ['user_seconds','system_seconds']),
                  launcher_cpu_seconds=sum(after['self'][k]-before['self'][k]
                    for k in ['user_seconds','system_seconds']),
                  maximum_rss_unit='bytes' if sys.platform=='darwin' else 'KiB',
                  observations_are_not_authenticated_complete_cost=True)
    save(args.out / 'RESULT.json', result); print(json.dumps(result), flush=True)
    raise SystemExit(0 if returncode==0 and not timed_out else 1)


if __name__ == '__main__':
    main()
