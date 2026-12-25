"""One finite qualification; external managed process supplies the actual OS exit."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
SEMANTIC_CHECKS = 612
SCIENCE_RECORDS = 2506
INTERNAL_SECONDS = 60


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        while data := stream.read(1 << 20):
            h.update(data)
    return dict(bytes=path.stat().st_size, sha256=h.hexdigest())


def verify(args):
    if not (__debug__ and sys.flags.optimize == 0 and sys.flags.isolated == 1
            and sys.flags.no_site == 1 and sys.flags.dont_write_bytecode == 1):
        raise RuntimeError('requires -I -S -B, optimize=0, and __debug__')
    freeze_path = HERE/'SOURCE_FREEZE.json'
    if freeze_path.is_symlink() or digest(freeze_path)['sha256'] != args.freeze_sha256:
        raise RuntimeError('source freeze identity')
    freeze = json.loads(freeze_path.read_text())
    if freeze['schema'] != 'hepta.ndu.h3-public-oracle.source-freeze.v1':
        raise RuntimeError('source freeze schema')
    sources = freeze['files']
    names = [r['path'] for r in sources]
    if len(names) != len(set(names)) or any(Path(n).name != n for n in names):
        raise RuntimeError('flat unique source inventory')
    if {p.name for p in HERE.iterdir()} != set(names)|{'SOURCE_FREEZE.json'}:
        raise RuntimeError('closed source directory')
    source_actual = []
    for row in sources:
        path = HERE/row['path']
        if path.is_symlink() or not path.is_file():
            raise RuntimeError('regular source files only')
        got = digest(path)
        if got != {k: row[k] for k in ('bytes', 'sha256')}:
            raise RuntimeError('source bytes: '+row['path'])
        source_actual.append(dict(path=row['path'], **got))
    runtime = freeze['runtime']
    if list(sys.version_info[:3]) != runtime['version']:
        raise RuntimeError('Python version')
    executable = Path(sys.executable).resolve()
    if str(executable) != runtime['executable']['path']:
        raise RuntimeError('Python executable path')
    runtime_actual = []
    runtime_rows = (runtime['executable'], *runtime['files'])
    if len({r['path'] for r in runtime_rows}) != len(runtime_rows):
        raise RuntimeError('unique runtime inventory')
    for row in runtime_rows:
        path = Path(row['path'])
        if str(path.resolve()) != row['path'] or not path.is_file():
            raise RuntimeError('resolved runtime file')
        got = digest(path)
        if got != {k: row[k] for k in ('bytes', 'sha256')}:
            raise RuntimeError('runtime identity: '+row['path'])
        runtime_actual.append(dict(path=row['path'], **got))
    receipt_actual = digest(args.publication_receipt)
    if receipt_actual['sha256'] != args.publication_receipt_sha256:
        raise RuntimeError('publication receipt bytes')
    receipt = json.loads(args.publication_receipt.read_text())
    if not (receipt['schema'] == 'hepta.ndu.h3-public-oracle.publication.v1'
            and receipt['publication'] == args.publication
            and receipt['source_freeze_sha256'] == args.freeze_sha256
            and receipt['readback_all_equal'] is True and receipt['git_exit_code'] == 0
            and receipt['files'] == sources):
        raise RuntimeError('actual publication receipt binding')
    allowed = {r['path'] for r in runtime_rows}|{str(HERE/n) for n in names}
    for module in tuple(sys.modules.values()):
        path = getattr(module, '__file__', None)
        if path is not None and str(Path(path).resolve()) not in allowed:
            raise RuntimeError('unbound loaded module file: '+str(path))
    return dict(source_freeze_sha256=args.freeze_sha256, sources=source_actual,
                runtime=runtime_actual, publication=args.publication, receipt=receipt_actual)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--freeze-sha256', required=True)
    parser.add_argument('--publication', required=True)
    parser.add_argument('--publication-receipt', type=Path, required=True)
    parser.add_argument('--publication-receipt-sha256', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output == HERE or output in HERE.parents or HERE in output.parents:
        raise RuntimeError('output and source must be disjoint')
    started = time.monotonic()
    before = verify(args)
    output.mkdir(parents=False, exist_ok=False)
    failures, io_failures, seen = [], [], set()
    counters = dict(checks=0, records=0)
    streams, result, after = {}, None, None

    def deadline():
        if time.monotonic()-started >= INTERNAL_SECONDS:
            raise TimeoutError('fixed internal deadline')

    def encoded(value):
        from fractions import Fraction
        if type(value) is Fraction:
            return str(value)
        raise TypeError(type(value).__name__)

    def write(stream, value):
        try:
            stream.write(json.dumps(value, default=encoded, sort_keys=True, separators=(',', ':'))+'\n')
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException as exc:
            io_failures.append(type(exc).__name__+': '+str(exc))
            raise

    def check(name, observed, expected):
        deadline()
        if name in seen:
            raise RuntimeError('duplicate check name: '+name)
        seen.add(name)
        counters['checks'] += 1
        ok = observed == expected
        write(streams['checks'], dict(ordinal=counters['checks'], name=name, passed=ok,
                                     observed=observed, expected=expected))
        if not ok:
            raise AssertionError(name)

    def emit(kind, row):
        deadline()
        counters['records'] += 1
        write(streams['records'], dict(ordinal=counters['records'], kind=kind, payload=row))

    try:
        streams['checks'] = (output/'CHECKS.jsonl').open('x', encoding='utf-8', newline='\n')
        streams['records'] = (output/'RECORDS.jsonl').open('x', encoding='utf-8', newline='\n')
        sys.path.insert(0, str(HERE))
        from qualify_cases import qualify
        verify(args)  # Check imported code/stdlib closure before constructing profiles.
        result = qualify(check, emit)
        if counters != dict(checks=SEMANTIC_CHECKS, records=SCIENCE_RECORDS):
            raise AssertionError('complete fixed qualification inventory')
        deadline()
    except BaseException:
        failures.append(traceback.format_exc())
    finally:
        for stream in streams.values():
            try:
                stream.close()
            except BaseException as exc:
                io_failures.append('close: '+type(exc).__name__+': '+str(exc))
        try:
            after = verify(args)
            if after != before:
                raise RuntimeError('input identities changed')
            deadline()
        except BaseException:
            failures.append(traceback.format_exc())
    passed = not failures and not io_failures and result is not None
    report = dict(schema='hepta.ndu.h3-public-oracle.qualification.v1', passed=passed,
        counters=counters, result=result, identity_before=before, identity_after=after,
        failures=failures, io_failures=io_failures,
        main_elapsed_to_result_seconds=time.monotonic()-started,
        timing_scope='main entry to RESULT preparation; external OS exit is separately observed')
    with (output/'RESULT.json').open('x', encoding='utf-8', newline='\n') as stream:
        write(stream, report)
    members = [dict(path=p.name, **digest(p)) for p in sorted(output.iterdir()) if p.is_file()]
    with (output/'MANIFEST.json').open('x', encoding='utf-8', newline='\n') as stream:
        write(stream, dict(schema='hepta.ndu.h3-public-oracle.manifest.v1', files=members))
    deadline()
    print(json.dumps(dict(passed=passed, checks=counters['checks'], records=counters['records'])), flush=True)
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
