"""Own one source-frozen, stdlib-only residual qualification; no retry."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
SOURCES = {'collect_once.py', 'ownership.py', 'EXECUTION_PROTOCOL_ZH.md'}
SCIENCE = {'finite_residual.py', 'qualify.py', 'PLAN.json',
           'PROTOCOL_ZH.md', 'SOURCE_BINDINGS.json'}
OWNER_SHA = 'a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372'


def need(ok, label):
    if not ok:
        raise ValueError(label)


def identity(path):
    path = Path(path)
    data = path.read_bytes()
    return dict(path=str(path), resolved_path=str(path.resolve()), bytes=len(data),
                sha256=hashlib.sha256(data).hexdigest())


def checked(row):
    got = identity(row['path'])
    need(all(got[k] == row[k] for k in ('resolved_path', 'bytes', 'sha256')), 'identity:' + row['path'])
    return got


def dump(path, value):
    with Path(path).open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
        stream.write('\n'); stream.flush(); os.fsync(stream.fileno())


def inventory(root):
    rows = []
    for path in sorted(Path(root).rglob('*')):
        need(not path.is_symlink(), 'output_symlink')
        if path.is_dir():
            continue
        need(path.is_file(), 'output_regular')
        info = identity(path)
        rows.append(dict(path=str(path.relative_to(root)), bytes=info['bytes'], sha256=info['sha256']))
    return rows


def snapshot(args):
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
         and sys.flags.optimize == 0 and __debug__, 'I_S_B_no_O')
    need(sys.pycache_prefix is not None, 'explicit_cache')
    cache = Path(sys.pycache_prefix)
    need(cache.is_dir() and not cache.is_symlink() and not any(cache.iterdir()), 'fresh_outer_cache')
    need({p.name for p in HERE.iterdir()} == SOURCES | {'EXECUTION_FREEZE.json'}, 'closed_execution_tree')
    need(all(p.is_file() and not p.is_symlink() for p in HERE.iterdir()), 'regular_execution_sources')
    ef = identity(HERE / 'EXECUTION_FREEZE.json')
    need(ef['sha256'] == args.execution_freeze_sha256, 'execution_freeze')
    frozen = json.loads((HERE / 'EXECUTION_FREEZE.json').read_text())
    need(frozen['schema'] == 'hepta.recursive-critic-residual.execution-freeze.v1', 'execution_schema')
    need(set(frozen['sources']) == SOURCES, 'execution_source_set')
    ids = [ef]
    for name, row in sorted(frozen['sources'].items()):
        got = identity(HERE / name)
        need(all(got[k] == row[k] for k in ('bytes', 'sha256')), 'execution_source:' + name)
        ids.append(got)
    need(frozen['sources']['ownership.py']['sha256'] == OWNER_SHA, 'original_owner')
    loc = frozen['locations']
    need(str(HERE) == loc['execution'] and str(args.output) == loc['output']
         and str(cache) == loc['outer_cache'], 'fixed_locations')
    source = Path(loc['science'])
    need({p.name for p in source.iterdir()} == SCIENCE | {'SOURCE_FREEZE.json'}, 'closed_science_tree')
    need(all(p.is_file() and not p.is_symlink() for p in source.iterdir()), 'regular_science_sources')
    sf = checked(frozen['science_freeze']); ids.append(sf)
    need(sf['path'] == str(source / 'SOURCE_FREEZE.json'), 'science_freeze_location')
    science = json.loads(Path(sf['path']).read_text())
    need(science['schema'] == 'hepta.recursive-critic-residual.source-freeze.v1'
         and set(science['sources']) == SCIENCE, 'science_schema')
    for name, row in sorted(science['sources'].items()):
        got = identity(source / name)
        need(all(got[k] == row[k] for k in ('bytes', 'sha256')), 'science_source:' + name)
        ids.append(got)
    bindings = json.loads((source / 'SOURCE_BINDINGS.json').read_text())
    expected = {r['name']: r for r in bindings['references']}
    need(set(science['references']) == set(expected), 'reference_set')
    for name, row in sorted(science['references'].items()):
        need(all(row[k] == expected[name][k] for k in ('bytes', 'sha256')), 'reference_binding')
        ids.append(checked(row))
    need(bool(science['runtime']), 'runtime_closure')
    ids.extend(checked(row) for row in science['runtime'])
    python = checked(science['python']); ids.append(python)
    need(str(Path(sys.executable).resolve()) == python['resolved_path'], 'actual_python')
    pub = checked(frozen['science_publication']); ids.append(pub)
    published = json.loads(Path(pub['path']).read_text())
    need(published['source_freeze_sha256'] == sf['sha256'], 'science_publication_freeze')
    ep = identity(args.execution_publication); ids.append(ep)
    need(ep['sha256'] == args.execution_publication_sha256, 'execution_publication_sha256')
    epdata = json.loads(Path(ep['path']).read_text())
    need(epdata['execution_freeze_sha256'] == ef['sha256'], 'execution_publication_freeze')
    for receipt in (published, epdata):
        need(receipt['all_source_readbacks_equal'] is True and receipt['git_ref_exit_code'] == 0
             and receipt['git_ref_matches_commit'] is True, 'actual_publication_required')
    covered = {row['resolved_path'] for row in ids}
    for name, module in tuple(sys.modules.items()):
        path = getattr(module, '__file__', None)
        if isinstance(path, str) and path:
            need(str(Path(path).resolve()) in covered, 'unfrozen_loaded_module:' + name)
    return dict(identities=ids, locations=loc), frozen, science


def load_owner():
    spec = importlib.util.spec_from_file_location('residual_owned_process', HERE / 'ownership.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module.Owner


def main():
    started = time.monotonic()
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    for name in ('execution-freeze-sha256', 'execution-publication', 'execution-publication-sha256'):
        parser.add_argument('--' + name, required=True)
    args = parser.parse_args()
    before, frozen, science = snapshot(args)
    output = args.output
    need(output.is_absolute() and not output.is_relative_to(HERE)
         and not HERE.is_relative_to(output), 'output_outside_execution')
    output.mkdir(exist_ok=False)
    dump(output / 'IDENTITIES_BEFORE.json', before)
    journal = (output / 'events.jsonl').open('x', encoding='utf-8')
    events, errors, io_errors, streams = [], [], [], []
    owner, after = None, None
    record = dict(schema='hepta.recursive-critic-residual.execution-result.v1', passed=False,
                  actual_child_exit=None, timed_out=None, science_called=False,
                  child_absolute_seconds=60, supervisor_seconds=90, retry=False)
    def emit(value):
        events.append(value)
        try:
            journal.write(json.dumps(value, allow_nan=False, separators=(',', ':')) + '\n')
            journal.flush(); os.fsync(journal.fileno())
        except BaseException:
            io_errors.append(traceback.format_exc())
    def terminate(signum, frame):
        raise RuntimeError('outer_received_signal_' + str(signum))
    old_term = signal.signal(signal.SIGTERM, terminate)
    try:
        owner = load_owner()(emit); owner.prepare()
        loc = frozen['locations']
        child_cache = Path(loc['child_cache'])
        need(not child_cache.exists() and not child_cache.is_symlink(), 'fresh_child_cache_absent')
        child_cache.mkdir()
        need(not io_errors and time.monotonic() < started + 10, 'launch_reserve_10s')
        command = [science['python']['resolved_path'], '-I', '-S', '-B', '-X',
                   'pycache_prefix=' + str(child_cache), str(Path(loc['science']) / 'qualify.py'),
                   '--output', str(output / 'science'), '--freeze-sha256', frozen['science_freeze']['sha256'],
                   '--publication', frozen['science_publication']['path'],
                   '--publication-sha256', frozen['science_publication']['sha256']]
        dump(output / 'CHILD_REQUEST.json', dict(argv=command, source_freeze_sha256=frozen['science_freeze']['sha256']))
        streams = [(output / name).open('xb') for name in ('stdout.bin', 'stderr.bin')]
        launch_clock = time.monotonic(); deadline = launch_clock + 60
        need(launch_clock < started + 10, 'launch_deadline_after_preparation')
        record.update(science_launch_clock=launch_clock, science_deadline=deadline)
        owner.launch(command, *streams); record['science_called'] = True
        need(not io_errors, 'launch_log_failure')
        timed = owner.wait_leader(max(0.0, deadline - time.monotonic()))
        record.update(timed_out=timed or time.monotonic() >= deadline,
                      owner_wait_timed_out=timed, wait_return_clock=time.monotonic())
    except BaseException:
        errors.append(traceback.format_exc())
    finally:
        if owner is not None and owner.process is not None:
            for phase, action in (('group', owner.terminate_group_once), ('wait', owner.reap_leader),
                                  ('adopted', owner.drain_adopted)):
                try:
                    value = action()
                    if phase == 'wait': record['actual_child_exit'] = value
                    if phase == 'adopted': record['cleanup'] = value
                except BaseException:
                    errors.append(phase + ': ' + traceback.format_exc())
        for stream in streams:
            for action in (stream.flush, lambda s=stream: os.fsync(s.fileno()), stream.close):
                try: action()
                except BaseException: io_errors.append(traceback.format_exc())
        try:
            after, _, _ = snapshot(args)
            need(before == after, 'fixed_sources_runtime_changed')
            dump(output / 'IDENTITIES_AFTER.json', after)
            inner = output / 'science'
            rows = inventory(inner)
            manifest = json.loads((inner / 'MANIFEST.json').read_text())
            need(manifest == {'files': [r for r in rows if r['path'] != 'MANIFEST.json']}, 'complete_child_manifest')
            result = json.loads((inner / 'RESULT.json').read_text())
            plan = json.loads((Path(frozen['locations']['science']) / 'PLAN.json').read_text())
            need(result['passed'] is True and (result['cases'], result['checks'], result['record_count']) == (8, 108, 116)
                 and result['work'] == plan['expected_work'] and result['inputs_before_after_equal'] is True
                 and result['error'] is None and result['io_errors'] == [] and result['failed_checks'] == [],
                 'child_result_contract')
            need(result['source_freeze_sha256'] == frozen['science_freeze']['sha256']
                 and result['publication_sha256'] == frozen['science_publication']['sha256'], 'child_origin')
            with (inner / 'records.jsonl').open() as stream:
                need(sum(1 for _ in stream) == 116, 'record_line_count')
            record['science_summary'] = {k: result[k] for k in ('cases', 'checks', 'record_count', 'work')}
            record['child_manifest'] = identity(inner / 'MANIFEST.json')
        except BaseException:
            errors.append(traceback.format_exc())
        emit(dict(event='collector_finishing', actual_child_exit=record['actual_child_exit']))
        for action in (journal.flush, lambda: os.fsync(journal.fileno()), journal.close):
            try: action()
            except BaseException: io_errors.append(traceback.format_exc())
        signal.signal(signal.SIGTERM, old_term)
        cleanup = record.get('cleanup', {})
        complete = cleanup.get('complete') is True and cleanup.get('final_waitid') == 'ECHILD' and cleanup.get('observed') == []
        record.update(events=events, errors=errors, io_errors=io_errors, source_before_after_equal=before == after,
                      child_logs_closed=all(s.closed for s in streams), cleanup_complete=complete,
                      elapsed_before_final_artifacts=time.monotonic() - started)
        record['passed'] = (record['actual_child_exit'] == 0 and record['timed_out'] is False
                            and complete and before == after and not errors and not io_errors
                            and time.monotonic() < started + 85)
        dump(output / 'RESULT.json', record)
        dump(output / 'MANIFEST.json', dict(files=inventory(output)))
    need(time.monotonic() < started + 85, 'deadline_before_stdout')
    print(json.dumps({k: record[k] for k in ('passed', 'actual_child_exit', 'timed_out', 'cleanup_complete')}), flush=True)
    need(time.monotonic() < started + 85, 'deadline_after_stdout')
    return 0 if record['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
