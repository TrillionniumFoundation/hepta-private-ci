"""One bounded runtime metadata observation; no model, compiler invocation or optimizer call."""
from pathlib import Path
import importlib, json, os, resource, signal, sys, time


def main():
    start, cpu = time.monotonic(), time.process_time()
    resource.setrlimit(resource.RLIMIT_AS, (2*1024**3, 2*1024**3))
    resource.setrlimit(resource.RLIMIT_CPU, (20, 21))
    signal.alarm(30)
    root = Path(__file__).resolve().parents[1]
    old = Path('/home/agent/wsp_literature_deliveries_20261220/inherited_inputs/quantization_event_recovered/event')
    sys.path.insert(0, str(root/'source'))
    from bound_io import need, identity, read_pin, canonical
    freeze = json.loads((old/'public/SOURCE_FREEZE.json').read_text())
    for name, expected in freeze['files'].items():
        read_pin(dict(expected, path=str(old/'public'/name)))
    sys.path.insert(1, str(old/'public'))
    for k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS',
              'VECLIB_MAXIMUM_THREADS', 'BLIS_NUM_THREADS'):
        os.environ[k] = '1'
    need(0 in os.sched_getaffinity(0), 'CPU0 permitted')
    os.sched_setaffinity(0, {0})
    import numpy as np
    import scipy
    import scipy.optimize
    import fractions
    from validation_support import numeric_profile
    from run_linf_lp import bind_solver_runtime
    observed = numeric_profile(np, scipy)
    need(observed == json.loads((old/'public/NUMERIC_PROFILE_FROZEN.json').read_text()), 'actual original numeric profile')
    solver = bind_solver_runtime(old/'public', old)
    names = ['numpy', 'scipy', 'numpy._core._multiarray_umath', 'numpy.lib.format',
             'scipy.optimize._linprog', 'scipy.optimize._linprog_highs', 'scipy.optimize._linprog_util',
             'scipy.optimize._highspy._highs_wrapper', 'scipy.optimize._highspy._core',
             'fractions', 'gzip', 'zipfile', 'zlib', '_ctypes', 'math']
    origins = {name: str(Path(importlib.import_module(name).__file__).resolve()) for name in names}
    files = {name: identity(path) for name, path in origins.items()}
    files['python_executable'] = identity(Path(sys.executable).resolve())
    raw_maps = Path('/proc/self/maps').read_bytes()
    need(len(raw_maps) <= 1024**2, 'bounded mapped image metadata')
    for basename in ('libc.so.6', 'libm.so.6'):
        matches = {line.split()[-1].decode() for line in raw_maps.splitlines()
                   if len(line.split()) >= 6 and line.split()[-1].decode().endswith('/'+basename)}
        need(len(matches) == 1, 'one actual mapped '+basename)
        files[basename] = identity(next(iter(matches)))
    profile = {'schema': 'wsp.q147.actual-numeric-metadata.v1',
        'python_executable': str(Path(sys.executable).resolve()), 'python_version': sys.version,
        'fractions_origin': str(Path(fractions.__file__).resolve()),
        'original_numeric_profile': observed, 'module_origins': origins, 'files': files,
        'inherited_actual_solver_binding': solver,
        'scope': 'Actual Python/Fraction/array decoder/libc/libm and selected numeric/solver implementation identities plus original NumPy/SciPy/BLAS/FENV profile; not complete operating-system or every mapped-module attestation.',
        'model_calls': 0, 'optimizer_calls': 0, 'problem_or_checkpoint_reads': 0,
        'world_generation_or_scientific_RNG_calls': 0,
        'framework_import_events': 1, 'runtime_metadata_observation_only': True,
        'max_RSS_bytes': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
        'wall_seconds_before_receipt': time.monotonic()-start,
        'CPU_seconds_before_receipt': time.process_time()-cpu}
    destination = root/'preparation/OBSERVED_RUNTIME_PROFILE_R1.json'
    raw = canonical(profile)
    with destination.open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    need(destination.read_bytes() == raw, 'metadata receipt readback')
    signal.alarm(0)
    print(json.dumps({'status': 'METADATA_ONLY_MATCH', 'profile': identity(destination),
                      'files': len(files), 'max_RSS_bytes': profile['max_RSS_bytes'],
                      'CPU_seconds': profile['CPU_seconds_before_receipt'],
                      'wall_seconds': profile['wall_seconds_before_receipt'], 'science_calls': 0}, sort_keys=True))


if __name__ == '__main__':
    main()
