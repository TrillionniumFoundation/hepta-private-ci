"""Six fixed fits, admitted only by a closed actual 894-comparison qualification."""
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
FILES = {'train.py', 'training_identity.py', 'training_math.py', 'training_records.py',
         'fit_training.py', 'TRAINING_PROTOCOL_ZH.md'}
THREADS = {'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1'}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def save(path, value):
    with path.open('xb') as stream:
        stream.write((json.dumps(value, sort_keys=True, allow_nan=False)+'\n').encode())
        stream.flush(); os.fsync(stream.fileno())


def verifier(args):
    require(args.freeze.resolve() == HERE/'SOURCE_FREEZE.json' and not args.freeze.is_symlink(), 'local training freeze')
    raw = args.freeze.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == args.freeze_sha256, 'fixed training freeze bytes')
    frozen = json.loads(raw)
    require(set(frozen['files']) == FILES and {p.name for p in HERE.iterdir()} == FILES | {'SOURCE_FREEZE.json'},
            'closed training directory before import')
    for name, row in frozen['files'].items():
        p = HERE/name
        require(p.is_file() and not p.is_symlink(), 'ordinary training source')
        data = p.read_bytes()
        require(dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest()) == row, 'training source pin')
    require('training_identity' not in sys.modules, 'fresh provenance module')
    sys.path.insert(0, str(HERE))
    module = importlib.import_module('training_identity')
    require(Path(module.__file__).resolve() == HERE/'training_identity.py', 'fixed provenance module')
    return module, frozen


def load_science(frozen, science):
    binding = frozen['qualification']
    prior = sys.modules['direct_preference_training_qualified_identity']
    upstream, core, adapter = (Path(binding[k]) for k in ('upstream', 'base_core', 'adapter'))
    qroot = Path(binding['source'])
    expected = {name: upstream/relative for name, relative in prior.UPSTREAM.items()}
    expected.update({name[:-3]: core/name for name in prior.CORE if name.endswith('.py')})
    expected.update(preference_portfolio=adapter/'preference_portfolio.py',
                    qualification_records=qroot/'qualification_records.py')
    expected.update({name: HERE/(name+'.py') for name in ('training_math', 'training_records', 'fit_training')})
    require(not any(name in sys.modules for name in (*expected, 'numpy', 'scipy', 'mpmath')), 'fresh numerical graph')
    sys.path[:0] = list(dict.fromkeys([str(HERE), str(adapter), str(core), str(qroot)]
                                     + sorted({str(p.parent) for p in expected.values()})))
    modules = {name: importlib.import_module(name) for name in
               ('closed_loop', 'preference_portfolio', 'training_records', 'training_math', 'fit_training')}
    for name, path in expected.items():
        require(name in sys.modules and Path(sys.modules[name].__file__).resolve() == path.resolve(),
                'fixed numerical import: '+name)
    for name, row in science['runtime']['packages'].items():
        module = importlib.import_module(name)
        require(Path(module.__file__).resolve() == Path(row['entry']['path']).resolve()
                and module.__version__ == row['version'], 'actual package entry/version: '+name)
    return modules


