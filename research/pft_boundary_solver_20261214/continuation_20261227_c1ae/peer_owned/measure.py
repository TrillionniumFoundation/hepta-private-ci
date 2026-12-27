"""Measure a complete driver invocation, including imports and final receipts."""

import argparse
import json
from pathlib import Path
import resource
import subprocess
import sys
import time


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--receipt', type=Path, required=True)
    parser.add_argument('driver_arguments', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if args.receipt.exists():
        raise ValueError('measurement receipt already exists')
    arguments = args.driver_arguments
    if arguments and arguments[0] == '--':
        arguments = arguments[1:]
    driver = Path(__file__).resolve().with_name('run.py')
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    started = time.perf_counter()
    process = subprocess.run([sys.executable, '-B', str(driver)] + arguments, check=False)
    wall = time.perf_counter() - started
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    value = {'exit_code': process.returncode, 'complete_driver_wall_seconds': wall,
             'reaped_process_tree_user_seconds': after.ru_utime - before.ru_utime,
             'reaped_process_tree_system_seconds': after.ru_stime - before.ru_stime,
             'max_reported_descendant_rss_kib': after.ru_maxrss,
             'rss_scope': 'Maximum reported process RSS; not simultaneous sum across all processes.',
             'timing_scope': 'Driver process launch through exit, including imports, source checks, data preparation, both arms, independent verification, output serialization and final output hashing.'}
    args.receipt.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n')
    print(json.dumps(value, sort_keys=True))
    raise SystemExit(process.returncode)


if __name__ == '__main__':
    main()
