"""Five new offline registered-source routes; zero live SDK or old cases."""
import hashlib
from pathlib import Path
import tempfile
import unittest
import route_fixture

CASE_ROOT = None
CURRENT_ADAPTER_SHA = '0f6cd786bbe622fd3f45a9088cb5817cbaf098a6c19e296ebeebf31f65fb1417'
CURRENT_RUNNER_SHA = '33fbb94bd16a5c652ccae44cc5494966f8fa5744efa5c1e8702de7ad77e89778'


class ChunkStageABIPaths(unittest.TestCase):
    def setUp(self):
        assert CASE_ROOT is not None
        kind = 'sink' if self._testMethodName == 'test_03_new_control_reads_retained_sink_job' else 'legacy'
        self.temporary = tempfile.TemporaryDirectory(prefix=self._testMethodName + '-', dir=CASE_ROOT)
        self.addCleanup(self.temporary.cleanup)
        self.fx = route_fixture.RouteFixture(Path(self.temporary.name) / 'fixture', kind)
        self.assertEqual(self.fx.registry['control']['files']['hepta_colab.py'], CURRENT_ADAPTER_SHA)
        self.assertEqual(self.fx.registry['job_registry']['releases']['fixture-new']['files']['hepta_colab.py'], CURRENT_ADAPTER_SHA)
        self.assertEqual(self.fx.registry['job_registry']['releases']['fixture-new']['runner_sha256'], CURRENT_RUNNER_SHA)

    def assert_complete_readonly_observation(self, label):
        before = self.fx.state_snapshot()
        view, binding = self.fx.resolve(label)
        expected = self.fx.new_release if label == 'new' else self.fx.old_release
        self.assertEqual(view.RUNNER, expected / 'remote_runner.py')
        self.assertFalse(hasattr(view, 'Engine'))
        self.assertFalse(callable(view.Ledger))
        self.assertFalse(hasattr(view.Ledger, 'submit'))
        self.assertFalse(self.fx.provider_calls)
        answer = self.fx.inspect(label)
        bound = answer['original_registered_release_binding']
        self.assertEqual(bound['selected_original_release'], 'fixture-' + label)
        self.assertEqual(bound['cross_version'], label != 'new')
        self.assertEqual(bound['original_runner_sha256'], binding['original_runner_sha256'])
        self.assertTrue(bound['account_auth_protocol_sdk_identity_preserved'])
        self.assertTrue(bound['original_runner_only_read_never_imported_or_executed'])
        self.assertFalse(bound['registry_or_job_state_written'])
        self.assertFalse(bound['resume_release_or_science_authorized'])
        self.assertEqual(answer['read_calls_attempted'], 4)
        self.assertEqual([x['observation'] for x in answer['objects']],
                         ['PRESENT_MATCH', 'PRESENT_MATCH', 'ABSENT_THIS_READ', 'ABSENT_THIS_READ'])
        self.assertEqual(answer['local_state_at_snapshot'], 'unknown')
        self.assertFalse(answer['scientific_dispatch_authorized'])
        self.assertFalse(answer['terminal_job_transition'])
        self.assertFalse(answer['release_authorized'])
        self.assertEqual(len(self.fx.provider_calls), 1)
        self.assertEqual(len(self.fx.reads), 4)
        self.assertEqual(self.fx.state_snapshot(), before)
        self.assertFalse(list((self.fx.account / 'jobs').glob('*.stage-receipts-v1.jsonl')))

    def test_01_new_control_reads_exact_registered_chunk_job(self):
        self.assertIn('phase_capture', self.fx.job['new']['decoded']['private_input'])
        self.assert_complete_readonly_observation('new')

    def test_02_new_control_reads_retained_legacy_job(self):
        self.assertNotIn('phase_capture', self.fx.job['old']['decoded']['private_input'])
        self.assertEqual(self.fx.registry['job_registry']['releases']['fixture-old']['files']['hepta_colab.py'],
                         '906eb5d98e44274c1f2638aa90203293cb11ffc63c919eee7be942ace716f594')
        self.assert_complete_readonly_observation('old')

    def test_03_new_control_reads_retained_sink_job(self):
        self.assertIn('phase_capture', self.fx.job['old']['decoded']['private_input'])
        self.assertEqual(self.fx.registry['job_registry']['releases']['fixture-old']['files']['hepta_colab.py'],
                         '309b2e4011a718a5f93be648963337045bce745121c5d6ecc3227bd9923ef259')
        self.assert_complete_readonly_observation('old')

    def rebind_synthetic_control(self):
        registry = self.fx.registry
        current = registry['job_registry']['releases']['fixture-new']
        registry['control']['base_job_release_sha256'] = self.fx.router._identity_digest(
            'hepta.colab.job-release.v1', current)
        registry['control']['sha256'] = self.fx.router._identity_digest(
            'hepta.colab.control-closure.v1',
            {key: value for key, value in registry['control'].items() if key != 'sha256'})
        self.fx.rewrite_registry()

    def assert_unknown_abi_refused(self, label):
        before = self.fx.state_snapshot()
        with self.assertRaises(self.fx.resolver.RegisteredStageError) as denied:
            self.fx.resolve(label)
        self.assertEqual(denied.exception.code, 'STAGE_REGISTERED_READONLY_ABI_UNSUPPORTED')
        self.assertFalse(self.fx.provider_calls)
        self.assertFalse(self.fx.reads)
        self.assertEqual(self.fx.state_snapshot(), before)

    def test_04_changed_retained_adapter_is_not_auto_admitted(self):
        # Change only the retained original; current control/base stay identical.
        path = self.fx.old_release / 'hepta_colab.py'
        path.write_bytes(path.read_bytes() + b'\n# synthetic unknown retained adapter identity\n')
        self.fx.registry['job_registry']['releases']['fixture-old']['files']['hepta_colab.py'] = hashlib.sha256(path.read_bytes()).hexdigest()
        self.rebind_synthetic_control()
        self.assert_unknown_abi_refused('old')

    def test_05_changed_control_chunk_adapter_is_not_auto_admitted(self):
        # Native schema 2 requires control and current-job adapter identities to
        # agree. Keep that real invariant, then inspect a known retained job so
        # the explicit unknown CONTROL ABI is the isolated rejection cause.
        control_path = self.fx.control / 'hepta_colab.py'
        current_path = self.fx.new_release / 'hepta_colab.py'
        self.assertEqual(control_path.read_bytes(), current_path.read_bytes())
        changed = control_path.read_bytes() + b'\n# synthetic unknown control and current adapter identity\n'
        control_path.write_bytes(changed)
        current_path.write_bytes(changed)
        digest = hashlib.sha256(changed).hexdigest()
        self.fx.registry['control']['files']['hepta_colab.py'] = digest
        self.fx.registry['job_registry']['releases']['fixture-new']['files']['hepta_colab.py'] = digest
        self.rebind_synthetic_control()
        self.assert_unknown_abi_refused('old')


CASES = (
    'test_01_new_control_reads_exact_registered_chunk_job',
    'test_02_new_control_reads_retained_legacy_job',
    'test_03_new_control_reads_retained_sink_job',
    'test_04_changed_retained_adapter_is_not_auto_admitted',
    'test_05_changed_control_chunk_adapter_is_not_auto_admitted',
)
