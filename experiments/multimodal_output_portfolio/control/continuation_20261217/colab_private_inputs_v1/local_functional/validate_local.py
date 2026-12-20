#!/usr/bin/env python3
"""Bounded cooperative local correctness test; no cloud/SDK/auth/network calls.

Frozen product files are read, not patched. The mock supplies only filesystem
transport and synthetic inventory. The three benign task children are real
local processes started by the actual old/new remote runners.
"""
from __future__ import annotations
import ast
from contextlib import redirect_stdout
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import stat
import sys
import time
import traceback
import types
import uuid

ROOT = Path(__file__).resolve().parent
PACKAGE = ROOT.parent / 'colab_private_inputs_v1'
POST, PRE = PACKAGE / 'postimage', PACKAGE / 'preimage'
OUT = ROOT / 'actual_v2'
CHECKS, EVENTS, DETAILS = [], [], {}
START = time.monotonic()
AST_FILES = ('account_launcher.py', 'bootstrap_fixed.py', 'colab_private_protocol.py',
             'hepta_colab.py', 'hepta_compute_adoption.py', 'hepta_compute_base.py',
             'release_dispatcher.py', 'remote_runner.py')
EMAIL = 'local-fixture@example.invalid'
TASK = 'colab-private-local-functional-v1'
REMOTE = Path('/content') / ('hepta-local-only-' + uuid.uuid4().hex)
CONTENT_CREATED = False

def sha(body):
    return hashlib.sha256(body).hexdigest()

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()

def save(name, value):
    path = OUT / name
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    body = value if isinstance(value, bytes) else json.dumps(value, indent=2, sort_keys=True).encode() + b'\n'
    with path.open('xb') as stream:
        stream.write(body)
    os.chmod(path, 0o600)
    return path

def check(name, actual, expected=True):
    ok = actual == expected
    CHECKS.append({'name': name, 'passed': ok, 'actual': actual, 'expected': expected})
    if not ok:
        raise AssertionError(name)

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module

class NoCloudImports:
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'colab_cli', 'google', 'requests', 'socket'}:
            raise RuntimeError('LOCAL_TEST_FORBIDS_CLOUD_OR_NETWORK_IMPORT:' + fullname)
        return None

class MockLauncher:
    def __init__(self):
        self.calls = []
    def call(self, provider, account, args, **kwargs):
        self.calls.append({'provider': provider, 'account': account, 'argv': args})
        if provider != 'colab' or account != 'fixture':
            raise AssertionError('unexpected mock account')
        if args == ['manage', 'inventory']:
            return {'account': {'status': 'authorized', 'account_email': EMAIL},
                    'eligibility': {'status': 'available', 'runtime_specs': [
                        {'variant': 'DEFAULT', 'accelerator': 'NONE', 'shape': 'STANDARD', 'eligible': True}]},
                    'assignments': {'status': 'available', 'runtimes': []}}
        if args == ['manage', 'readiness']:
            return {'job_profile_supported': True, 'can_create': True, 'allocation_blockers': []}
        raise AssertionError('mock forbids non-read-only launcher call')

def make_router(module, name, cls=None):
    home = OUT / name
    folder = home / '.config/hepta-colab'
    folder.mkdir(mode=0o700, parents=True)
    (folder / 'accounts.json').write_bytes(canonical({'default_account': 'fixture', 'accounts': {'fixture': {}}}))
    launcher = MockLauncher()
    router = (cls or module.Router)(home=home, launcher=launcher)
    return router, launcher

