"""Fixed twenty-record qualification, with synthetic states and real processes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback
from .normal_cases import NORMAL_CASES
from .process_cases import crash_case, race_rounds
from .qualification_helpers import write


def identity(path):
    raw = path.read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def main():
    if not __debug__ or sys.flags.optimize:
        raise RuntimeError('qualification requires enabled assertions')
    parser = argparse.ArgumentParser()
    for name in ('public-output', 'private-output', 'source-freeze', 'expected-freeze-sha256'):
        parser.add_argument('--'+name, required=True)
    args = parser.parse_args()
    public, private = Path(args.public_output), Path(args.private_output)
    os.umask(0o077)
    public.mkdir(parents=True, exist_ok=False); private.mkdir(parents=True, exist_ok=False)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
    limits = dict(cpu_affinity=sorted(os.sched_getaffinity(0)),
        rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),
        child_wait_seconds=10, main_internal_deadline_seconds=50)
    write(public/'RESOURCE_LIMITS.json', limits)
    frozen = Path(args.source_freeze); root = Path(__file__).resolve().parents[1]
    expected_freeze = args.expected_freeze_sha256
    if identity(frozen)['sha256'] != expected_freeze:
        raise ValueError('frozen source identity mismatch')
    declaration = json.loads(frozen.read_bytes()); expected = declaration['files']
    before = {name:identity(root/name) for name in expected}
    if before != expected:
        raise ValueError('source differs from frozen qualification')
    cases = [(f.__name__, f) for f in NORMAL_CASES]
    cases += [(mode, lambda path, mode=mode:crash_case(path, mode))
              for mode in ('after_admit', 'mid_commit', 'after_commit')]
    cases.append(('four_concurrent_rounds', race_rounds))
    if len(cases) != 20:
        raise ValueError('fixed case set changed')
    started = time.monotonic(); rows = []
    with (public/'CASES.partial.jsonl').open('x') as partial:
        for name, function in cases:
            directory = private/name; directory.mkdir()
            try:
                if time.monotonic()-started > 50:
                    raise TimeoutError('internal qualification deadline')
                details = function(directory)
                row = dict(case=name, passed=True, details=details)
            except BaseException:
                row = dict(case=name, passed=False, error=traceback.format_exc())
            rows.append(row); partial.write(json.dumps(row, allow_nan=False)+'\n')
            partial.flush(); os.fsync(partial.fileno())
    after = {name:identity(root/name) for name in expected}
    unchanged = after == before and identity(frozen)['sha256'] == expected_freeze
    passed = unchanged and len(rows) == 20 and all(row['passed'] for row in rows)
    report = dict(schema='hepta.joint-state-qualification.v1', passed=passed,
        case_count=len(rows), expected_cases=20, cases=rows, source_before=before,
        source_after=after, source_unchanged=unchanged, source_freeze_sha256=expected_freeze,
        resources=limits, elapsed_seconds=time.monotonic()-started,
        max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        model_calls=0, native_calls=0, training_updates=0, synthetic_state_fixtures=True,
        actual_process_crashes=True, power_loss_test=False, distributed_transaction=False,
        private_fixture_root=str(private))
    write(public/'QUALIFICATION.json', report)
    print(json.dumps(dict(passed=passed, case_count=len(rows),
                          elapsed_seconds=report['elapsed_seconds'])), flush=True)
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
