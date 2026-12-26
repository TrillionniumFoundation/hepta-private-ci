"""Offline metadata predicates. Synthetic records never become live receipts."""
import ast
import contextlib
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import types
import unittest

ROOT = Path(__file__).resolve().parents[1]
CHECKS = []
ACTUAL_PROOFS = {}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canon(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(',', ':'), allow_nan=False).encode()


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@contextlib.contextmanager
def environment(group='control', candidate=True):
    names = ['stage_phase_receipts', 'stage_failure_evidence', 'stage_cpu600_failure_v2',
             'stage_absence_contract', 'stage_absence_router', 'hepta_compute_base']
    saved = {n: sys.modules.get(n) for n in names}
    try:
        for n in names:
            sys.modules.pop(n, None)
        phase = load('stage_phase_receipts', ROOT/'original/runtime/stage_phase_receipts.py')
        folder = ROOT/('candidate' if candidate else 'original')/group
        failure = load('stage_failure_evidence', folder/'stage_failure_evidence.py')
        helper = load('stage_cpu600_failure_v2', folder/'stage_cpu600_failure_v2.py') if candidate else None
        contract = load('stage_absence_contract', folder/'stage_absence_contract.py')
        private60 = load('_retirement_fixture_legacy_private', ROOT/'original/runtime/colab_private_protocol.py')
        router = None
        if group == 'router':
            base = types.ModuleType('hepta_compute_base')
            class RouterError(ValueError):
                def __init__(self, code):
                    self.code = code
                    super().__init__(code)
            base.RouterError = RouterError
            # Actual original pure allocation predicate and constants; no SDK.
            tree = ast.parse((ROOT/'original/runtime/hepta_compute_base.py').read_bytes())
            selected = []
            for node in tree.body:
                if isinstance(node, ast.FunctionDef) and node.name == 'task_owned_colab_allocation':
                    selected.append(node)
                elif isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and
                        t.id in {'COLAB_READY_PHASES', 'RETIRED_REMOTE_ABSENT'} for t in node.targets):
                    selected.append(node)
            exec(compile(ast.Module(body=selected, type_ignores=[]),
                str(ROOT/'original/runtime/hepta_compute_base.py'), 'exec'), base.__dict__)
            base.colab_private = private60
            sys.modules['hepta_compute_base'] = base
            router = load('stage_absence_router', folder/'stage_absence_router.py')
        yield types.SimpleNamespace(phase=phase, failure=failure, helper=helper,
                                    contract=contract, router=router, private60=private60)
    finally:
        for n in names:
            sys.modules.pop(n, None)
            if saved[n] is not None:
                sys.modules[n] = saved[n]
        sys.modules.pop('_retirement_fixture_legacy_private', None)


def actual_inputs():
    root = ROOT/'fixtures/private'
    record = json.loads((root/'INSPECT_RECONCILE_V3.stdout').read_bytes())['result']
    raw = (root/'ORIGINAL_STAGE_JOURNAL.jsonl').read_bytes()
    binding = json.loads(raw.splitlines()[0])['binding']
    code = (root/'COLAB_EVENT_SCAN.py').read_text()
    ex = record['private_input_execution']
    # Explicit reconstruction of only fields consumed by the pure verifier.
    # This is not an original SQLite row, worker-liveness proof, or retirement.
    job = {k: ex[k] for k in ('job_id', 'endpoint', 'kernel_id', 'session_id',
                              'payload_sha256', 'code_sha256', 'remote_dir')}
    job.update(code=code, profile_hash=binding['profile_sha256'],
        runner_sha256=binding['runner_sha256'], wall_seconds=record['intent']['timeout'],
        artifacts=record['intent']['artifacts'], state='unknown', submit_attempts=1,
        receipt=None, manifest=None, cancel_requested_at=None,
        private_input={'contract': ex['private_inputs'], 'phase_capture': binding['capture_policy']})
    assert sha(code.encode()) == ex['code_sha256']
    return job, raw, record


def rebound(job):
    private = job['private_input']
    request = {k: job[k] for k in ('code', 'artifacts', 'wall_seconds', 'runner_sha256')}
    request.update(profile_hash=job['profile_hash'], adapter_schema=2,
                   private_inputs=private['contract'], phase_capture=private['phase_capture'])
    job['payload_sha256'] = sha(canon(request))
    return job