def adoption_plan_body(base):
    """Exact method AST; missing production imports are explicitly not mocked as real."""
    path = POST / 'hepta_compute_adoption.py'
    tree = ast.parse(path.read_text(), filename=str(path))
    klass = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'Router')
    method = next(n for n in klass.body if isinstance(n, ast.FunctionDef) and n.name == 'plan')
    namespace = {'base': base, 'Path': Path, 'stat': stat, 'time': time, 'os': os,
                 'sha': base.digest, 'canonical': base.canonical,
                 'ROUTE': 'registered_completed_target_adoption',
                 'extended_inputs_requested': lambda intent: bool(intent.get('kaggle_internet') or
                    intent.get('private_input_manifest_sha256') or
                    any(intent.get('kaggle_' + k + '_sources') for k in base.INPUT_REFERENCE_KINDS))}
    exec(compile(ast.Module(body=[method], type_ignores=[]), str(path) + ':isolated-plan', 'exec'), namespace)
    return type('IsolatedAdoptionColabPlan', (base.Router,), {'plan': namespace['plan']})

def main():
    global CONTENT_CREATED
    OUT.mkdir(mode=0o700, exist_ok=False)
    os.umask(0o077)
    sys.dont_write_bytecode = True
    resource.setrlimit(resource.RLIMIT_CPU, (25, 26))
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))
    resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('LOCAL_ENGINEERING_20_SECONDS')))
    signal.alarm(20)
    sys.meta_path.insert(0, NoCloudImports())
    pins = {p['name']: p for p in json.loads((PACKAGE / 'DELIVERY.json').read_bytes())['payloads']}
    for name in AST_FILES:
        raw = (POST / name).read_bytes()
        check('frozen_source_sha:' + name, sha(raw), pins['postimage/' + name]['sha256'])
        ast.parse(raw, filename=str(POST / name))
        check('ast_parse:' + name, True)
    private = load('colab_private_protocol', POST / 'colab_private_protocol.py')
    adapter = load('colab_adapter_local_test', POST / 'hepta_colab.py')
    old_adapter = load('colab_adapter_legacy_local_test', PRE / 'hepta_colab.py')
    base = load('hepta_compute_base', POST / 'hepta_compute_base.py')
    old_base = load('hepta_compute_base_legacy_local_test', PRE / 'hepta_compute_base.py')
    input_body = b'Benign local declared input.\n' * 64
    check('declared_input_at_most_64KiB', len(input_body) <= 65536)
    source_input = save('fixture/source.txt', input_body)
    manifest = {'schema': 'hepta-private-input-manifest-v1', 'owning_task': TASK,
                'is_private': True, 'license_name': 'LocalSyntheticFixture',
                'total_bytes': len(input_body), 'files': [{'name': 'source.txt', 'path': str(source_input),
                'bytes': len(input_body), 'sha256': sha(input_body)}]}
    manifest_path = save('fixture/manifest.json', canonical(manifest))
    code = '''import hashlib,json,os,resource
from pathlib import Path
p=Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])/"source.txt"
body=p.read_bytes()
before=json.loads(Path(os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"]).read_bytes())
assert before["all_file_bytes_verified_before_child"] is True
assert before["all_file_bytes_unchanged_after_child"] is None
record={"bytes":len(body),"sha256":hashlib.sha256(body).hexdigest(),"before_attestation":before,
 "rlimits":{k:list(resource.getrlimit(getattr(resource,"RLIMIT_"+k))) for k in ("CPU","AS","FSIZE","NOFILE","CORE")},
 "affinity":sorted(os.sched_getaffinity(0)),"nice":os.nice(0),"pid":os.getpid()}
Path("result.json").write_text(json.dumps(record,sort_keys=True,separators=(",",":")))
print("benign private roundtrip complete")
'''
    source = save('fixture/benign_task.py', code.encode())
    router, launcher = make_router(base, 'base-router')
    plan = router.plan(TASK, source, provider='colab', account='fixture', accelerator='cpu',
                       wall_seconds=60, artifacts=('result.json',), private_input_manifest=manifest_path,
                       colab_private_inputs_v1=True)
    save('base.plan.json', plan)
    check('base_plan_has_no_effects', plan['effects'], {})
    check('base_plan_ready_is_mock', plan['state'], 'PLANNED')
    check('base_plan_idempotent', router.plan(TASK, source, provider='colab', account='fixture', accelerator='cpu',
          wall_seconds=60, artifacts=('result.json',), private_input_manifest=manifest_path,
          colab_private_inputs_v1=True), plan)
    expected = private.router_contract(plan)
    snapshot, bundle = private.snapshot(plan['private_input_manifest'], expected['manifest_sha256'], expected['router_binding'])
    check('base_plan_snapshot_full_metadata_equal', snapshot, expected)
    check('base_plan_snapshot_match_predicate', private.router_contract_matches(plan, snapshot))
    save('private.context.json', canonical(expected))
    save('private.bundle.zip', bundle)
    save('base.mock_launcher_calls.json', launcher.calls)
    adoption_router, adoption_launcher = make_router(base, 'isolated-adoption-router', adoption_plan_body(base))
    adoption_plan = adoption_router.plan(TASK, source, provider='colab', account='fixture', accelerator='cpu',
        wall_seconds=60, artifacts=('result.json',), private_input_manifest=manifest_path, colab_private_inputs_v1=True)
    adoption_contract = private.router_contract(adoption_plan)
    adoption_snapshot, adoption_bundle = private.snapshot(adoption_plan['private_input_manifest'],
        adoption_contract['manifest_sha256'], adoption_contract['router_binding'])
    check('isolated_adoption_plan_snapshot_metadata_equal', adoption_snapshot, adoption_contract)
    check('isolated_adoption_vs_base_intent_equal', adoption_plan['intent'], plan['intent'])
    check('isolated_adoption_vs_base_digest_equal', adoption_plan['digest'], plan['digest'])
    check('isolated_adoption_bundle_equal', adoption_bundle, bundle)
    save('isolated_adoption.plan.json', adoption_plan)
    save('isolated_adoption.mock_launcher_calls.json', adoption_launcher.calls)
    # Ordinary plans retain their exact intent bytes/digest; current version is not hidden.
    plain = 'from pathlib import Path\nPath("result.json").write_text("legacy-normal-ok\\n")\nprint("normal complete")\n'
    plain_source = save('fixture/plain_task.py', plain.encode())
    normal_old, calls_old = make_router(old_base, 'normal-old-router')
    normal_new, calls_new = make_router(base, 'normal-new-router')
    args = dict(provider='colab', account='fixture', accelerator='cpu', wall_seconds=60, artifacts=('result.json',))
    op = normal_old.plan('colab-local-normal-v1', plain_source, **args)
    np = normal_new.plan('colab-local-normal-v1', plain_source, **args)
    check('old_new_normal_intent_equal', op['intent'], np['intent'])
    check('old_new_normal_digest_equal', op['digest'], np['digest'])
    save('normal.old.plan.json', op); save('normal.new.plan.json', np)
    check('normal_path_has_no_private_protocol', 'colab_private_input_protocol' not in np['intent'])
    if not Path('/content').exists():
        Path('/content').mkdir(mode=0o700)
        CONTENT_CREATED = True
    REMOTE.mkdir(mode=0o700)
    class MockContents:
        def upload(self, local_path, remote_path):
            check('mock_upload_positional_strings', isinstance(local_path, str) and isinstance(remote_path, str))
            body = Path(local_path).read_bytes()
            target = Path(remote_path)
            check('mock_upload_owned_fixture_path', target.is_relative_to(REMOTE))
            private.create_file(target, body)
            EVENTS.append({'event': 'mock_contents_upload', 'bytes': len(body), 'sha256': sha(body), 'path': str(target)})
    class MockProvider:
        upload_private_archive = adapter.OfficialSDKProvider.upload_private_archive
        write_bytes = adapter.OfficialSDKProvider.write_bytes
        def __init__(self, profile):
            self.profile = profile
            self.contents = MockContents()
            self.calls = 0
        def read_bytes(self, path):
            target = Path(path)
            check('mock_read_owned_fixture_path', target.is_relative_to(REMOTE))
            return target.read_bytes()
        def close(self):
            EVENTS.append({'event': 'mock_disconnect_no_runtime_operation'})
        def execute(self, job, code_wrapper, output_hook):
            self.calls += 1
            capture = io.StringIO()
            with redirect_stdout(capture):
                exec(compile(code_wrapper, '<actual-reviewed-wrapper-local-fixture>', 'exec'),
                     {'__name__': 'local_mock_kernel', '__file__': str(POST / 'colab_private_protocol.py')})
            text = capture.getvalue()
            output_hook({'output_type': 'stream', 'name': 'stdout', 'text': text})
            EVENTS.append({'event': 'actual_wrapper_completed_locally', 'code_sha256': sha(code_wrapper.encode()),
                           'stdout': text, 'job_id': job['job_id']})
            return []
    def run_case(module, label, task_code, artifacts, private_args=None):
        profile = module.Profile(name='local-'+label, session_name='mock-'+label,
            state_file=str(OUT / ('unused-'+label+'.json')), endpoint='mock-endpoint-'+label,
            kernel_id='mock-kernel-'+label, session_id='mock-session-'+label,
            remote_root=str(REMOTE / label), expected_account_email=EMAIL)
        ledger = module.Ledger(OUT / ('ledger-'+label))
        provider = MockProvider(profile)
        engine = module.Engine(profile, ledger, provider_factory=lambda _profile: provider)
        kw = private_args or {}
        submitted = engine.submit('local-key-'+label, task_code, artifacts, 60, **kw)
        again = engine.submit('local-key-'+label, task_code, artifacts, 60, **kw)
        check(label+':submit_idempotent', again['job_id'], submitted['job_id'])
        final = engine.run(submitted['job_id'])
        save(label+'.final.json', final)
        check(label+':normal_succeeded', final['state'], 'succeeded')
        check(label+':single_dispatch', final['submit_attempts'], 1)
        check(label+':actual_local_child_reaped', final['cloud_receipt']['cloud_execution_stopped'])
        check(label+':actual_local_group_gone', final['cloud_receipt']['cloud_process_group_alive'], False)
        calls = provider.calls
        again_final = engine.run(submitted['job_id'])
        check(label+':run_does_not_redispatch', provider.calls, calls)
        check(label+':retained_terminal', again_final['state'], 'succeeded')
        collected = OUT / ('collected-'+label)
        collected.mkdir(mode=0o700)
        for name in artifacts:
            receipt = engine.fetch(submitted['job_id'], name, str(collected / name))
            check(label+':collect_verified:'+name, receipt['verified'])
        with ledger.connection() as db:
            rows = [dict(r) for r in db.execute('SELECT seq,event,details_json FROM events ORDER BY seq')]
        save(label+'.ledger_events.json', rows)
        DETAILS[label] = {'job_id': submitted['job_id'], 'execute_wrapper_calls': calls,
                          'scientific_cloud_job': False, 'actual_local_task_children': 1,
                          'scope': 'actual adapter ledger/runner + mocked local transport'}
        return collected, final
    collected, final = run_case(adapter, 'private', code,
        ('result.json', private.ATTESTATION, private.RESOURCE_ATTESTATION),
        {'private_manifest': manifest_path, 'private_context': OUT / 'private.context.json'})
    result = json.loads((collected / 'result.json').read_bytes())
    after = json.loads((collected / private.ATTESTATION).read_bytes())
    limits = json.loads((collected / private.RESOURCE_ATTESTATION).read_bytes())
    check('child_actual_input_sha', result['sha256'], sha(input_body))
    check('child_actual_input_bytes', result['bytes'], len(input_body))
    check('before_attestation_observed_in_child', result['before_attestation']['all_file_bytes_verified_before_child'])
    check('before_after_flag_is_null_in_child', result['before_attestation']['all_file_bytes_unchanged_after_child'], None)
    check('after_attestation_observed', after['all_file_bytes_unchanged_after_child'])
    check('child_source_still_unchanged', source_input.read_bytes(), input_body)
    check('child_actual_limits_equal_attested', result['rlimits'], limits['actual_rlimits'])
    check('child_actual_affinity_equal_attested', result['affinity'], limits['affinity'])
    check('child_actual_nice_equal_attested', result['nice'], limits['nice'])
    check('child_resources_not_claimed_cgroup', limits['cgroup_enforced'], False)
    check('private_phase_count_prep_plus_runner', DETAILS['private']['execute_wrapper_calls'], 2)
    oldcol, _ = run_case(old_adapter, 'normal-old', plain, ('result.json',))
    newcol, _ = run_case(adapter, 'normal-new', plain, ('result.json',))
    check('old_new_normal_artifact_bytes_same', (oldcol/'result.json').read_bytes(), (newcol/'result.json').read_bytes())
    # API compatibility is exact source equality here, not a claimed SDK execution.
    def method_ast(path, class_name, function):
        tree = ast.parse(path.read_text())
        klass = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == class_name)
        return ast.dump(next(n for n in klass.body if isinstance(n, ast.FunctionDef) and n.name == function), include_attributes=False)
    check('old_control_write_bytes_unmodified_AST', method_ast(PRE/'hepta_colab.py','OfficialSDKProvider','write_bytes'),
          method_ast(POST/'hepta_colab.py','OfficialSDKProvider','write_bytes'))
    for name in AST_FILES:
        check('frozen_source_after_sha:'+name, sha((POST/name).read_bytes()), pins['postimage/'+name]['sha256'])
    check('no_sdk_or_auth_imported', not any(n.split('.')[0] in {'colab_cli','google','requests'} for n in sys.modules))
    DETAILS['actual_child_limits'] = limits
    DETAILS['benign_input_bytes'] = len(input_body)
    DETAILS['bundle_bytes'] = len(bundle)
    DETAILS['adoption_scope'] = {'full_module_imported': False,
        'exact_plan_method_executed_with_actual_base_router': True,
        'substituted_support': ['base.digest for unavailable adoption_security.sha',
                                'base.canonical for unavailable adoption_security.canonical'],
        'unavailable_dependency_sources': ['adoption_controller.py','adoption_security.py',
                                           'kaggle_adoption_target.py','kaggle_transport.py']}
    DETAILS['sdk_upload_scope'] = {'installed_contents_source_available': False,
        'installed_signature_verified': False, 'old_and_new_call_shape': 'contents.upload(str(local_path), remote_path)',
        'actual_new_upload_method_executed_against_mock_contents': True,
        'sdk_auth_constructor_calls': 0, 'cloud_runtime_calls': 0}

