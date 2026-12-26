"""Eight new runner contract paths in ordinary isolated fixtures; no real child."""
import contextlib
import copy
import hashlib
import io
import json
from pathlib import Path
import sys
import types
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parent
CASE_ROOT = None
CASE_NAMES = (
    'test_01_declared_chunk_boundaries_and_copy',
    'test_02_source_binding_refuses_before_root_claim',
    'test_03_manifest_archive_router_declaration_refusals',
    'test_04_private_duplicate_keeps_bound_context',
    'test_05_private_duplicate_missing_or_changed_context_refuses',
    'test_06_prechild_fixture_failure_reports_declared_contract',
    'test_07_inline_duplicate_keeps_existing_contract',
    'test_08_original_dispatcher_accepts_semantic_runner_revision',
)
ADAPTER = '0f6cd786bbe622fd3f45a9088cb5817cbaf098a6c19e296ebeebf31f65fb1417'
SINK = '0d7a935f3ff89a6fdf796e14d2b2225ccca4a421115f283daf455528ed9504c4'
PRIVATE_PROTOCOL = 'c0b0e80b5441697b507425872ba8c7ca3fc1e0751b1f682f13ffc44458a38aae'

def load_source(name, path):
    module = types.ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    exec(compile(path.read_bytes(), str(path), 'exec'), module.__dict__)
    return module

def identity(payload):
    return {key: payload[key] for key in ('job_id', 'payload_sha256', 'endpoint', 'kernel_id', 'session_id')}