def steps_of(raw):
    return [(r['phase'], r['transition'], r['details'])
            for r in map(json.loads, raw.splitlines())]


def encode_steps(env, job, steps):
    binding = env.phase._binding(job, job['private_input']['phase_capture'])
    previous, entered, result = '0'*64, {}, []
    for seq, (phase, transition, details) in enumerate(steps, 1):
        enter = entered[phase].pop() if transition in ('RETURN', 'RAISE') else None
        row = {'schema': env.phase.SCHEMA, 'binding': binding, 'sequence': seq,
            'phase': phase, 'transition': transition, 'enter_sha256': enter,
            'details': details, 'observed_wall_ns': seq,
            'observed_monotonic_ns': seq, 'previous_sha256': previous}
        row['record_sha256'] = sha(canon(row))
        if transition == 'ENTER':
            entered.setdefault(phase, []).append(row['record_sha256'])
        result.append(canon(row)+b'\n')
        previous = row['record_sha256']
    return b''.join(result)


def error(module, name):
    return {'error': {'module': module, 'class': name}}


class Cpu600Retirement(unittest.TestCase):
    def reject(self, env, name, job, raw):
        with self.assertRaises((ValueError, KeyError, TypeError)):
            env.failure.validate_absence_failure(job, raw)
        CHECKS.append(name)

    def test_01_actual_37_chain_and_h_control_terminal(self):
        job, raw, record = actual_inputs()
        terminal = json.loads((ROOT/'fixtures/private/EXECUTE_STATUS_4.raw.json').read_bytes())
        self.assertEqual(terminal['job_id'], '1a2b14a0a29-d253-2d7de')
        self.assertEqual(terminal['launch_nonce'], 'd1cdd1eb48ae71154429b8bfb96fdd85')
        self.assertEqual(terminal['state'], 'succeeded')
        self.assertEqual(terminal['exit_code'], 0)
        for k in ('output_complete', 'output_durable', 'terminal_publication_confirmed'):
            self.assertIs(terminal[k], True)
        self.assertEqual(record['state'], 'RECONCILIATION_REQUIRED')
        for group in ('control', 'router'):
            with environment(group) as env:
                proof = env.failure.validate_absence_failure(job, raw)
                self.assertEqual(proof['phase_records'], 37)
                self.assertEqual(proof['phase_sha256'], sha(raw))
                self.assertEqual([s['records'] for s in proof['observation_segments']], [2, 2, 4, 5])
                self.assertEqual(proof['schema'], env.helper.FAILURE_SCHEMA)
                ACTUAL_PROOFS[group] = copy.deepcopy(proof)
                self.assertIs(proof['partial_upload_absence_inferred'], False)
                self.assertEqual(proof['source_abi_sha256'], sha(canon(env.helper.ABI)))
                with self.assertRaises(ValueError):
                    env.failure.validate_failure(job, raw)
                CHECKS.append('actual37_'+group)
            with environment(group, candidate=False) as old:
                self.reject(old, 'legacy_rejects600_'+group, job, raw)
        CHECKS.append('trusted_original_control_terminal_not_science')

    def test_02_legacy60_predicates_are_unchanged(self):
        job, raw, _ = actual_inputs()
        prefix = steps_of(raw)[:24]
        for group in ('control', 'router'):
            with environment(group, candidate=False) as old:
                cases = []
                for name, pins in old.failure.SOURCE_ABIS.items():
                    j = copy.deepcopy(job)
                    j['wall_seconds'] = 60
                    j['runner_sha256'] = pins['remote_runner.py']
                    j['private_input']['phase_capture']['adapter_source_sha256'] = pins['hepta_colab.py']
                    j['private_input']['contract']['schema'] = 'hepta-colab-private-inputs-v1'
                    j['private_input']['contract']['protocol_sha256'] = pins['colab_private_protocol.py']
                    j['private_input']['contract']['process_profile'] = copy.deepcopy(old.private60.PROCESS_PROFILE)
                    rebound(j)
                    for tail_name, tail in [('prefix', []), ('normal', steps_of(raw)[28:32]),
                                           ('failed_open', steps_of(raw)[24:26])]:
                        body = encode_steps(old, j, prefix+tail)
                        proof = old.failure.validate_absence_failure(j, body)
                        try:
                            continued = old.failure.validate_failure(j, body)
                        except ValueError:
                            continued = None
                        cases.append((name, tail_name, j, body, proof, continued))
            with environment(group) as new:
                for name, tail_name, j, body, proof, continued in cases:
                    self.assertEqual(new.failure.validate_absence_failure(j, body), proof)
                    if continued is None:
                        with self.assertRaises(ValueError):
                            new.failure.validate_failure(j, body)
                    else:
                        self.assertEqual(new.failure.validate_failure(j, body), continued)
                    CHECKS.append('legacy60_'+group+'_'+name+'_'+tail_name)

    def test_03_source_state_contract_rejections(self):
        job, raw, _ = actual_inputs()
        edits = [
            ('adapter', ('private_input','phase_capture','adapter_source_sha256'), '1'*64),
            ('sink', ('private_input','phase_capture','sink_source_sha256'), '2'*64),
            ('runner', ('runner_sha256',), '3'*64),
            ('protocol', ('private_input','contract','protocol_sha256'), '4'*64),
            ('schema', ('private_input','contract','schema'), 'hepta-colab-private-inputs-owned-encoder-v1'),
            ('cpu_limit', ('private_input','contract','process_profile','cpu_soft_seconds'), 551),
            ('wall', ('wall_seconds',), 601),
            ('wall_bool', ('wall_seconds',), True),
            ('attempt2', ('submit_attempts',), 2),
            ('attempt_bool', ('submit_attempts',), True),
            ('cancel', ('cancel_requested_at',), 1),
            ('state_running', ('state',), 'running'),
            ('receipt_present', ('receipt',), {}),
            ('manifest_present', ('manifest',), {}),
            ('file_total', ('private_input','contract','total_bytes'), 0),
            ('archive_unbounded', ('private_input','contract','archive','bytes'), (9<<20)+1),
        ]
        with environment() as env:
            steps = steps_of(raw)
            for name, path, value in edits:
                j = copy.deepcopy(job); target = j
                for key in path[:-1]: target = target[key]
                target[path[-1]] = value
                rebound(j)
                body = encode_steps(env, j, steps)
                self.reject(env, 'reject_'+name, j, body)
            body = raw[:-1]
            self.reject(env, 'reject_truncated_newline', job, body)
            self.reject(env, 'reject_hash_tamper', job, raw.replace(b'"sequence":1,', b'"sequence":2,', 1))
            self.reject(env, 'reject_missing_whole_log', job, b'')

    def test_04_semantic_phase_rejections_even_when_rehashed(self):
        job, raw, _ = actual_inputs()
        original = steps_of(raw); prefix = original[:24]
        changed = []
        changed.append(('missing_prepare_pair', prefix[:5]+prefix[7:]))
        changed.append(('reordered_verified_pairs', prefix[:9]+prefix[11:13]+prefix[9:11]+prefix[13:]))
        changed.append(('science_after_failure', prefix+[
            ('science_wrapper_execute','ENTER',{}), ('science_wrapper_execute','RETURN',{})]))
        changed.append(('unknown_closed_tail', prefix+[
            ('claim_verify','ENTER',{}), ('claim_verify','RETURN',{})]))
        changed.append(('open_enter', prefix+[('provider_open','ENTER',{})]))
        changed.append(('disconnect_open', prefix+[
            ('provider_open','ENTER',{}),('provider_open','RETURN',{}),('provider_disconnect','ENTER',{})]))
        changed.append(('unexpected_open_exception', prefix+[
            ('provider_open','ENTER',{}),('provider_open','RAISE',error('builtins','OSError'))]))
        changed.append(('unexpected_refresh_exception', prefix+[
            ('provider_open','ENTER',{}),('provider_open','RETURN',{}),
            ('refresh_error_observed','OBSERVED',error('builtins','RuntimeError')),
            ('provider_disconnect','ENTER',{}),('provider_disconnect','RETURN',{})]))
        changed.append(('duplicate_observed_error', prefix+[
            ('provider_open','ENTER',{}),('provider_open','RETURN',{}),
            ('refresh_error_observed','OBSERVED',prefix[21][2]),
            ('provider_disconnect','ENTER',{}),('provider_disconnect','RETURN',{})]))
        bad = copy.deepcopy(prefix);bad[19]=(bad[19][0],bad[19][1],error('builtins','TimeoutError'))
        changed.append(('nested_mismatch',bad))
        bad = copy.deepcopy(prefix);bad[19]=(bad[19][0],bad[19][1],error('builtins','TimeoutError'))
        bad[20]=(bad[20][0],bad[20][1],error('builtins','TimeoutError'))
        changed.append(('unreviewed_put_exception',bad))
        bad = copy.deepcopy(prefix);bad[19]=(bad[19][0],'RETURN',{})
        changed.append(('put_return_not_failure',bad))
        changed.append(('repeated_original_dispatch_prefix',prefix+prefix))
        with environment() as env:
            for name, steps in changed:
                self.reject(env,'phase_'+name,job,encode_steps(env,job,steps))
            good = encode_steps(env,job,prefix)
            self.assertEqual(env.failure.validate_absence_failure(job,good)['phase_records'],24)
            CHECKS.append('synthetic_closed_prefix24')

    def test_05_router_request_and_source_summary(self):
        job, raw, record = actual_inputs()
        with environment('router') as env:
            ex, bound = env.router.original_request(record)
            self.assertEqual(ex,record['private_input_execution'])
            proof=env.failure.validate_absence_failure(job,raw)
            scope={'runner_sha256':job['runner_sha256']}
            self.assertEqual(env.router.original_receipt_source_family(scope,proof,ex['private_inputs']),
                             env.helper.PINS)
            CHECKS.append('router_actual600_contract_and_source')
            for name,path,val in [
                ('timeout',('intent','timeout'),60),
                ('profile_name',('intent','colab_resource_profile'),'legacy-600s-32m-v1'),
                ('resource_field',('intent','colab_resource_contract','limits','max_wall_seconds'),601),
                ('profile_bound',('receipts','bind','bound_resource_contract_sha256'),'1'*64),
                ('wrong_job',('private_input_execution','job_id'),'00000000-0000-0000-0000-000000000000'),
                ('already_stopped',('receipts','observation','cloud_execution_stopped'),True),
                ('run_effect_confirmed',('effects','run','status'),'confirmed'),
                ('output_present',('outputs',),['unexpected']),
            ]:
                changed=copy.deepcopy(record);target=changed
                for key in path[:-1]:target=target[key]
                target[path[-1]]=val
                with self.assertRaises(ValueError):env.router.original_request(changed)
                CHECKS.append('router_reject_'+name)
            for name,path,val in [
                ('schema',('schema',),'hepta-colab-source-bound-pre-science-failure-v1'),
                ('abi',('source_abi_sha256',),'1'*64),
                ('count_even_guess',('phase_records',),36),
                ('count_bool',('phase_records',),True),
                ('tail_name',('tail_language',),'anything'),
                ('partial_claim',('partial_upload_absence_inferred',),True),
                ('scope_runner',('binding','runner_sha256'),'2'*64),
            ]:
                bad=copy.deepcopy(proof);target=bad
                for key in path[:-1]:target=target[key]
                target[path[-1]]=val
                with self.assertRaises(ValueError):
                    env.router.original_receipt_source_family(scope,bad,ex['private_inputs'])
                CHECKS.append('summary_reject_'+name)

    def test_06_profile_pair_and_no_continuation_extension(self):
        job,raw,_=actual_inputs()
        with environment() as env:
            env.helper.profile_pair(job,copy.deepcopy(env.helper.RESOURCE_CONTRACT))
            CHECKS.append('cpu600_profile_exact')
            for name,value in [('none',None),('old',{}),('wrong_limits',
                    {**env.helper.RESOURCE_CONTRACT,'limits':{}})]:
                with self.assertRaises(ValueError):env.helper.profile_pair(job,value)
                CHECKS.append('profile_reject_'+name)
            legacy=copy.deepcopy(job);legacy['private_input']['contract']['schema']='hepta-colab-private-inputs-v1'
            env.helper.profile_pair(legacy,None)
            with self.assertRaises(ValueError):env.helper.profile_pair(legacy,env.helper.RESOURCE_CONTRACT)
            CHECKS.extend(['legacy_profile_none','legacy_profile_reject600'])
            self.assertNotIn(env.helper.PINS,env.failure.SOURCE_ABIS.values())
            with self.assertRaises(ValueError):env.failure.pins_for(job)
            CHECKS.append('continuation_source_table_unchanged')

    def test_07_router_complete_v2_receipt_shape_fixture(self):
        job,raw,record=actual_inputs()
        with environment('router') as env:
            ex,bound=env.router.original_request(record)
            failure=env.failure.validate_absence_failure(job,raw)
            scope={
                'provision_key':record['provision_key'],'job_id':record['adapter_job_id'],
                'account_identity_sha256':record['account_identity_sha256'],
                'notebook_hash':'00000000-0000-4000-8000-000000000001',
                **{k:ex[k] for k in ('endpoint','kernel_id','session_id','payload_sha256','code_sha256')},
                'profile_sha256':bound['profile_hash'],'runner_sha256':job['runner_sha256'],
                'requested_spec':bound['actual_spec'],
                'private_contract_sha256':sha(canon(ex['private_inputs'])),
                'router_binding':ex['private_inputs']['router_binding'],
                'original_phase_sha256':sha(raw),
            }
            observations=[]
            for start,end in [('00:00:00','00:00:01'),('00:00:03','00:00:04')]:
                observations.append({'schema':env.contract.OBS_SCHEMA,'scope':copy.deepcopy(scope),
                    'scope_sha256':sha(canon(scope)),'read_started_at':'2026-12-26T'+start+'+00:00',
                    'observed_at':'2026-12-26T'+end+'+00:00','response_type':'GetAssignmentResponse',
                    'notebook_identity_verified':True,'variant_accelerator_identity_verified':True,
                    'request_spec_bound':True,'shape_echo_available':False,'account_identity_verified':True,
                    'provider_read_count':3,'assignment_endpoint_ids_unique':True,'assignment_list_count':0,
                    'consumption_assignment_count':0,'original_endpoint_count':0,
                    'global_account_idle_claimed':False,'remote_mutation_performed':False})
            proof={'schema':env.helper.RETIREMENT_SCHEMA,'scope':scope,'scope_sha256':sha(canon(scope)),
                'at':'2026-12-26T00:00:05+00:00','original_manager_record_sha256':sha(b'synthetic-manager'),
                'original_manager_phase':'bound','original_scientific_state':'unknown',
                'source_bound_failure':failure,
                'original_worker':{'original_pid':1234,'original_start_ticks':'5678','observation':'PID_ABSENT_THIS_READ'},
                'original_registered_release_resolution':{'job_id':job['job_id'],
                    'original_runner_sha256':job['runner_sha256'],'account_auth_protocol_sdk_identity_preserved':True,
                    'registry_or_job_state_written':False,'original_runner_only_read_never_imported_or_executed':True},
                'observations':observations,'current_original_endpoint_absent':True,
                'atomic_provider_snapshot':False,'future_absence_proven':False,
                'historical_upload_partial_effects':'unchanged_unknown','scientific_terminal_receipt_created':False,
                'scientific_success_claimed':False,'scientific_ledger_row_changed':False,
                'remote_mutation_performed':False,'original_request_must_not_be_replayed':True,
                'new_allocation_authority':False}
            response={'schema':env.helper.RETIREMENT_SCHEMA,'status':'RETIRED_PRE_SCIENCE_REMOTE_ABSENT',
                'key':record['provision_key'],'job_id':job['job_id'],'retirement':proof,
                'scientific_ledger_row_changed':False,'scientific_terminal_receipt_created':False,
                'remote_mutation_performed':False,'original_request_must_not_be_replayed':True}
            self.assertEqual(env.router.validate_receipt(record,response),proof)
            CHECKS.append('synthetic_manager_v2_receipt_shape')
            for name,path,value in [
                ('wrong_envelope',('schema',),env.contract.SCHEMA),
                ('remote_not_absent',('retirement','observations',0,'original_endpoint_count'),1),
                ('one_observation',('retirement','observations'),observations[:1]),
                ('unordered',('retirement','observations',1,'observed_at'),'2026-12-26T00:00:01+00:00'),
                ('stale',('retirement','at'),'2026-12-26T01:00:00+00:00'),
                ('worker_unresolved',('retirement','original_worker','observation'),'UNKNOWN'),
                ('scientific_claim',('retirement','scientific_success_claimed'),True),
                ('new_authority',('retirement','new_allocation_authority'),True),
            ]:
                bad=copy.deepcopy(response);target=bad
                for key in path[:-1]:target=target[key]
                target[path[-1]]=value
                with self.assertRaises(ValueError):env.router.validate_receipt(record,bad)
                CHECKS.append('receipt_reject_'+name)


if __name__=='__main__':
    unittest.main()