def main():
    parser = argparse.ArgumentParser()
    for name in ('freeze', 'publication-receipt', 'output'):
        parser.add_argument('--'+name, type=Path, required=True)
    for name in ('freeze-sha256', 'publication', 'publication-receipt-sha256'):
        parser.add_argument('--'+name, required=True)
    args = parser.parse_args()
    started, cpu_started = time.monotonic(), time.process_time()
    deadline = started+1800
    require(sys.flags.isolated and sys.flags.dont_write_bytecode and not sys.flags.optimize, 'isolated -I -B')
    require(sys.pycache_prefix is not None and Path(sys.pycache_prefix).is_dir()
            and not list(Path(sys.pycache_prefix).rglob('*')), 'new empty external bytecode cache')
    require(all(os.environ.get(k) == v for k, v in THREADS.items()), 'single-thread BLAS')
    identity, frozen = verifier(args)
    output = args.output.resolve()
    binding = frozen['qualification']
    roots = [HERE] + [Path(binding[k]) for k in ('adapter', 'base_core', 'upstream', 'source', 'run', 'execution',
                                               'prior_run', 'prior_execution')]
    roots += [Path(binding['prior_freeze']).parent]
    for source in roots:
        root = source.resolve()
        require(output != root and output not in root.parents and root not in output.parents, 'disjoint fresh output')
    require(not args.output.exists() and not args.output.is_symlink(), 'create-only output')
    output.mkdir(parents=True)
    before = after = records = modules = model = parameters = gate = plan = None
    errors, fits, complete, current_fit = [], [], False, None
    try:
        frozen, before, science, gate = identity.verify(args, HERE)
        save(output/'IDENTITY_BEFORE.json', before)
        save(output/'QUALIFICATION_GATE.json', gate)
        modules = load_science(frozen, science)
        math_module = modules['training_math']; plan = math_module.PLAN
        records = modules['training_records'].Records(output, deadline)
        train_points, development_points = math_module.grids()
        points = dict(training=train_points, development=development_points)
        initials = {}
        for ordinal, seed in enumerate(math_module.SEEDS):
            order = math_module.ARMS if ordinal != 1 else tuple(reversed(math_module.ARMS))
            for arm in order:
                records.clock()
                fit_started, fit_cpu = time.monotonic(), time.process_time()
                current_fit = dict(seed=seed, arm=arm)
                model = modules['preference_portfolio'].DirectPreferencePortfolio(
                    modules['closed_loop'].ClosedLoop(input_size=5, bins=16, delay_bins=4))
                parameters = math_module.initialize(model, seed)
                initial = {k: math_module.digest(v) for k, v in parameters.items()}
                if seed not in initials:
                    initials[seed] = initial
                require(initial == initials[seed], 'paired identical 134 initial parameter bytes')
                records.models[str(seed)+'_'+arm] = model
                records.emit(dict(event='fit_launch', **current_fit, initial_parameters=initial,
                                  active_scalars=131 if arm == 'preference_blind' else 134,
                                  order_index=len(fits), internal_objective_only=True))
                result = modules['fit_training'].run_fit(model, parameters, seed, arm, points, records,
                    fit_started, fit_cpu, time.monotonic()-fit_started)
                fits.append(result)
        tables = modules['fit_training'].comparisons(fits)
        save(output/'COMPARISONS.json', tables)
        expected = dict(forward_attempts=11088, forward_completed=11088, reverse_attempts=10800,
                        reverse_completed=10800, body_steps=33264, optimizer_updates=1200)
        require(records.stats == expected and len(fits) == 6, 'complete fixed fits/updates/work')
        require(not list(Path(sys.pycache_prefix).rglob('*')), 'no bytecode written')
        records.clock(); complete = True
    except BaseException as exc:
        errors.append(dict(type=type(exc).__name__, message=str(exc), traceback=traceback.format_exc(), fit=current_fit))
    finally:
        if records is not None and not complete:
            for phase, operation in (('partial_call', records.save_partial),
                    ('partial_parameters', lambda: modules['training_records'].save_tree(output, 'PARTIAL_PARAMETERS',
                        dict(fit=current_fit, parameters=parameters)))):
                try:
                    operation()
                except BaseException as exc:
                    errors.append(dict(phase=phase, type=type(exc).__name__, message=str(exc)))
        try:
            _, after, _, _ = identity.verify(args, HERE)
            save(output/'IDENTITY_AFTER.json', after)
            require(before is not None and before == after, 'all training/source/runtime/qualification identities unchanged')
        except BaseException as exc:
            errors.append(dict(phase='identity_after', type=type(exc).__name__, message=str(exc)))
        if records is not None:
            for phase, operation in (('final_event', lambda: records.emit(dict(event='training_final',
                                      complete=complete, errors=errors, counts=records.stats))), ('close', records.close)):
                try:
                    operation()
                except BaseException as exc:
                    errors.append(dict(phase=phase, type=type(exc).__name__, message=str(exc)))
    if time.monotonic() >= deadline:
        errors.append(dict(phase='final_deadline', type='TimeoutError', message='1800-second internal deadline exhausted'))
    passed = bool(complete and not errors and records is not None and not records.io_failures and before == after)
    result = dict(schema='hepta.ndu.direct-preference.training.v1', passed=passed, plan=plan, completed_fits=fits,
                  counts={} if records is None else records.stats, errors=errors,
                  io_failures=[] if records is None else records.io_failures,
                  completed_forward_work={} if records is None else records.work,
                  completed_reverse_work={} if records is None else records.reverse_work,
                  body_counters={} if records is None else records.body_counters(), qualification_gate=gate,
                  source_freeze_sha256=args.freeze_sha256, source_publication=args.publication,
                  source_identity_before_after_equal=before is not None and before == after,
                  main_wall_seconds=time.monotonic()-started, main_cpu_seconds=time.process_time()-cpu_started,
                  process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  timing_scope='main including imports, admission, fit checkpoints and close; excludes process start and top stdlib imports',
                  metrics_scope='finite predeclared development grids; both arms optimize internal affine J',
                  old_model_reruns=0, rng_calls=0)
    save(output/'RESULT.json', result)
    if errors:
        save(output/'FIRST_FAILURE.json', errors[0])
    save(output/'MANIFEST.json', dict(schema='hepta.ndu.direct-preference.training-outputs.v1',
         files={str(p.relative_to(output)): identity.identity(p) for p in sorted(output.rglob('*')) if p.is_file()}))
    require(time.monotonic() < deadline, 'final training evidence stayed within deadline')
    print(json.dumps(dict(passed=passed, completed_fits=len(fits),
                         optimizer_updates=0 if records is None else records.stats['optimizer_updates'])), flush=True)
    raise SystemExit(0 if passed else 1)


if __name__ == '__main__':
    main()
