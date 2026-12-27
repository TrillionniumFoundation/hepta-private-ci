"""Boundary, state-isolation, physical-clock and actual HCSN bridge qualification."""
from __future__ import annotations

import argparse
from dataclasses import asdict, replace
import hashlib
import json
import math
from pathlib import Path
import random
import re
import time
import unittest

import torch

from config import HCSNConfig
from model import HCSNStem
from runtime_contract import (
    Q24, Q24_LIMIT, ContractError, CellRole, ROLE_NAMES,
    FeatureBinding, EventScope, EventEnvelope, EventClock,
    elapsed_time_features, pack_projected_modalities, PhysicalMemoryBank,
    q24_vector, quantize_q24, export_representation, CellRepresentation,
    Candidate, HeadBinding, export_cell_head, export_shared_readout,
    declared_role_inventory, SharedStemSession, SOURCE_COMMIT, SOURCE_BLOBS,
)

METRICS = {}
SOURCE_ROOT = None
SOURCE_FILES = {
    'cell_role.rs': 'hepta-types/src/cell_role.rs',
    'cell_head.rs': 'hepta-neuron/src/cell_head.rs',
    'shared_encoder.rs': 'hepta-neuron/src/shared_encoder.rs',
    'cell_types.rs': 'hepta-neuron/src/cell_types.rs',
    'runtime_types.rs': 'hepta-neuron/src/runtime_types.rs',
    'identity.rs': 'hepta-types/src/identity.rs',
}


def resolve_source_root(*, repository_root=None, requirements_dir=None):
    """Locate source bytes; the tests separately verify all pinned Git blobs.

    Explicit paths never fall back to a different checkout. Without a path,
    search only repository ancestors and an optional package-local fixture.
    """
    if repository_root is not None and requirements_dir is not None:
        raise ValueError('choose --repository-root or --requirements-dir')
    if repository_root is not None:
        candidates = [Path(repository_root).expanduser().resolve() / 'codex-rs']
    elif requirements_dir is not None:
        supplied = Path(requirements_dir).expanduser().resolve()
        candidates = [supplied / 'codex-rs', supplied]
    else:
        package = Path(__file__).resolve().parent
        candidates = [package / 'reference_source' / 'codex-rs']
        for origin in (package, Path.cwd().resolve()):
            candidates.extend(root / 'codex-rs' for root in (origin, *origin.parents))
    for candidate in dict.fromkeys(candidates):
        if all((candidate / relative).is_file() for relative in SOURCE_FILES.values()):
            return candidate
    if repository_root is not None or requirements_dir is not None:
        expected = ', '.join(SOURCE_FILES.values())
        raise ValueError('explicit source directory lacks the six required files: ' + expected)
    return None


def digest(label):
    return hashlib.sha256(('qualification-only:' + label).encode()).hexdigest()


def binding(**kwargs):
    fields = dict(encoder_digest=digest('encoder'), weights_digest=digest('weights'),
                  generation=1, observation_schema_digest=digest('observation'),
                  feature_schema_digest=digest('features'), normalization_digest=digest('normalization'),
                  input_units_digest=digest('input-units'), objective_digest=digest('objective'),
                  input_width=4, output_schema_digest=digest('output-schema'), output_width=2)
    fields.update(kwargs)
    return FeatureBinding(**fields)


def event(sequence=1, micros=0, *, features=None, scope=None):
    return EventEnvelope(scope or EventScope('agent', 'run', digest('principal'), 'stream'),
                         features or binding(), sequence, micros, micros + 1_000_000,
                         digest('source-' + str(sequence)), digest('input-' + str(sequence)), digest('ndu'))


def head(**kwargs):
    fields = dict(cell_id='cell', role=CellRole.Decision, features=binding(),
                  head_digest=digest('head'), target_units_digest=digest('target-units'),
                  action_ids=('a', 'b'), uncertainty_threshold_q24=Q24 // 2,
                  calibration_artifact_digest=digest('declared-calibration'))
    fields.update(kwargs)
    return HeadBinding(**fields)


def candidates(a=True, b=True, abstain=True, slow=True):
    return (Candidate('a', 'action', a), Candidate('b', 'action', b),
            Candidate('wait', 'abstain', abstain), Candidate('slow', 'slow_path', slow))


