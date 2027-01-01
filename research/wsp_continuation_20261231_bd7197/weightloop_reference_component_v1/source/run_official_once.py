"""Single use observer for two unchanged upstream unittest methods."""
import os, sys, time, json, hashlib, resource, signal
from pathlib import Path

START=time.monotonic()
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'run_once'
EXPECTED_TESTS=[
 'test_analytic_fit_changes_only_authorized_native_coordinate',
 'test_adam_fit_changes_only_authorized_native_coordinate',
]
THREAD_KEYS=('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS',
 'NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS')

def write_json(path,obj):
    data=(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with path.open('xb') as f:
        f.write(data);f.flush();os.fsync(f.fileno())
    return {'path':str(path.relative_to(ROOT)),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}

def descriptor(p):
    b=p.read_bytes()
    return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}

def main():
    os.sched_setaffinity(0,{0})
    resource.setrlimit(resource.RLIMIT_AS,(1073741824,1073741824))
    resource.setrlimit(resource.RLIMIT_CPU,(15,16))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    if any(os.environ.get(k)!='1' for k in THREAD_KEYS):raise RuntimeError('THREAD_IDENTITY')
    freeze=json.loads((ROOT/'SOURCE_FREEZE.json').read_text())
    for path,expected in freeze['files'].items():
        if descriptor(ROOT/path)!=expected:raise RuntimeError('SOURCE_IDENTITY:'+path)
    import importlib.util
    import unittest
    spec=importlib.util.spec_from_file_location('weightloop_official_static_tests',
        ROOT/'official/tests/test_static_reference.py')
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    test_cls=module.StaticFitTests
    original_setup=test_cls.setUpClass.__func__
    fit_attempts=[]
    fit_returns=[]
    def observed_setup(cls):
        original_setup(cls)
        original_fit=cls.program.fit
        def observed_fit(*args,**kwargs):
            i=len(fit_attempts)
            if i>=2:raise RuntimeError('EXTRA_FIT_ATTEMPT')
            intent={'call_index':i,'optimizer_argument':kwargs.get('optimizer','lbfgs'),
                'input_shapes':[list(x.shape) if hasattr(x,'shape') else None for x in args[:8]],
                'original_w0':args[2].tolist(),'indices':args[6].tolist(),
                'max_iterations_argument':kwargs.get('max_iterations',80)}
            fit_attempts.append(intent)
            write_json(OUT/('FIT_%02d_INTENT.json'%i),intent)
            value=original_fit(*args,**kwargs)
            parameters,report=value
            record={'call_index':i,'optimizer_argument':kwargs.get('optimizer','lbfgs'),
                'parameters':parameters.tolist(),'parameters_dtype':str(parameters.dtype),
                'parameters_shape':list(parameters.shape),
                'parameters_bytes_hex':parameters.tobytes(order='C').hex(),
                'report':report,'returned_w0':args[2].tolist()}
            fit_returns.append(record)
            write_json(OUT/('FIT_%02d_RETURN.json'%i),record)
            return value
        cls.program.fit=observed_fit
    test_cls.setUpClass=classmethod(observed_setup)
    suite=unittest.TestSuite(test_cls(name) for name in EXPECTED_TESTS)
    completed=unittest.TextTestRunner(verbosity=2).run(suite)
    checks={}
    for path,expected in freeze['files'].items():checks[path]=(descriptor(ROOT/path)==expected)
    passed=(completed.wasSuccessful() and completed.testsRun==2 and
        len(completed.skipped)==0 and len(fit_attempts)==2 and len(fit_returns)==2
        and all(checks.values()))
    result={'schema':'weightloop.official-static-component-result.v1',
        'status':'completed' if passed else 'failed',
        'official_commit':'cbd76b57e6ecfc0be0fda3c797146cb06e82f7be',
        'tests_scheduled':EXPECTED_TESTS,'tests_run':completed.testsRun,
        'tests_skipped':len(completed.skipped),'test_failures':len(completed.failures),
        'test_errors':len(completed.errors),
        'fit_calls_attempted':len(fit_attempts),'fit_calls_returned':len(fit_returns),
        'fit_returns':fit_returns,'source_identity_after':checks,
        'resource':{'cpu_affinity':sorted(os.sched_getaffinity(0)),
            'rlimit_as':list(resource.getrlimit(resource.RLIMIT_AS)),
            'rlimit_cpu':list(resource.getrlimit(resource.RLIMIT_CPU)),
            'threads_environment':{k:os.environ[k] for k in THREAD_KEYS},
            'ru_maxrss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            'user_cpu_s':resource.getrusage(resource.RUSAGE_SELF).ru_utime,
            'system_cpu_s':resource.getrusage(resource.RUSAGE_SELF).ru_stime},
        'environment':{'python':sys.version,'executable':sys.executable,
            'numpy':sys.modules['numpy'].__version__,'scipy':sys.modules['scipy'].__version__},
        'worker_elapsed_before_result_write_s':time.monotonic()-START,
        'scope':'two official synthetic tests only; not full scientific checkpoints or Hepta model quality',
        'counter_semantics':{
            'analytic_optimizer_steps': 'upstream reports one linear solve as optimizer_steps=1',
            'gradient_values':'upstream fun computes gradient vectors in both branches',
            'adam_budget':'the sole official Adam test uses the unchanged default max_iterations=80',
            'iteration_replays':0,'extra_cases':0}}
    result_desc=write_json(OUT/'RESULT.json',result)
    terminal={'schema':'weightloop.official-static-component-worker-terminal.v1',
        'exit_code':0 if passed else 1,'result':result_desc,
        'elapsed_after_result_fsync_s':time.monotonic()-START}
    write_json(OUT/'WORKER_TERMINAL.json',terminal)
    print(json.dumps(terminal,sort_keys=True),flush=True)
    return terminal['exit_code']

if __name__=='__main__':
    try:code=main()
    except BaseException as e:
        import traceback
        traceback.print_exc()
        failure={'schema':'weightloop.official-static-component-worker-failure.v1',
            'error_type':type(e).__name__,'error':str(e),
            'elapsed_before_failure_write_s':time.monotonic()-START}
        try:write_json(OUT/'WORKER_FAILURE.json',failure)
        except BaseException:pass
        code=1
    raise SystemExit(code)
