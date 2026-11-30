"""Actual Study.phase_b -> admit_parents refusal integration; no Torch/models.

Run with the already integrated study directory and a complete source-pin file.
The original four owner controls are imported only for their manufactured fixture;
they are not executed again. No pack contents or scientific inputs are needed.
"""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
OBSERVED = []
LOADED = {}


def load(name, path, expected):
    raw = path.read_bytes()
    actual = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    if actual != expected:
        raise ValueError('exact integration source: ' + path.name)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    LOADED[path.name] = actual
    return module


def configured_fixture(study, fixture):
    value, _, runtime, _ = fixture.fixture()
    protocol = dict(source_files=LOADED, science_profile={'fixture': 'no-provider'},
        external_runtime_qualification=dict(owner_runtime_contract=runtime,
            owned_supervisor_source_sha256=runtime['supervisor_source_sha256']))
    panels = {'fixture': 'no-panel-generation'}
    science = dict(protocol_sha256=study.S.digest(protocol),
        source_closure_sha256=study.S.digest(protocol['source_files']),
        science_profile_sha256=study.S.digest(protocol['science_profile']),
        panels_sha256=study.S.digest(panels))
    value['science'] = science
    # Recommit the entire manufactured chain after changing the scientific family.
    for arm, row in value['parents'].items():
        row['content']['bindings'].update(science)
        launch, _ = study.PA.document(row['owner_launch'])
        launch.update({k: science[k] for k in ('protocol_sha256', 'source_closure_sha256')})
        row['owner_launch'] = fixture.document(launch)
        owner, _ = study.PA.document(row['owner_final'])
        owner['launch_pin'] = row['owner_launch']['pin']
        row['owner_final'] = fixture.document(owner)
        manifest, _ = study.PA.document(row['artifact_manifest'])
        for key, name in (('owner_launch', 'owner/OWNED_LAUNCH.json'),
                          ('owner_final', 'owner/OWNED_FINAL.json')):
            pin = row[key]['pin']
            row['fetched_file_pins'][name] = pin
            manifest['entries'][name].update(size=pin['bytes'], sha256=pin['sha256'])
            fetched, _ = study.PA.document(row['fetches'][name])
            fetched.update(size=pin['bytes'], sha256=pin['sha256'])
            row['fetches'][name] = fixture.document(fetched)
        row['artifact_manifest'] = fixture.document(manifest)
        status, _ = study.PA.document(row['status'])
        status['artifacts'] = manifest['entries']
        status['cloud_receipt'].update(
            artifact_manifest_size=row['artifact_manifest']['pin']['bytes'],
            artifact_manifest_sha256=row['artifact_manifest']['pin']['sha256'])
        row['status'] = fixture.document(status)
    raw = study.PA.canonical(value)
    obj = study.Study.__new__(study.Study)
    obj.config = dict(phase='B', arm='full', parents={arm: {} for arm in study.S.ARMS},
        protocol_sha256=science['protocol_sha256'], parent_admission_canonical=raw.decode(),
        parent_admission_sha256=study.PA.pin(raw)['sha256'])
    obj.protocol, obj.panel_receipt = protocol, panels
    obj.global_dev_gate = False
    return obj, value, science, runtime


class ActualStudyGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if 'torch' in sys.modules:
            raise RuntimeError('dedicated no-Torch control process required')
        # Every imported project module is authenticated before executing it.
        for name in ('gpu_supervisor', 'parent_admission'):
            load(name, HERE / (name + '.py'), PINS['owner'][name + '.py'])
        cls.fixture = load('owner_fixture_control_source', HERE / 'test_owner_barrier.py',
                           PINS['owner']['test_owner_barrier.py'])
        for name in ('owned_io', 'panels', 'selection'):
            load(name, ROOT / (name + '.py'), PINS['study'][name + '.py'])
        cls.study = load('actual_study_owner_gate', ROOT / 'study.py', PINS['study']['study.py'])
        if cls.study.PA is not sys.modules['parent_admission']:
            raise ValueError('actual Study must use the authenticated PA module')
        if 'torch' in sys.modules:
            raise RuntimeError('source-only study import unexpectedly loaded Torch')

    def assert_blocked(self, obj, error, message, label):
        with mock.patch.object(self.study.IO, 'Pack',
                side_effect=AssertionError('parent pack opened before outer admission')) as packs, \
                mock.patch.object(obj, 'prepare',
                    side_effect=AssertionError('HELD model preparation before admission')) as prepare, \
                mock.patch.object(obj, 'cache',
                    side_effect=AssertionError('HELD cache before admission')) as cache:
            with self.assertRaisesRegex(error, message):
                obj.phase_b()  # The real production method; no copied gate or patched PA.admit.
            packs.assert_not_called()
            prepare.assert_not_called()
            cache.assert_not_called()
        self.assertFalse(obj.global_dev_gate)
        self.assertNotIn('torch', sys.modules)
        OBSERVED.append(dict(case=label, parent_pack_opens=packs.call_count,
            model_prepare_calls=prepare.call_count, held_cache_calls=cache.call_count,
            global_dev_gate=False, torch_loaded=False))

    def test_controller_commitment_precedes_all_pack_access(self):
        with self.subTest('missing canonical admission'):
            obj, _, _, _ = configured_fixture(self.study, self.fixture)
            del obj.config['parent_admission_canonical']
            self.assert_blocked(obj, KeyError, 'parent_admission_canonical', 'missing_canonical')
        with self.subTest('mismatched canonical SHA'):
            obj, _, _, _ = configured_fixture(self.study, self.fixture)
            obj.config['parent_admission_sha256'] = '0' * 64
            self.assert_blocked(obj, ValueError, 'controller-committed', 'mismatched_sha')

    def test_original_outer_exit1_overrides_inner_success_before_pack_access(self):
        obj, value, science, runtime = configured_fixture(self.study, self.fixture)
        raw = self.study.PA.canonical(value)
        gate = self.study.PA.admit(raw, obj.config['parent_admission_sha256'], science, runtime)
        self.assertFalse(gate['provider_authentication_established_here'])
        changed = copy.deepcopy(value)
        status, _ = self.study.PA.document(changed['parents']['full']['status'])
        status['state'] = status['cloud_receipt']['state'] = 'failed'
        status['cloud_receipt']['exit_code'] = 1
        changed['parents']['full']['status'] = self.fixture.document(status)
        owner, _ = self.study.PA.document(changed['parents']['full']['owner_final'])
        self.assertEqual(owner['status'], 'SUCCEEDED')
        raw = self.study.PA.canonical(changed)
        obj.config.update(parent_admission_canonical=raw.decode(),
                          parent_admission_sha256=self.study.PA.pin(raw)['sha256'])
        self.assert_blocked(obj, ValueError, 'successful terminal', 'original_outer_exit1')


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('usage: test_study_owner_gate.py STUDY_DIRECTORY SOURCE_PINS.json')
    ROOT = Path(sys.argv[1]).resolve()
    PINS = json.loads(Path(sys.argv[2]).read_bytes())
    start, cpu = time.monotonic(), time.process_time()
    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(ActualStudyGate))
    print(json.dumps(dict(schema='hepta-scalenet-actual-study-owner-integration-controls-v1',
        success=result.wasSuccessful(), tests_run=result.testsRun, errors=len(result.errors),
        failures=len(result.failures), source_pins=LOADED, cases=OBSERVED,
        original_four_controls_rerun=False, model_calls=0, provider_calls=0, gpu_jobs=0,
        scope='Manufactured receipt bodies through actual Study.phase_b; no provider authority',
        python=sys.version, self_cpu_seconds=time.process_time()-cpu,
        self_cpu_cumulative=time.process_time(), wall_seconds=time.monotonic()-start,
        timed_scope='After stdlib imports, including original study and NumPy imports'),
        sort_keys=True, separators=(',', ':')))
    raise SystemExit(0 if result.wasSuccessful() else 1)
