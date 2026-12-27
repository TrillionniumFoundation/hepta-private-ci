"""Identity/resource bookkeeping for two exact upstream entry points; no model code."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import sysconfig
import time
import traceback


def identity(path):
    h, size = hashlib.sha256(), 0
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(65536), b''):
            h.update(block); size += len(block)
    return {'bytes':size,'sha256':h.hexdigest()}


def checked(record):
    path = Path(record['path'])
    assert path.is_file() and not path.is_symlink(), str(path)
    assert identity(path) == {k:record[k] for k in ('bytes','sha256')}, str(path)
    return path.read_bytes()


def write_json(path, value):
    with Path(path).open('x',encoding='utf-8') as f:
        json.dump(value,f,indent=2,sort_keys=True,allow_nan=False); f.write('\n')
    return identity(path)


def tree(root):
    root = Path(root)
    result = {}
    for base, dirs, files in os.walk(root,followlinks=False):
        for name in list(dirs)+files:
            path = Path(base)/name; relative = path.relative_to(root).as_posix()
            if path.is_symlink():
                assert path.resolve().is_relative_to(root.resolve())
                result[relative] = {'symlink':os.readlink(path)}
            elif path.is_file():
                result[relative] = identity(path)
    return result


def startup(expected):
    assert sys.flags.isolated and sys.flags.dont_write_bytecode and not sys.flags.no_site
    assert sys.flags.optimize == 0
    assert 'usercustomize' not in sys.modules and 'apport_python_hook' not in sys.modules
    module = sys.modules['sitecustomize']; path = Path(module.__file__)
    assert str(path) == expected['path'] and module.__spec__.origin == str(path)
    assert path.is_symlink() and str(path.resolve()) == expected['resolved']
    assert identity(path) == {k:expected[k] for k in ('bytes','sha256')}
    return {'path':str(path),'resolved':str(path.resolve()),**identity(path)}


def inputs(req):
    expected = {}
    for record in req['bindings'].values():
        checked(record); expected[record['path']] = {k:record[k] for k in ('bytes','sha256')}
    source = json.loads(checked(req['source_manifest']))
    assert len(source) == req['source_file_count']
    expected[req['source_manifest']['path']] = {k:req['source_manifest'][k] for k in ('bytes','sha256')}
    for relative, record in source.items():
        expected[str(Path(req['source_root'])/relative)] = {k:record[k] for k in ('bytes','sha256')}
    for manifest in req['input_manifests']:
        data = json.loads(checked(manifest))
        expected[manifest['path']] = {k:manifest[k] for k in ('bytes','sha256')}
        for record in data['records']:
            expected[str(Path(manifest['payload_root'])/record['path'])] = {k:record[k] for k in ('bytes','sha256')}
    for path, record in expected.items():
        checked({'path':path,**record})
    return expected


def seal_private_environment(root):
    """Only the task's new venv; normal startup is preserved. Not a security sandbox."""
    root = Path(root); changes = {}
    for base, dirs, files in os.walk(root,topdown=False,followlinks=False):
        for name in files:
            path = Path(base)/name
            if path.is_symlink(): continue
            old = stat.S_IMODE(path.stat().st_mode); new = 0o555 if old & 0o111 else 0o444
            os.chmod(path,new); changes[path.relative_to(root).as_posix()] = [old,new]
        for name in dirs:
            path = Path(base)/name
            if not path.is_symlink():
                old = stat.S_IMODE(path.stat().st_mode); os.chmod(path,0o555)
                changes[path.relative_to(root).as_posix()] = [old,0o555]
    old = stat.S_IMODE(root.stat().st_mode); os.chmod(root,0o555); changes['.'] = [old,0o555]
    return changes


