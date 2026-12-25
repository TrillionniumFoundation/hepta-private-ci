"""Bounded, source-frozen entry for the eight scalar residual examples."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
SOURCE_NAMES = {'finite_residual.py', 'qualify.py', 'PLAN.json',
                'PROTOCOL_ZH.md', 'SOURCE_BINDINGS.json'}


def identity(path):
    p = Path(path)
    data = p.read_bytes()
    return dict(path=str(p), resolved_path=str(p.resolve()), bytes=len(data),
                sha256=hashlib.sha256(data).hexdigest())


def require(condition, label):
    if not condition:
        raise ValueError(label)


def check_row(row):
    got = identity(row['path'])
    require(all(got[k] == row[k] for k in ('resolved_path', 'bytes', 'sha256')), 'identity:' + row['path'])
    return got


def verify(args):
    require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
            'requires_I_S_B')
    require(sys.flags.optimize == 0 and __debug__, 'requires_no_optimization')
    require(sys.pycache_prefix is not None, 'requires_explicit_fresh_pycache')
    cache = Path(sys.pycache_prefix)
    require(cache.is_dir() and not cache.is_symlink() and not any(cache.iterdir()), 'empty_cache')
    require({p.name for p in HERE.iterdir()} == SOURCE_NAMES | {'SOURCE_FREEZE.json'}, 'closed_source_tree')
    require(all(p.is_file() and not p.is_symlink() for p in HERE.iterdir()), 'regular_sources')
    freeze_path = HERE / 'SOURCE_FREEZE.json'
    require(identity(freeze_path)['sha256'] == args.freeze_sha256, 'freeze_sha256')
    frozen = json.loads(freeze_path.read_text())
    require(frozen['schema'] == 'hepta.recursive-critic-residual.source-freeze.v1', 'freeze_schema')
    require(set(frozen['sources']) == SOURCE_NAMES, 'source_set')
    source_ids = []
    for name, row in sorted(frozen['sources'].items()):
        got = identity(HERE / name)
        require(all(got[k] == row[k] for k in ('bytes', 'sha256')), 'source:' + name)
        source_ids.append(got)
    bound = json.loads((HERE / 'SOURCE_BINDINGS.json').read_text())
    expected = {x['name']: x for x in bound['references']}
    require(set(frozen['references']) == set(expected), 'reference_set')
    for name, row in frozen['references'].items():
        require(all(row[k] == expected[name][k] for k in ('bytes', 'sha256')), 'reference_binding')
    refs = [check_row(row) for _, row in sorted(frozen['references'].items())]
    runtime = [check_row(row) for row in frozen['runtime']]
    require(bool(runtime), 'runtime_closure_required')
    python = check_row(frozen['python'])
    require(str(Path(sys.executable).resolve()) == python['resolved_path'], 'actual_interpreter')
    covered = {x['resolved_path'] for x in source_ids + runtime} | {python['resolved_path']}
    for name, module in tuple(sys.modules.items()):
        path = getattr(module, '__file__', None)
        if isinstance(path, str) and path:
            require(str(Path(path).resolve()) in covered, 'unfrozen_loaded_module:' + name)
    pub = identity(args.publication)
    require(pub['sha256'] == args.publication_sha256, 'publication_sha256')
    receipt = json.loads(Path(args.publication).read_text())
    require(receipt['source_freeze_sha256'] == args.freeze_sha256, 'publication_freeze')
    require(receipt['all_source_readbacks_equal'] is True and receipt['git_ref_exit_code'] == 0
            and receipt['git_ref_matches_commit'] is True, 'actual_publication_required')
    return dict(sources=source_ids, references=refs, runtime=runtime, python=python,
                freeze=identity(freeze_path), publication=pub)


def dump(path, value):
    with Path(path).open('x', encoding='utf-8') as f:
        json.dump(value, f, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())


def encode(value):
    if isinstance(value, Fraction):
        return str(value.numerator) + '/' + str(value.denominator)
    if isinstance(value, dict):
        return {str(k): encode(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [encode(x) for x in value]
    require(value is None or type(value) in (bool, str, int), 'unexpected_scientific_type')
    return value


def main():
    global Fraction
    started, cpu_started = time.perf_counter(), time.process_time()
    def expired(signum, frame):
        raise TimeoutError('absolute_scientific_budget_60s')
    signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, 60)
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    parser.add_argument('--freeze-sha256', required=True)
    parser.add_argument('--publication', required=True)
    parser.add_argument('--publication-sha256', required=True)
    args = parser.parse_args()
    before = verify(args)
    output = Path(args.output).absolute()
    require(not output.is_relative_to(HERE) and not HERE.is_relative_to(output), 'output_outside_source')
    output.mkdir(exist_ok=False)
    dump(output / 'IDENTITIES_BEFORE.json', before)
    plan = json.loads((HERE / 'PLAN.json').read_text())
    sys.path.insert(0, str(HERE))
    from fractions import Fraction
    from finite_residual import exercise
    seen, failed, io_errors = [], [], []
    check_count = 0
    work, after, error = None, None, None
    records = (output / 'records.jsonl').open('x', encoding='utf-8')
    def write_record(value):
        try:
            records.write(json.dumps(encode(value), ensure_ascii=False,
                                     allow_nan=False, separators=(',', ':')) + '\n')
            records.flush()
            os.fsync(records.fileno())
        except BaseException as exc:
            io_errors.append({'phase': 'record', 'type': type(exc).__name__, 'message': str(exc)})
            raise
    def emit(case, rows, evidence):
        nonlocal check_count
        require(case == list(plan['cases'])[len(seen)], 'case_order')
        require([row[0] for row in rows] == plan['cases'][case], 'named_check_inventory')
        for name, actual, expected in rows:
            passed = actual == expected
            row = dict(kind='check', case=case, name=name, actual=actual,
                       expected=expected, passed=passed)
            write_record(row)
            check_count += 1
            if not passed:
                failed.append(case + ':' + name)
                if not (output / 'FIRST_FAILURE.json').exists():
                    dump(output / 'FIRST_FAILURE.json', encode(row))
        write_record(dict(kind='case', case=case, evidence=evidence))
        seen.append(case)
    try:
        work = exercise(emit)
        require(len(seen) == plan['case_count'] and check_count == plan['check_count'], 'final_counts')
        require(len(seen) + check_count == plan['record_count'], 'final_record_count')
        require(work == plan['expected_work'], 'actual_work_count')
        after = verify(args)
        require(before == after, 'identities_changed')
        dump(output / 'IDENTITIES_AFTER.json', after)
    except BaseException as exc:
        error = dict(type=type(exc).__name__, message=str(exc), traceback=traceback.format_exc())
        if not (output / 'FIRST_FAILURE.json').exists():
            dump(output / 'FIRST_FAILURE.json', error)
    finally:
        try:
            records.flush()
            os.fsync(records.fileno())
        except BaseException as exc:
            io_errors.append({'phase': 'final_flush', 'type': type(exc).__name__, 'message': str(exc)})
        try:
            records.close()
        except BaseException as exc:
            io_errors.append({'phase': 'close', 'type': type(exc).__name__, 'message': str(exc)})
    passed = not failed and error is None and not io_errors and before == after
    result = dict(schema='hepta.recursive-critic-residual.result.v1', passed=passed,
                  cases=len(seen), checks=check_count, record_count=len(seen)+check_count,
                  failed_checks=failed, error=error,
                  io_errors=io_errors, work=work, source_freeze_sha256=args.freeze_sha256,
                  publication_sha256=args.publication_sha256, inputs_before_after_equal=before == after,
                  scope='scalar M=1 finite exact examples; no learned critic coverage',
                  timing_before_result_and_manifest=dict(wall_seconds=time.perf_counter()-started,
                                                         cpu_seconds=time.process_time()-cpu_started))
    dump(output / 'RESULT.json', result)
    members = []
    for p in sorted(output.iterdir()):
        require(p.is_file() and not p.is_symlink(), 'regular_output')
        info = identity(p)
        members.append({k: info[k] for k in ('bytes', 'sha256')} | {'path': p.name})
    dump(output / 'MANIFEST.json', dict(files=members))
    require(time.perf_counter() - started < 60, 'deadline_before_return')
    print(json.dumps(dict(passed=passed, cases=len(seen), checks=check_count)), flush=True)
    require(time.perf_counter() - started < 60, 'deadline_after_stdout')
    signal.setitimer(signal.ITIMER_REAL, 0)
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