class RuntimeQualification(unittest.TestCase):
    def test_01_role_registry_matches_audited_rust(self):
        if SOURCE_ROOT is None:
            self.skipTest('pinned source not found; pass --repository-root or --requirements-dir')
        file = SOURCE_ROOT / 'hepta-types/src/cell_role.rs'
        if not file.exists():
            self.skipTest('pinned Rust source not installed; this source check is not passed')
        source = file.read_text()
        blob = file.read_bytes()
        actual = hashlib.sha1(b'blob ' + str(len(blob)).encode() + b'\0' + blob).hexdigest()
        self.assertEqual(actual, SOURCE_BLOBS['cell_role.rs'])
        block = source.split('pub enum CellRoleV1 {', 1)[1].split('}', 1)[0]
        names = re.findall(r'^\s*([A-Z][A-Za-z]+),', block, re.M)
        self.assertEqual(names, [x.name for x in CellRole])
        self.assertEqual(len(ROLE_NAMES), 11)
        for role in CellRole:
            self.assertIn('Self::' + role.name + ' => ' + str(int(role)), source)
            self.assertIn('Self::' + role.name + ' => "' + ROLE_NAMES[int(role)] + '"', source)
        METRICS['actual_rust_roles'] = names

    def test_02_bounds_match_rust(self):
        if SOURCE_ROOT is None:
            self.skipTest('pinned source not found; pass --repository-root or --requirements-dir')
        files = {name: relative for name, relative in SOURCE_FILES.items() if name != 'cell_role.rs'}
        if any(not (SOURCE_ROOT / file).exists() for file in files.values()):
            self.skipTest('pinned Rust source not installed')
        sources = {key: (SOURCE_ROOT / file).read_text() for key, file in files.items()}
        for marker in ('MAX_CELL_HEAD_INPUT_WIDTH_V1: usize = 4_096',
                       'MAX_CELL_HEAD_ACTION_WIDTH_V1: usize = 16',
                       'MAX_CELL_HEAD_PARAMS_V1: usize = 262_144'):
            self.assertIn(marker, sources['cell_head.rs'])
        self.assertIn('MAX_INPUT_FEATURES: usize = 512', sources['runtime_types.rs'])
        self.assertIn('(1..=256).contains(&self.drive_q24.len())', sources['cell_types.rs'])
        self.assertIn('MAX_SHARED_ENCODER_FEATURES_V1: usize = 4_096', sources['shared_encoder.rs'])
        self.assertIn('MAX_STABLE_ID_BYTES: usize = 128', sources['identity.rs'])
        self.assertIn('monotonic_identity!(Generation)', sources['identity.rs'])
        for name, file in files.items():
            blob = (SOURCE_ROOT / file).read_bytes()
            actual = hashlib.sha1(b'blob ' + str(len(blob)).encode() + b'\0' + blob).hexdigest()
            self.assertEqual(actual, SOURCE_BLOBS[name])
        METRICS['rust_source_binding'] = dict(commit=SOURCE_COMMIT, blobs=SOURCE_BLOBS)

    def test_03_q24_exact_limits_and_no_clipping(self):
        self.assertEqual(quantize_q24((-8., 0., 8.)), (-Q24_LIMIT, 0, Q24_LIMIT))
        for values in ((8. + 1e-12,), (-8. - 1e-12,), (math.nan,), (math.inf,), ()):
            with self.assertRaises(ContractError):
                quantize_q24(values)
        for values in ((True,), (1.,), (Q24_LIMIT + 1,), ()):
            with self.assertRaises(ContractError):
                q24_vector(values)
        self.assertEqual(quantize_q24((.5 / Q24, 1.5 / Q24, -.5 / Q24)), (0, 2, 0))

    def test_04_old_runtime_limit_is_not_silently_widened(self):
        self.assertEqual(binding(input_width=4096).input_width, 4096)
        binding(input_width=512, output_width=256, port='legacy_neuron_runtime_v1')
        for fields in (dict(input_width=513, port='legacy_neuron_runtime_v1'),
                       dict(input_width=4097), dict(input_width=True),
                       dict(output_width=257, port='legacy_neuron_runtime_v1'),
                       dict(output_width=4097)):
            with self.assertRaises(ContractError):
                binding(**fields)

    def test_05_bindings_reject_empty_and_malformed_identities(self):
        for fields in (dict(generation=-1), dict(generation=0), dict(generation=True), dict(encoder_digest='0' * 64),
                       dict(weights_digest='bad'), dict(input_units_digest='A' * 64)):
            with self.assertRaises(ContractError):
                binding(**fields)
        for value in ('bad id', 'non/ascii', '中文', 'a'*129, ''):
            with self.assertRaises(ContractError):
                Candidate(value, 'action', True)

    def test_06_missing_modality_is_distinct_from_observed_zero(self):
        widths = dict(image=2, event=1)
        absent = pack_projected_modalities(widths, dict(image=None, event=(1.,)))
        zero = pack_projected_modalities(widths, dict(image=(0., 0.), event=(1.,)))
        self.assertEqual(absent[:3], zero[:3])
        self.assertEqual(absent[-2:], (1., 0.))
        self.assertEqual(zero[-2:], (0., 0.))
        with self.assertRaises(ContractError):
            pack_projected_modalities(widths, dict(event=(1.,)))
        with self.assertRaises(ContractError):
            pack_projected_modalities({'x': 1024, 'y': 1024, 'z': 1024, 'w': 1024},
                                      dict(x=None, y=None, z=None, w=None))

    def test_07_event_time_and_sequence_preserved(self):
        clock = EventClock()
        self.assertIsNone(clock.commit(event(1, 100)))
        self.assertEqual(clock.commit(event(2, 100)), 0.)
        self.assertEqual(clock.commit(event(3, 1_000_100)), 1.)
        for bad in (event(4, 1_000_099), event(5, 1_000_101), event(3, 1_000_100),
                    event(4, 1_000_101, features=binding(generation=2)),
                    event(4, 1_000_101, features=binding(input_units_digest=digest('other-units'))),
                    event(4, 1_000_101, scope=EventScope('agent', 'other-run', digest('principal'), 'stream'))):
            with self.assertRaises(ContractError):
                clock.commit(bad)
            self.assertEqual(clock.previous.logical_sequence, 3)

    def test_08_physical_time_units_and_unknown_interval(self):
        self.assertEqual(elapsed_time_features(None, (1, 10)), (1., 0., 0.))
        self.assertEqual(elapsed_time_features(0, (1, 10)), (0., 0., 0.))
        self.assertEqual(elapsed_time_features(1, (1, 10)), (0., .5, 1/11))
        self.assertTrue(all(math.isfinite(x) and 0 <= x <= 1 for x in
                            elapsed_time_features(1e300, (1e-300, 1e300))))
        for delta, scales in ((-1, (1,)), (1, (0,)), (math.nan, (1,))):
            with self.assertRaises(ContractError):
                elapsed_time_features(delta, scales)

    def test_09_physical_memory_uses_previous_hold_not_future_observation(self):
        bank = PhysicalMemoryBank(1, (1., 10.))
        self.assertEqual(bank.observe(event(1, 0), (1.,)), ((0.,), (0.,)))
        output = bank.observe(event(2, 1_000_000), (-8.,))
        self.assertAlmostEqual(output[0][0], 1 - math.exp(-1), places=15)
        self.assertAlmostEqual(output[1][0], 1 - math.exp(-.1), places=15)
        self.assertGreater(output[0][0], 0)  # New -8 did not drive the old interval.

    def test_10_physical_memory_semigroup_and_range(self):
        direct, split = PhysicalMemoryBank(2, (.01, 1, 1000)), PhysicalMemoryBank(2, (.01, 1, 1000))
        for bank in (direct, split):
            bank.observe(event(1, 0), (8., -8.))
        expected = direct.observe(event(2, 2_000_000), (8., -8.))
        split.observe(event(2, 700_000), (8., -8.))
        actual = split.observe(event(3, 2_000_000), (8., -8.))
        error = max(abs(a-b) for rowa,rowb in zip(actual,expected) for a,b in zip(rowa,rowb))
        self.assertLess(error, 2e-15)
        METRICS['physical_memory_semigroup_max_abs'] = error
        rng = random.Random(42)
        micros = 2_000_000
        for sequence in range(4, 504):
            micros += rng.randrange(10_000_000)
            out = split.observe(event(sequence, micros), (rng.uniform(-8,8), rng.uniform(-8,8)))
            self.assertTrue(all(math.isfinite(x) and -8 <= x <= 8 for row in out for x in row))

    def test_11_representation_is_equal_width_bounded_numeric_channel(self):
        out = export_representation((-8., 8.), (.25, -.25))
        self.assertEqual(out.drive_q24, (-Q24_LIMIT, Q24_LIMIT))
        for drive, prediction in (((0.,), (0.,0.)), ((0.,)*257,(0.,)*257), ((9.,),(0.,))):
            with self.assertRaises(ContractError):
                export_representation(drive, prediction)

    def test_12_legal_action_mask_precedes_logit_selection(self):
        result = export_cell_head(head(), binding(), (7., -1.), .25, .1, candidates(a=False))
        self.assertEqual(result.selected_candidate, 'b')
        self.assertEqual(result.status, 'action_proposal')
        self.assertEqual(result.authority, 'advisory_only')
        self.assertEqual(sum(row[2] for row in result.policy_ppm), 1_000_000)
        self.assertEqual(result.policy_ppm[0][2], 0)

    def test_13_uncertainty_abstains_and_equal_threshold_is_admitted(self):
        self.assertEqual(export_cell_head(head(), binding(), (1,2), 0, .5, candidates()).selected_candidate, 'b')
        result = export_cell_head(head(), binding(), (1,2), 0, .5001, candidates())
        self.assertEqual(result.selected_candidate, 'wait')
        self.assertEqual(result.reason, 'uncertainty_exceeds_threshold')
        with self.assertRaises(ContractError):
            export_cell_head(head(), binding(), (1,2), 0, -1e-20, candidates())

    def test_14_no_calibration_does_not_manufacture_confidence(self):
        result = export_cell_head(head(calibration_artifact_digest=None), binding(), (1,2), 0, 0, candidates())
        self.assertEqual(result.status, 'abstain')
        self.assertFalse(result.calibration_declared)
        self.assertEqual(result.reason, 'no_calibration_artifact')
        self.assertNotIn('confidence_ppm', asdict(result))

    def test_15_fallback_masks_remain_binding(self):
        slow = export_cell_head(head(), binding(), (1,2), 0, 1, candidates(abstain=False))
        self.assertEqual((slow.status,slow.selected_candidate), ('slow_path','slow'))
        reject = export_cell_head(head(), binding(), (1,2), 0, 1, candidates(abstain=False,slow=False))
        self.assertEqual(reject.status, 'rejected')
        self.assertIsNone(reject.selected_candidate)
        self.assertEqual(sum(row[2] for row in reject.policy_ppm), 0)
        self.assertEqual(export_cell_head(head(), binding(), (1,2), 0, 0,
                                         candidates(a=False,b=False)).status, 'abstain')

    def test_16_head_binding_and_action_identity_rejected_before_export(self):
        for changes in (dict(generation=2), dict(weights_digest=digest('other-weight')),
                        dict(objective_digest=digest('other-objective')),
                        dict(normalization_digest=digest('other-normalization'))):
            with self.assertRaises(ContractError):
                export_cell_head(head(), binding(**changes), (1,2), 0, 0, candidates())
        with self.assertRaises(ContractError):
            export_cell_head(head(action_ids=('a','foreign')), binding(), (1,2), 0, 0, candidates())
        with self.assertRaises(ContractError):
            head(action_ids=tuple('a'+str(i) for i in range(17)))

    def test_17_shared_cells_reuse_one_immutable_feature_tuple(self):
        ids = tuple('cell-'+str(i) for i in range(4096))
        shared = export_shared_readout(event(), (.1,.2), ids)
        self.assertIs(shared.for_cell(ids[0]), shared.for_cell(ids[-1]))
        with self.assertRaises(ContractError):
            shared.for_cell('not-a-member')
        with self.assertRaises(ContractError):
            export_shared_readout(event(), (.1,.2), ('dup','dup'))
        with self.assertRaises(ContractError):
            export_shared_readout(event(), (.1,), ('cell',))

    def test_18_registry_does_not_claim_eleven_trained_heads(self):
        rows = declared_role_inventory({CellRole.Value:digest('actual-artifact-declared')})
        self.assertEqual(len(rows),11)
        self.assertEqual(sum(row['status']=='no_trained_artifact' for row in rows),10)
        self.assertEqual(rows[int(CellRole.Value)]['status'], 'artifact_declared_not_evaluated')
        with self.assertRaises(TypeError):
            rows[0]['status']='trained'

    def make_model(self):
        torch.manual_seed(29)
        config = HCSNConfig(width=16,layers=2,input_dim=4,heads={'bridge':{'dim':2,'kind':'mse'}})
        return HCSNStem(config,dtype=torch.float64)

    def test_19_actual_model_single_forward_shared_streaming_matches_full_sequence(self):
        model = self.make_model()
        calls=[]
        hook=model.register_forward_hook(lambda module,args,out:calls.append(1))
        session = SharedStemSession(model,binding(),projection_head='bridge')
        x1=(Q24,0,-Q24,Q24//2);x2=(-Q24, Q24,0,Q24//4)
        first=session.forward(event(1,0),x1,tuple('cell'+str(i) for i in range(4096)))
        self.assertEqual(len(calls),1)
        second=session.forward(event(2,1_000_000),x2,('cell0',))
        self.assertEqual(len(calls),2)
        self.assertEqual(first['shared'].for_cell('cell0'),first['shared'].for_cell('cell4095'))
        self.assertEqual(second['elapsed_seconds'],1.)
        self.assertGreaterEqual(second['model_latency_micros'],1)
        self.assertIsNone(second['resident_bytes'])
        with torch.no_grad():
            full=model(torch.tensor([[x1,x2]],dtype=torch.float64).div(Q24))
        self.assertEqual(second['shared'].features_q24,quantize_q24(full['heads']['bridge'][0,-1].tolist()))
        hook.remove()
        METRICS['actual_model_bridge']={'parameters':sum(p.numel() for p in model.parameters()),
            'layers':2,'width':16,'calls_for_first_4096_cells':1,
            'streaming_full_q24_equal':True,'model_is_trained':False}

    def test_20_session_rejection_does_not_advance_state_or_invoke_model(self):
        model=self.make_model();calls=[]
        hook=model.register_forward_hook(lambda module,args,out:calls.append(1))
        session=SharedStemSession(model,binding(),projection_head='bridge')
        with self.assertRaises(ContractError):
            session.forward(event(),(0,0,0),('cell',))
        self.assertEqual(calls,[])
        self.assertIsNone(session.clock.previous)
        session.forward(event(),(0,0,0,0),('cell',))
        with torch.no_grad():
            model.input_projection.weight.add_(.001)
        with self.assertRaises(ContractError):
            session.forward(event(2,1),(0,0,0,0),('cell',))
        self.assertEqual(len(calls),1)
        self.assertEqual(session.clock.previous.logical_sequence,1)
        hook.remove()

    def test_21_out_of_range_projection_rejected_without_clock_commit(self):
        model=self.make_model()
        with torch.no_grad():
            model.heads['bridge'].weight.zero_();model.heads['bridge'].bias.fill_(9.)
        session=SharedStemSession(model,binding(),projection_head='bridge')
        with self.assertRaises(ContractError):
            session.forward(event(),(0,0,0,0),('cell',))
        self.assertIsNone(session.clock.previous)
        self.assertIsNone(session._state)


def main():
    global SOURCE_ROOT
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',default=str(Path(__file__).with_name('runtime_contract_qualification.json')))
    sources=parser.add_mutually_exclusive_group()
    sources.add_argument('--repository-root',type=Path,
        help='repository checkout containing codex-rs with the pinned Hepta source files')
    sources.add_argument('--requirements-dir',type=Path,
        help='audited source export; either its codex-rs directory or the parent directory')
    args=parser.parse_args()
    try:
        SOURCE_ROOT=resolve_source_root(repository_root=args.repository_root,requirements_dir=args.requirements_dir)
    except ValueError as exc:
        parser.error(str(exc))
    torch.set_num_threads(1)
    start=time.perf_counter()
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(RuntimeQualification)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    status='failed' if not result.wasSuccessful() else 'incomplete' if result.skipped else 'passed'
    payload=dict(status=status,
        tests_run=result.testsRun,failures=len(result.failures),errors=len(result.errors),skipped=len(result.skipped),
        elapsed_seconds=time.perf_counter()-start,torch_version=torch.__version__,metrics=METRICS,
        source_resolution=dict(repository_root=str(args.repository_root) if args.repository_root else None,
            requirements_dir=str(args.requirements_dir) if args.requirements_dir else None,
            resolved_codex_rs=str(SOURCE_ROOT) if SOURCE_ROOT is not None else None,
            expected_commit=SOURCE_COMMIT,verified_by='pinned Git blob bytes; no checkout commit assumption'),
        qualifications=['Test digests are explicitly qualification-only identities, not production signatures.',
                        'This tests a Python research bridge, not Rust FFI/native owner acceptance.',
                        'Physical memory bank is an optional fixed front end; HCSN core weights/dynamics are unchanged.',
                        'No calibration, learned role capability, or foundation-scale quality is inferred.'])
    destination=Path(args.output)
    destination.parent.mkdir(parents=True,exist_ok=True)
    destination.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({key:payload[key] for key in ('status','tests_run','failures','errors','skipped','elapsed_seconds')}))
    raise SystemExit(0 if payload['status']=='passed' else 1)


if __name__=='__main__':
    main()

