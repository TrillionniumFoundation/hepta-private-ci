"""One bounded child for the exact finite generation-clock qualification."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
SOURCE_NAMES = ('THEORY_ZH.md', 'PROTOCOL.md', 'check_jump_clock.py')


def require(value, message):
    if not value:
        raise ValueError(message)


def identity(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), 'Expected regular input')
    raw = path.read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def read(path):
    return json.loads(Path(path).read_bytes())


def dump(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())


def capture(args):
    execution = HERE / 'SOURCE_FREEZE.json'
    scientific = args.source / 'SOURCE_FREEZE.json'
    require(identity(execution)['sha256'] == args.execution_freeze_sha256
            and identity(scientific)['sha256'] == args.freeze_sha256, 'Freeze changed')
    outer, inner = read(execution), read(scientific)
    own = identity(HERE / 'run_once.py')
    require(Path(__file__).resolve() == HERE / 'run_once.py'
            and identity(Path(__file__).resolve()) == own, 'Actual runner entry differs')
    python = identity(Path(sys.executable).resolve())
    sources = {n: identity(args.source / n) for n in SOURCE_NAMES}
    require(outer['schema'] == 'hepta.jump-clock-gradient.execution-freeze.v1'
            and outer['sources'] == {'run_once.py': own}
            and outer['python'] == python and outer['scientific_freeze'] == identity(scientific)
            and outer['wait_seconds'] == 90, 'Different execution contract')
    require(inner['schema'] == 'hepta.jump-clock-gradient.freeze.v1'
            and inner['sources'] == sources, 'Different scientific contract')
    require(sys.flags.optimize == 0, 'Nonoptimized interpreter required')
    return dict(execution_freeze=identity(execution), scientific_freeze=identity(scientific),
                runner=own, scientific_sources=sources, interpreter=python)


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    for name in ('freeze-sha256', 'execution-freeze-sha256', 'publication'):
        parser.add_argument('--' + name, required=True)
    args = parser.parse_args()
    require(args.source.is_absolute() and args.output.is_absolute(), 'Absolute paths required')
    require(len(args.publication) == 40 and all(c in '0123456789abcdef' for c in args.publication),
            'Full publication commit required')
    for protected in (args.source.resolve(), HERE):
        require(not args.output.resolve().is_relative_to(protected)
                and not protected.is_relative_to(args.output.resolve()), 'Output overlaps sources')
    args.output.mkdir(parents=True, exist_ok=False)
    began = time.monotonic()
    record = dict(schema='hepta.jump-clock-gradient.execution.v1', publication=args.publication,
                  started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  actual_processes_started=0, actual_child_exit=None, timed_out=False,
                  automatic_retry=False, passed=False, failures=[])
    child, stdout, stderr = None, None, None
    try:
        record['identity_before'] = capture(args)
        command = [sys.executable, '-I', '-S', '-B', str(args.source / 'check_jump_clock.py'),
                   '--output', str(args.output / 'science'), '--freeze-sha256', args.freeze_sha256,
                   '--publication', args.publication]
        record['command'] = command
        dump(args.output / 'START.json', record)
        stdout, stderr = (args.output / 'stdout.log').open('xb'), (args.output / 'stderr.log').open('xb')
        child = subprocess.Popen(command, stdout=stdout, stderr=stderr, start_new_session=True)
        record['actual_processes_started'] = 1
        record['pid_from_popen'] = child.pid
        try:
            record['actual_child_exit'] = child.wait(timeout=90)
        except subprocess.TimeoutExpired:
            record['timed_out'] = True
    except BaseException:
        record['failures'].append(traceback.format_exc())
    finally:
        if child is not None and record['actual_child_exit'] is None:
            try:
                child.kill()
                record['actual_child_exit'] = child.wait(timeout=5)
            except BaseException:
                record['failures'].append(traceback.format_exc())
        for stream in (stdout, stderr):
            if stream is not None:
                try:
                    stream.flush()
                    os.fsync(stream.fileno())
                    stream.close()
                except BaseException:
                    record['failures'].append(traceback.format_exc())
    try:
        record['identity_after'] = capture(args)
        require(record['identity_before'] == record['identity_after'], 'Source or interpreter changed')
        science = args.output / 'science'
        manifest = read(science / 'MANIFEST.json')
        expected = {'RESULT.json', 'cases_N8.json', 'cases_N16.json', 'cases_N32.json', 'cases_N64.json'}
        actual = {p.name for p in science.iterdir() if p.name != 'MANIFEST.json'}
        require(set(manifest) == actual == expected, 'Incomplete scientific member set')
        for name, wanted in manifest.items():
            require(identity(science / name) == wanted, 'Changed scientific member')
        result = read(science / 'RESULT.json')
        require(result['passed'] is True and result['exit_code'] == 0
                and result['publication'] == args.publication
                and result['identity_before'] == result['identity_after']
                and result['identity_before']['freeze']['sha256'] == args.freeze_sha256,
                'Different or failed scientific result')
        require(all(result[k] == v for k, v in dict(cases=144, finite_paths=4464,
                exact_assertions=1188, pure_reward_negative_controls=36,
                random_draws=0, optimizer_updates=0).items()), 'Incomplete fixed plan')
        record['scientific_result'] = identity(science / 'RESULT.json')
        record['scientific_manifest'] = identity(science / 'MANIFEST.json')
        for p in science.iterdir():
            with p.open('rb') as stream:
                os.fsync(stream.fileno())
        record['scientific_output_complete'] = True
    except BaseException:
        record['failures'].append(traceback.format_exc())
    record['passed'] = (record['actual_child_exit'] == 0 and not record['timed_out']
                        and record.get('scientific_output_complete') is True and not record['failures'])
    code = 0 if record['passed'] else 1
    record.update(wrapper_return_code=code, wrapper_actual_exit_requires_external_observation=True,
                  elapsed_seconds=time.monotonic() - began,
                  ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    dump(args.output / 'RESULT.json', record)
    members = {p.relative_to(args.output).as_posix(): identity(p)
               for p in sorted(args.output.rglob('*')) if p.is_file()}
    dump(args.output / 'MANIFEST.json', members)
    descriptor = os.open(args.output, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    print(json.dumps(dict(passed=record['passed'], actual_child_exit=record['actual_child_exit'],
                          wrapper_return_code=code, timed_out=record['timed_out'])), flush=True)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