def loaded_inventory(req):
    package = req['package']; source_root = Path(req['source_root']).resolve()
    site = Path(req['environment_root'])/'lib/python3.14/site-packages'
    source = json.loads(checked(req['source_manifest']))
    wheel = json.loads(checked(req['bindings']['installed_payloads']))
    modules = {}
    for name, module in sorted(sys.modules.items()):
        if not (name == package or name.startswith(package+'.') or name == 'numpy' or name.startswith('numpy.')): continue
        filename = getattr(module,'__file__',None)
        if not filename: continue
        path = Path(filename).resolve()
        if name == 'numpy' or name.startswith('numpy.'):
            pin = wheel[path.relative_to(site.resolve()).as_posix()]
        else:
            pin = source[path.relative_to(source_root).as_posix()]
        actual = identity(path); assert actual == {k:pin[k] for k in ('bytes','sha256')}
        modules[name] = {'path':str(path),**actual}
    assert 'numpy' in modules and sys.modules['numpy'].__version__ == '2.5.4'
    assert any(n == package or n.startswith(package+'.') for n in modules)
    assert not any(n.split('.')[0] in ('torch','jax','scipy','huggingface_hub') for n in sys.modules)
    libraries = {}
    for line in Path('/proc/self/maps').read_text().splitlines():
        fields = line.split(None,5)
        if len(fields)!=6 or not fields[5].startswith('/'): continue
        if 'numpy' not in fields[5] and 'openblas' not in fields[5]: continue
        assert not fields[5].endswith(' (deleted)')
        path = Path(fields[5]).resolve(); relative = path.relative_to(site.resolve()).as_posix()
        if str(path) in libraries: continue
        actual = identity(path); assert actual == wheel[relative]
        libraries[str(path)] = actual
    assert any('openblas' in p for p in libraries)
    return {'modules':modules,'actual_loaded_native_libraries':libraries,
            'requested_threads':{k:os.environ.get(k) for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS')},
            'actual_threadpool_size_measured':False}


def timeout(signum, frame):
    raise TimeoutError('reviewed reproduction alarm')


def execute(request_path, entry_path, operation):
    request_path = Path(request_path); raw_request = request_path.read_bytes(); req = json.loads(raw_request)
    assert req['reviewed_execution_authorized'] is True
    assert identity(entry_path) == req['entry'] and identity(__file__) == req['guard']
    assert list(sys.version_info[:3]) == [3,14,4]
    assert sysconfig.get_config_var('SOABI') == req['interpreter_abi']
    assert not sysconfig.get_config_var('Py_GIL_DISABLED')
    assert identity(Path(sys.executable).resolve()) == req['interpreter']
    assert Path(sys.prefix).resolve() == Path(req['environment_root']).resolve()
    assert set(sys.path) == set(req['allowed_sys_path'])
    assert 'numpy' not in sys.modules and req['package'] not in sys.modules
    import importlib.metadata
    assert {d.metadata['Name'].lower() for d in importlib.metadata.distributions()} == {'numpy'}
    assert importlib.metadata.version('numpy') == '2.5.4'
    limits = req['limits']
    resource.setrlimit(resource.RLIMIT_CPU,(limits['cpu_soft_seconds'],limits['cpu_hard_seconds']))
    resource.setrlimit(resource.RLIMIT_AS,(limits['as_bytes'],limits['as_bytes']))
    resource.setrlimit(resource.RLIMIT_FSIZE,(limits['output_total_bytes'],limits['output_total_bytes']))
    signal.signal(signal.SIGALRM,timeout); signal.alarm(limits['alarm_seconds'])
    out = Path(req['output']); out.mkdir(parents=True,exist_ok=False)
    t0,c0 = time.monotonic(),time.process_time()
    result = {'status':'started','scope':req['scope'],'upstream_operation_entered':False,
              'external_llm_calls':0,'entry':req['entry'],'guard':req['guard'],
              'request_sha256':hashlib.sha256(raw_request).hexdigest()}
    before = env_before = None
    try:
        result['startup_before'] = startup(req['startup_module'])
        before = inputs(req)
        ready = json.loads(checked(req['bindings']['environment_result']))
        terminal = json.loads(checked(req['bindings']['environment_terminal']))
        assert ready['status']=='prepared_private_numpy_environment_no_model'
        assert ready['source_and_inputs_before_after_equal'] and ready['environment_before_after_equal']
        assert terminal['state']=='succeeded' and terminal['exit_code']==0
        assert terminal['output_complete'] and terminal['output_durable'] and terminal['terminal_publication_confirmed']
        expected_env = json.loads(checked(req['bindings']['environment_inventory']))
        assert tree(req['environment_root']) == expected_env
        if req['seal_private_environment_permissions']:
            result['permission_seal'] = write_json(out/'PERMISSION_SEAL.private.json',seal_private_environment(req['environment_root']))
        env_before = tree(req['environment_root']); assert env_before == expected_env
        result['source_inputs_before'] = write_json(out/'SOURCE_INPUTS_BEFORE.private.json',before)
        result['environment_before'] = write_json(out/'ENVIRONMENT_BEFORE.private.json',env_before)
        for name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
            assert os.environ.get(name) == str(req['threads'])
        sys.path.insert(0,req['source_root'])
        result['upstream_operation_entered'] = True
        official_t0,official_c0 = time.monotonic(),time.process_time()
        result['official'] = operation(req,out)
        result['official_entry_wall_seconds'] = time.monotonic()-official_t0
        result['official_entry_parent_cpu_seconds'] = time.process_time()-official_c0
        result['loaded_inventory'] = write_json(out/'LOADED_INVENTORY.private.json',loaded_inventory(req))
        result['status'] = 'completed_exact_upstream_entry'
    except BaseException as exc:
        result['status'] = 'failed_upstream_reproduction'
        result['error'] = type(exc).__name__+': '+str(exc); result['traceback'] = traceback.format_exc()
    finally:
        signal.alarm(0)
        try:
            after = inputs(req); assert before is not None and before == after
            assert request_path.read_bytes() == raw_request
            assert identity(entry_path) == req['entry'] and identity(__file__) == req['guard']
            assert identity(Path(sys.executable).resolve()) == req['interpreter']
            assert startup(req['startup_module']) == result['startup_before']
            env_after = tree(req['environment_root']); assert env_before is not None and env_before == env_after
            result['source_inputs_after'] = write_json(out/'SOURCE_INPUTS_AFTER.private.json',after)
            result['environment_after'] = write_json(out/'ENVIRONMENT_AFTER.private.json',env_after)
            result['source_inputs_environment_after_equal'] = True
        except BaseException as exc:
            result['status'] = 'failed_after_gate'; result['after_error'] = type(exc).__name__+': '+str(exc)
        outputs = tree(out); total = sum(v.get('bytes',0) for v in outputs.values())
        if total > limits['output_total_bytes']: result['status'] = 'failed_output_size_gate'
        result['output_manifest'] = write_json(out/'OUTPUT_MANIFEST.private.json',outputs)
        result['output_bytes_before_result'] = total
        result['wall_seconds'] = time.monotonic()-t0; result['parent_cpu_seconds'] = time.process_time()-c0
        children = resource.getrusage(resource.RUSAGE_CHILDREN)
        result['children_cpu_seconds'] = children.ru_utime+children.ru_stime
        result['parent_max_rss_kib'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result['child_max_rss_kib'] = children.ru_maxrss
        result['rss_scope'] = 'Separate process maxima, not simultaneous process-group peak.'
        result['rlimits'] = {'cpu':resource.getrlimit(resource.RLIMIT_CPU),'as':resource.getrlimit(resource.RLIMIT_AS)}
        result['requested_cgroup_limits_not_live_measurement'] = True
        receipt = write_json(out/'RESULT.json',result)
        print(json.dumps({'status':result['status'],'result':receipt,'external_llm_calls':0}),flush=True)
    return 0 if result['status']=='completed_exact_upstream_entry' else 1
