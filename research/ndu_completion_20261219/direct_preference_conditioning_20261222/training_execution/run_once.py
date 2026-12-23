"""One owned six-fit training run; real wait/ECHILD and external H exit required."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import sys
import time
import traceback
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
FILES = {'run_once.py', 'ownership.py', 'EXECUTION_PROTOCOL_ZH.md'}
TRAINING_FILES = {'train.py', 'training_identity.py', 'training_math.py', 'training_records.py',
                  'fit_training.py', 'TRAINING_PROTOCOL_ZH.md'}
OWNER_SHA = 'a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372'
THREADS = {'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1'}
ORDER = [(1103, 'preference_blind'), (1103, 'direct_preference'),
         (2207, 'direct_preference'), (2207, 'preference_blind'),
         (3301, 'preference_blind'), (3301, 'direct_preference')]


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def identity(path):
    raw = Path(path).read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def checked(path, expected):
    require(not path.is_symlink() and path.is_file(), 'ordinary pinned file')
    actual = identity(path)
    require(actual == {k: expected[k] for k in ('bytes', 'sha256')}, 'pinned bytes differ: '+str(path))
    return actual


def closed_tree(root, rows, extra=()):
    require(root.is_dir() and not root.is_symlink(), 'ordinary closed source root')
    paths = list(root.rglob('*'))
    require(all(not p.is_symlink() and (p.is_file() or p.is_dir()) for p in paths), 'no special source members')
    require({str(p.relative_to(root)) for p in paths if p.is_file()} == set(rows) | set(extra), 'exact closed tree')
    result = {}
    for name, row in rows.items():
        relative = PurePosixPath(name)
        require(not relative.is_absolute() and '..' not in relative.parts and str(relative) == name,
                'relative fixed member')
        result[str(root/name)] = checked(root/name, row)
    return result


def save(path, value):
    with path.open('xb') as stream:
        stream.write((json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)+'\n').encode())
        stream.flush(); os.fsync(stream.fileno())


def verify(args):
    require(args.freeze.resolve() == HERE/'EXECUTION_FREEZE.json' and not args.freeze.is_symlink(),
            'local execution freeze')
    require(identity(args.freeze)['sha256'] == args.freeze_sha256, 'execution freeze SHA')
    freeze = json.loads(args.freeze.read_text())
    require(freeze['schema'] == 'hepta.ndu.direct-preference.training-execution-freeze.v1'
            and set(freeze['files']) == FILES, 'execution freeze schema and inventory')
    before = closed_tree(HERE, freeze['files'], ('EXECUTION_FREEZE.json',))
    require(freeze['files']['ownership.py']['sha256'] == OWNER_SHA, 'unchanged reviewed Owner')
    require(identity(args.publication_receipt)['sha256'] == args.publication_receipt_sha256,
            'actual execution publication receipt SHA')
    publication = json.loads(args.publication_receipt.read_text())
    require(publication['schema'] == 'hepta.ndu.direct-preference.training-execution-publication.v1'
            and publication['commit'] == args.publication == publication['observed_commit']
            and publication['source_freeze_sha256'] == args.freeze_sha256
            and publication['all_content_equal'] is True and publication['all_git_blob_equal'] is True
            and publication['actual_ref_exit_code'] == 0, 'execution source actual readback')
    science = freeze['science']
    require(all(Path(science[k]).is_absolute() for k in ('source', 'publication_receipt')), 'absolute science paths')
    root = Path(science['source']); sf_path = root/'SOURCE_FREEZE.json'
    require(not sf_path.is_symlink() and identity(sf_path)['sha256'] == science['freeze_sha256'], 'training freeze SHA')
    sf = json.loads(sf_path.read_text())
    require(sf['schema'] == 'hepta.ndu.direct-preference.training-freeze.v1'
            and set(sf['files']) == TRAINING_FILES, 'six frozen training sources')
    before.update(closed_tree(root, sf['files'], ('SOURCE_FREEZE.json',)))
    name = 'direct_preference_owned_training_identity'
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, root/'training_identity.py')
        module = importlib.util.module_from_spec(spec); sys.modules[name] = module; spec.loader.exec_module(module)
    module = sys.modules[name]
    require(Path(module.__file__).resolve() == root/'training_identity.py', 'fixed pure metadata gate')
    science_args = SimpleNamespace(freeze=sf_path, freeze_sha256=science['freeze_sha256'],
        publication=science['publication'], publication_receipt=Path(science['publication_receipt']),
        publication_receipt_sha256=science['publication_receipt_sha256'])
    _, checked_inputs, _, _ = module.verify(science_args, root)
    before.update(checked_inputs)
    before[str(args.freeze)] = identity(args.freeze)
    before[str(args.publication_receipt)] = identity(args.publication_receipt)
    return freeze, before, sf


def main():
    parser = argparse.ArgumentParser()
    for name in ('freeze', 'publication-receipt', 'output'):
        parser.add_argument('--'+name, type=Path, required=True)
    for name in ('freeze-sha256', 'publication', 'publication-receipt-sha256'):
        parser.add_argument('--'+name, required=True)
    args = parser.parse_args()
    started = time.monotonic(); deadline = started+1850
    require(sys.flags.isolated and sys.flags.dont_write_bytecode and not sys.flags.optimize, 'fixed -I -B owner')
    require(all(os.environ.get(k) == v for k, v in THREADS.items()), 'fixed thread environment')
    freeze, before, sf = verify(args)
    output, science = args.output.resolve(), freeze['science']
    require(output == Path(freeze['output']) and not args.output.exists() and not args.output.is_symlink(),
            'fixed fresh output root')
    binding = sf['qualification']
    roots = [HERE, Path(science['source']), Path(binding['prior_freeze']).resolve().parent]
    roots += [Path(binding[k]).resolve() for k in ('adapter', 'base_core', 'source', 'upstream',
                                                  'run', 'execution', 'prior_run', 'prior_execution')]
    for source in roots:
        require(output != source and output not in source.parents and source not in output.parents, 'no output/source overlap')
    output.mkdir(parents=True)
    cache = output/'fresh_pycache'; cache.mkdir()
    errors, io_failures, events = [], [], []
    log = (output/'EVENTS.jsonl').open('x')
    def emit(event):
        events.append(event)
        try:
            log.write(json.dumps(event, sort_keys=True)+'\n'); log.flush(); os.fsync(log.fileno())
        except BaseException as exc:
            io_failures.append(type(exc).__name__)
    owner = None
    code = kernel_code = None
    timed_out, adopted, science_result = False, None, None
    command = [sys.executable, '-I', '-B', '-X', 'pycache_prefix='+str(cache),
        str(Path(science['source'])/'train.py'), '--freeze', str(Path(science['source'])/'SOURCE_FREEZE.json'),
        '--freeze-sha256', science['freeze_sha256'], '--publication', science['publication'],
        '--publication-receipt', science['publication_receipt'],
        '--publication-receipt-sha256', science['publication_receipt_sha256'], '--output', str(output/'science')]
    save(output/'BEFORE.json', before); save(output/'COMMAND.json', command)
    with (output/'stdout.log').open('xb') as stdout, (output/'stderr.log').open('xb') as stderr:
        try:
            spec = importlib.util.spec_from_file_location('direct_preference_fixed_owner', HERE/'ownership.py')
            module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
            owner = module.Owner(emit); owner.prepare()
            require(not io_failures and time.monotonic() < deadline, 'prelaunch log/deadline')
            owner.launch(command, stdout, stderr)
            require(not io_failures, 'launch event recorded')
            timed_out = owner.wait_leader(min(1820, max(0, deadline-time.monotonic())))
            if timed_out:
                owner.terminate_group_once(); owner.wait_leader(5)
            info = owner.observe_leader()
            require(info is not None, 'terminal leader observed before reap')
            kernel_code = info.si_status if info.si_code == os.CLD_EXITED else -info.si_status
            code = owner.reap_leader()
            require(code == kernel_code, 'Popen.wait agrees with kernel terminal')
        except BaseException as exc:
            errors.append(dict(type=type(exc).__name__, message=str(exc), traceback=traceback.format_exc()))
        finally:
            if owner is not None and owner.process is not None and not owner.reaped:
                try:
                    if not owner.group_attempted: owner.terminate_group_once()
                except BaseException as exc:
                    errors.append(dict(phase='owned_cleanup_signal', type=type(exc).__name__, message=str(exc)))
                try:
                    owner.wait_leader(5)
                    info = owner.observe_leader()
                    require(info is not None, 'cleanup observed terminal')
                    kernel_code = info.si_status if info.si_code == os.CLD_EXITED else -info.si_status
                    code = owner.reap_leader()
                    require(code == kernel_code, 'cleanup actual wait agrees')
                except BaseException as exc:
                    errors.append(dict(phase='owned_cleanup_wait', type=type(exc).__name__, message=str(exc)))
            if owner is not None and owner.reaped:
                try: adopted = owner.drain_adopted()
                except BaseException as exc:
                    errors.append(dict(phase='owned_drain', type=type(exc).__name__, message=str(exc)))
    after = None
    try:
        _, after, _ = verify(args)
        save(output/'AFTER.json', after)
        require(before == after, 'all fixed source/runtime/qualification bytes unchanged')
    except BaseException as exc:
        errors.append(dict(phase='identity_after', type=type(exc).__name__, message=str(exc)))
    try:
        manifest = json.loads((output/'science/MANIFEST.json').read_text())
        require(manifest['schema'] == 'hepta.ndu.direct-preference.training-outputs.v1', 'training output schema')
        closed_tree(output/'science', manifest['files'], ('MANIFEST.json',))
        science_result = json.loads((output/'science/RESULT.json').read_text())
        require(science_result['schema'] == 'hepta.ndu.direct-preference.training.v1'
                and science_result['source_freeze_sha256'] == science['freeze_sha256']
                and science_result['source_publication'] == science['publication'], 'training result binding')
        expected = dict(forward_attempts=11088, forward_completed=11088, reverse_attempts=10800,
                        reverse_completed=10800, body_steps=33264, optimizer_updates=1200)
        require(science_result['counts'] == expected and science_result['passed'] is True
                and not science_result['errors'] and not science_result['io_failures']
                and science_result['source_identity_before_after_equal'] is True
                and science_result['old_model_reruns'] == science_result['rng_calls'] == 0, 'complete six-fit work')
        fits = science_result['completed_fits']
        require([(f['seed'], f['arm']) for f in fits] == ORDER
                and all(f['completed'] is True and f['actual_updates'] == 200 and not f['errors'] for f in fits),
                'six fixed fits in AB/BA/AB order')
        require(science_result['plan']['steps'] == 200 and science_result['plan']['fits'] == 6
                and science_result['plan']['train_points'] == 9 and science_result['plan']['development_points'] == 15
                and science_result['qualification_gate']['difference_comparisons'] == 894, 'fixed plan and actual qualification')
        for seed, arm in ORDER:
            for suffix in ('.json', '.npz'):
                require('FIT_'+str(seed)+'_'+arm+suffix in manifest['files'], 'all checkpoint trajectories preserved')
    except BaseException as exc:
        errors.append(dict(phase='scientific_outputs', type=type(exc).__name__, message=str(exc)))
    emit(dict(event='outer_final', kernel_code=kernel_code, actual_popen_wait=code,
              timed_out=timed_out, adopted=adopted, errors=errors, io_failures=list(io_failures)))
    try:
        log.flush(); os.fsync(log.fileno()); log.close()
    except BaseException as exc: io_failures.append(type(exc).__name__)
    passed = bool(code == kernel_code == 0 and not timed_out and not errors and not io_failures
                  and adopted is not None and adopted['complete'] is True and adopted['final_waitid'] == 'ECHILD'
                  and adopted['observed'] == [] and before == after and time.monotonic() < deadline)
    result = dict(schema='hepta.ndu.direct-preference.training-execution.v1', passed=passed,
        actual_popen_wait=code, kernel_terminal_code=kernel_code, timed_out=timed_out, adopted=adopted,
        errors=errors, io_failures=io_failures, events=len(events), source_before_after_equal=before == after,
        science_result=science_result, source_freeze_sha256=args.freeze_sha256, source_publication=args.publication,
        elapsed_to_result_seconds=time.monotonic()-started, outer_OS_exit_requires_external_tool_receipt=True)
    save(output/'RESULT.json', result)
    save(output/'MANIFEST.json', dict(schema='hepta.ndu.direct-preference.training-execution-outputs.v1',
        files={str(p.relative_to(output)): identity(p) for p in sorted(output.rglob('*')) if p.is_file()}))
    require(time.monotonic() < deadline, 'final closure stayed within outer deadline')
    print(json.dumps(dict(passed=passed, actual_popen_wait=code, timed_out=timed_out), sort_keys=True), flush=True)
    raise SystemExit(0 if passed else 1)


if __name__ == '__main__':
    main()