if __name__ == '__main__':
    error = None
    try:
        main()
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    finally:
        signal.alarm(0)
        if OUT.exists():
            if REMOTE.exists():
                shutil.copytree(REMOTE, OUT/'local_remote_fixture_originals')
                shutil.rmtree(REMOTE)
            if CONTENT_CREATED:
                try: Path('/content').rmdir()
                except OSError: pass
            def safe(v):
                if isinstance(v, bytes): return {'bytes': len(v), 'sha256': sha(v)}
                if isinstance(v, dict): return {k:safe(x) for k,x in v.items()}
                if isinstance(v, list): return [safe(x) for x in v]
                return v
            report = {'schema':'colab-private-local-functional-result-v1', 'passed':error is None,
                'scope':'isolated cooperative local engineering; actual helpers/ledger/runner, mocked transport/inventory',
                'cloud_execution':False,'cloud_authentication':False,'cloud_allocation':False,
                'production_changes':False,'frozen_package_modified':False,'external_watchdog':'timeout TERM 24s + KILL 1s',
                'self_alarm_seconds':20,'engineering_wall_seconds':time.monotonic()-START,
                'check_count':len(CHECKS),'checks_passed':sum(x['passed'] for x in CHECKS),
                'details':DETAILS,'error':error,'python':sys.version,'python_executable':sys.executable}
            save('CHECKS.json', safe(CHECKS)); save('MOCK_EVENTS.json', EVENTS); save('RESULT.json', report)
            print(json.dumps({k:report[k] for k in ('passed','check_count','checks_passed','engineering_wall_seconds','error')}))
    raise SystemExit(0 if error is None else 1)