def save(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    assert len(raw) < 65536
    with path.open('xb') as stream:
        stream.write(raw)

class NewRunnerContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runner = load_source('_fixture_chunk_contract_runner', ROOT / 'source/remote_runner.py')
        cls.dispatcher = load_source('_fixture_original_release_dispatcher', ROOT / 'source/release_dispatcher.py')

    @classmethod
    def tearDownClass(cls):
        sys.modules.pop('_fixture_chunk_contract_runner', None)
        sys.modules.pop('_fixture_original_release_dispatcher', None)

    def setUp(self):
        assert CASE_ROOT is not None
        self.directory = CASE_ROOT / self._testMethodName
        self.directory.mkdir(mode=0o700)

    def payload(self, size=1573945, leaf='remote'):
        return {
            'job_id': 'fixture-job', 'payload_sha256': '1' * 64, 'endpoint': 'fixture-endpoint',
            'kernel_id': 'fixture-kernel', 'session_id': 'fixture-session',
            'remote_dir': str(self.directory / leaf), 'code': 'never-executed-fixture',
            'code_sha256': hashlib.sha256(b'never-executed-fixture').hexdigest(),
            'wall_seconds': 60, 'max_artifact_bytes': 4194304, 'max_output_bytes': 262144,
            'artifacts': [], 'phase_capture': {'schema': 'hepta-colab-stage-receipts-v1',
                'adapter_source_sha256': ADAPTER, 'sink_source_sha256': SINK},
            'private_inputs': {'schema': 'hepta-colab-private-inputs-v1',
                'protocol_sha256': PRIVATE_PROTOCOL, 'manifest_sha256': '2' * 64,
                'archive': {'bytes': size, 'sha256': '3' * 64},
                'router_binding': {'task_id': 'synthetic-fixture-only', 'intent_sha256': '4' * 64,
                                   'account_identity_sha256': '5' * 64},
                'files': [{'name': 'synthetic.bin', 'bytes': 1, 'sha256': '6' * 64}], 'total_bytes': 1,
                'process_profile': {'name': 'private-cpu-process-60-v1', 'wall_seconds': 60,
                    'cpu_soft_seconds': 45, 'cpu_hard_seconds': 46, 'address_space_bytes': 1073741824,
                    'file_bytes': 4194304, 'nofile': 64, 'core_bytes': 0, 'nice': 15,
                    'affinity_count': 1, 'scope': 'scientific-child-process', 'cgroup_enforced': False,
                    'aggregate_memory_or_CPU_quota_claimed': False}},
        }

    def context(self, payload):
        return self.runner._hepta_chunk_transport_context(payload, self.runner._hepta_phase_capture(payload))

    def duplicate(self, payload, context):
        path = Path(payload['remote_dir'])
        path.mkdir(mode=0o700)
        claim = identity(payload)
        if payload.get('private_inputs') is not None:
            claim['phase_capture'] = copy.deepcopy(payload['phase_capture'])
        if context is not None:
            claim['private_archive_transport'] = context
        save(path / 'request.json', claim)
        return path

    def test_01_declared_chunk_boundaries_and_copy(self):
        observed = []
        for size, expected in ((953, [None]), (1048576, [None]), (1048577, [1, -1]),
                               (2097152, [1, -1]), (9437184, list(range(1, 9)) + [-1])):
            payload = self.payload(size)
            context = self.context(payload)
            self.assertEqual(context['expected_chunk_markers'], expected)
            self.assertEqual(context['maximum_put_attempts'], len(expected))
            self.assertEqual(context['chunk_bytes'], 1048576)
            self.assertEqual(context['single_block_omits_chunk_field'], size <= 1048576)
            self.assertFalse(context['automatic_chunk_retry'])
            self.assertFalse(context['observed_chunk_success_claimed'])
            self.assertTrue(context['whole_archive_readback_required'])
            self.assertEqual(context['manifest_sha256'], payload['private_inputs']['manifest_sha256'])
            self.assertEqual(context['router_binding'], payload['private_inputs']['router_binding'])
            observed.append(copy.deepcopy(context))
            context['archive']['sha256'] = '7' * 64
            context['router_binding']['intent_sha256'] = '8' * 64
            self.assertEqual(payload['private_inputs']['archive']['sha256'], '3' * 64)
            self.assertEqual(payload['private_inputs']['router_binding']['intent_sha256'], '4' * 64)
        save(self.directory / 'TRACE.json', {'declarations': observed, 'real_PUT_calls': 0,
            'not_a_real_archive_or_cloud_test': True})

    def test_02_source_binding_refuses_before_root_claim(self):
        cases = [('adapter', 'private_chunk_source_binding_mismatch'),
                 ('sink', 'private_chunk_source_binding_mismatch'),
                 ('protocol', 'private_chunk_protocol_or_manifest_binding')]
        for field, message in cases:
            payload = self.payload(leaf=field)
            if field == 'protocol':
                payload['private_inputs']['protocol_sha256'] = '9' * 64
            else:
                payload['phase_capture'][field + '_source_sha256'] = '9' * 64
            with mock.patch('subprocess.Popen', side_effect=AssertionError('real child forbidden')) as popen:
                with self.assertRaisesRegex(ValueError, message):
                    self.runner._hepta_main(payload)
                popen.assert_not_called()
            self.assertFalse(Path(payload['remote_dir']).exists())
        save(self.directory / 'TRACE.json', {'source_refusals': 3, 'remote_roots_created': 0,
             'real_child_calls': 0, 'cloud_calls': 0})

    def test_03_manifest_archive_router_declaration_refusals(self):
        mutations = [
            ('manifest', lambda p: p['private_inputs'].update(manifest_sha256='not-a-digest')),
            ('bool-size', lambda p: p['private_inputs']['archive'].update(bytes=True)),
            ('zero-size', lambda p: p['private_inputs']['archive'].update(bytes=0)),
            ('oversize', lambda p: p['private_inputs']['archive'].update(bytes=9437185)),
            ('archive-digest', lambda p: p['private_inputs']['archive'].update(sha256='x' * 64)),
            ('archive-extra', lambda p: p['private_inputs']['archive'].update(extra=1)),
            ('router-digest', lambda p: p['private_inputs']['router_binding'].update(intent_sha256='x' * 64)),
            ('router-empty-task', lambda p: p['private_inputs']['router_binding'].update(task_id='')),
        ]
        for label, mutate in mutations:
            payload = self.payload(leaf=label)
            mutate(payload)
            with self.assertRaises(ValueError):
                self.context(payload)
            self.assertFalse(Path(payload['remote_dir']).exists())
        save(self.directory / 'TRACE.json', {'invalid_declarations_refused': [x[0] for x in mutations],
             'real_PUT_or_child_calls': 0})

    def test_04_private_duplicate_keeps_bound_context(self):
        payload = self.payload()
        context = self.context(payload)
        path = self.duplicate(payload, context)
        before = (path / 'request.json').read_bytes()
        output = io.StringIO()
        with mock.patch('subprocess.Popen', side_effect=AssertionError('real child forbidden')) as popen:
            with contextlib.redirect_stdout(output):
                self.runner._hepta_main(payload)
            popen.assert_not_called()
        self.assertEqual((path / 'request.json').read_bytes(), before)
        self.assertTrue(json.loads(output.getvalue())['duplicate_claim'])
        self.assertEqual({p.name for p in path.iterdir()}, {'request.json'})
        save(self.directory / 'TRACE.json', {'source_bound_context': context, 'duplicate_claim_preserved': True,
             'real_child_calls': 0, 'entry_executions': 0})

    def test_05_private_duplicate_missing_or_changed_context_refuses(self):
        for label in ('missing', 'changed'):
            payload = self.payload(leaf=label)
            context = self.context(payload)
            if label == 'changed':
                context['manifest_sha256'] = '8' * 64
            path = self.duplicate(payload, None if label == 'missing' else context)
            before = (path / 'request.json').read_bytes()
            with mock.patch('subprocess.Popen', side_effect=AssertionError('real child forbidden')) as popen:
                with self.assertRaisesRegex(RuntimeError, 'remote_claim_transport_context_mismatch'):
                    self.runner._hepta_main(payload)
                popen.assert_not_called()
            self.assertEqual((path / 'request.json').read_bytes(), before)
        save(self.directory / 'TRACE.json', {'different_transport_contexts_refused': 2,
             'original_claims_unchanged': True, 'real_child_calls': 0})

    def test_06_prechild_fixture_failure_reports_declared_contract(self):
        payload = self.payload()
        context = self.context(payload)
        events = []
        class InjectedPreChildStop(RuntimeError):
            pass
        def stage_before(p, work):
            events.append('fake_stage_before')
            return Path(p['remote_dir']) / 'fake-inputs'
        def bootstrap(p, work, inputs):
            events.append('fake_bootstrap')
            return 'never executed'
        def stage_after(p, work, inputs):
            events.append('fake_stage_after')
        output = io.StringIO()
        with mock.patch.object(self.runner, 'stage_before_child', stage_before, create=True), \
             mock.patch.object(self.runner, 'child_bootstrap', bootstrap, create=True), \
             mock.patch.object(self.runner, 'stage_after_child', stage_after, create=True), \
             mock.patch('subprocess.Popen', side_effect=InjectedPreChildStop('fixture-only-zero-real-child')) as popen:
            with contextlib.redirect_stdout(output):
                self.runner._hepta_main(payload)
            self.assertEqual(popen.call_count, 1)
        path = Path(payload['remote_dir'])
        request = json.loads((path / 'request.json').read_bytes())
        terminal = json.loads((path / 'status.json').read_bytes())
        self.assertEqual(request['private_archive_transport'], context)
        self.assertEqual(terminal['private_archive_transport'], context)
        self.assertEqual(terminal['state'], 'failed')
        self.assertFalse(terminal['execution_started'])
        self.assertTrue(terminal['cloud_execution_stopped'])
        self.assertEqual(terminal['reason'], 'InjectedPreChildStop')
        self.assertFalse(terminal['private_archive_transport']['observed_chunk_success_claimed'])
        self.assertEqual(events, ['fake_stage_before', 'fake_bootstrap', 'fake_stage_after'])
        save(self.directory / 'TRACE.json', {'events': events, 'mock_Popen_invocations': 1,
             'real_Popen_invocations': 0, 'real_entry_or_protocol_execution': 0,
             'contract_in_request_and_terminal': context, 'failure_preserved': True})

    def test_07_inline_duplicate_keeps_existing_contract(self):
        payload = self.payload()
        payload.pop('private_inputs')
        payload.pop('phase_capture')
        self.assertIsNone(self.context(payload))
        path = self.duplicate(payload, None)
        before = (path / 'request.json').read_bytes()
        output = io.StringIO()
        with mock.patch('subprocess.Popen', side_effect=AssertionError('real child forbidden')) as popen:
            with contextlib.redirect_stdout(output):
                self.runner._hepta_main(payload)
            popen.assert_not_called()
        self.assertEqual((path / 'request.json').read_bytes(), before)
        self.assertTrue(json.loads(output.getvalue())['duplicate_claim'])
        save(self.directory / 'TRACE.json', {'inline_context': None, 'existing_claim_unchanged': True,
             'real_child_calls': 0})

    def test_08_original_dispatcher_accepts_semantic_runner_revision(self):
        old = json.loads((ROOT / 'BASE_RELEASE_MAP.json').read_bytes())
        rejected = json.loads((ROOT / 'ORIGINAL_REJECTED_CANDIDATE_RELEASE_MAP.json').read_bytes())
        corrected = json.loads((ROOT / 'CANDIDATE_RELEASE_MAP_WITH_NEW_CONTRACT.json').read_bytes())
        with self.assertRaisesRegex(self.dispatcher.DispatchError, 'DISPATCH_RELEASE_MAP_AMBIGUOUS'):
            self.dispatcher._routing_map(rejected)
        releases, current, runners, control = self.dispatcher._routing_map(corrected)
        self.assertEqual(len(old['job_registry']['releases']), 9)
        self.assertEqual(len(releases), 10)
        self.assertTrue(all(releases[k] == v for k, v in old['job_registry']['releases'].items()))
        runner_sha = hashlib.sha256((ROOT / 'source/remote_runner.py').read_bytes()).hexdigest()
        self.assertEqual(releases[current]['runner_sha256'], runner_sha)
        self.assertEqual(releases[current]['files']['remote_runner.py'], runner_sha)
        self.assertEqual(runners[runner_sha], current)
        self.assertEqual(control['runner_sha256'], runner_sha)
        self.assertEqual(self.dispatcher._identity_digest('hepta.colab.job-release.v1', releases[current]),
                         control['base_job_release_sha256'])
        save(self.directory / 'TRACE.json', {'original_failed_candidate_still_refused': True,
             'new_semantic_runner_candidate_accepted_by_original_validator': True,
             'old_nine_descriptors_unchanged': True, 'runner_sha256': runner_sha,
             'no_release_files_or_registry_changed': True, 'real_SDK_or_account_access': 0})
