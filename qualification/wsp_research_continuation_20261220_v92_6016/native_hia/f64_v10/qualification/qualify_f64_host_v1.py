"""Ten new binder/norm/whole-owner qualifications, prepared but unexecuted.

The retained F64 kernel and its old24 native cases are not rerun. ReferenceBackend
is an explicit Python fixture. No Actor, solver, fault injection, model/gradient,
remote operation or production adoption occurs here.
"""
from contextlib import contextmanager
from copy import deepcopy
from fractions import Fraction
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'candidate'))
from owner_metadata_v2 import OwnerRejected, wire
from word_patch import TARGET, reference
from f64_norm_v1 import units, squared_units, admit_radius, INTEGER_BITS
from target012_input_pins_v1 import INPUT_PINS
from target012_binding_v1 import (PinnedTarget012, PARENT, CANDIDATE, PARENT_THETA,
                                 CANDIDATE_THETA, CANDIDATE_NETWORK, model,
                                 q_bytes, network_bytes, protected_bytes, replace_q)
from whole_f64_joint_owner_v1 import WholeJointF64CostOwner, unqualified_decision

OUTPUT = None
POLICY = {'schema': 'hepta.wsp.transaction-cost-contract.v2', 'max_pages': 2,
          'max_native_calls': 2, 'max_total_cpu_ms': 7000, 'max_host_cpu_ms': 5000,
          'max_total_wall_ms': 12000, 'per_page_wall_ms': 500,
          'cleanup_reserve_ms': 5000, 'host_cleanup_cpu_ms': 10}
LEASE = {'id': 'EXPLICIT-PYTHON-FIXTURE-NOT-A-HIA-LEASE', 'generation': '0',
         'artifact': {'id': 'fixture-code', 'sha256': 'a' * 64}}


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


class ReferenceBackend:
    def __init__(self):
        self.artifacts, self.log, self.cap = {}, [], None

    def put(self, raw, kind, metadata):
        ref = {'id': 'fixture-' + str(len(self.artifacts)), **pin(raw)}
        self.artifacts[ref['id']] = (bytes(raw), deepcopy(ref), kind, deepcopy(metadata))
        return ref

    def read(self, ref):
        raw, original, _kind, _metadata = self.artifacts[ref['id']]
        if wire(original) != wire(ref):
            raise AssertionError('fixture artifact identity changed')
        return raw

    @contextmanager
    def limited(self, milliseconds):
        assert self.cap is None and type(milliseconds) is int and milliseconds > 0
        self.cap = milliseconds
        try:
            yield
        finally:
            self.cap = None

    def invoke(self, lease, function, arguments):
        assert self.cap is not None and function == TARGET
        raw = bytes.fromhex(arguments[0]['bytes_hex'])
        status, output = reference(raw, arguments[1]['byte_length'])
        result = {'termination_confirmed': True, 'status': 'returned', 'values': [status],
                  'artifact': deepcopy(lease['artifact']), 'generation': lease['generation'],
                  'buffers': [{'argument': 0, 'kind': 'readbuf', 'artifact': self.put(raw, 'fixture-input', {})},
                              {'argument': 1, 'kind': 'mutbuf', 'artifact': self.put(output, 'fixture-output', {})}],
                  'test_fixture_only': True, 'real_native_execution': False}
        self.log.append({'native_calls': 1, 'child_cpu_ns': 0, 'timeout_ms': self.cap,
                         'fixture_receipt_not_native_measurement': True})
        return result


class F64Qualification(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = {name: (HERE / name).read_bytes() for name in INPUT_PINS}
        cls.binder = PinnedTarget012(cls.inputs)
        cls.scope = cls.binder.scope('3' * 64, '4' * 64)

    def setUp(self):
        self.root = OUTPUT / self._testMethodName
        self.root.mkdir(mode=0o700)
        self.owner = None
        self.backend = ReferenceBackend()
        self.trusted = set()

    def tearDown(self):
        if self.owner is not None:
            self.owner.close()

    def create(self, policy=None):
        def validator(raw):
            if pin(raw)['sha256'] not in self.trusted:
                raise OwnerRejected('E_TEST_UNTRUSTED', 'fixture decision not admitted')
            return json.loads(raw)
        self.owner = WholeJointF64CostOwner(self.root / 'owner.sqlite3', self.backend,
            quality_validator=validator, cost_contract=policy or POLICY,
            binder=self.binder, container_scope=self.scope)
        return self.owner.initialize(self.backend.put(self.inputs[PARENT], 'fixture-parent', {}))

    def refusal(self, code, function):
        with self.assertRaises(OwnerRejected) as caught:
            function()
        self.assertEqual(caught.exception.code, code)

    def test_01_original_models_Q147_layout_and_protected_body(self):
        parent, candidate = model(self.inputs[PARENT]), model(self.inputs[CANDIDATE])
        self.assertEqual(q_bytes(parent), self.inputs[PARENT_THETA])
        self.assertEqual(q_bytes(candidate), self.inputs[CANDIDATE_THETA])
        self.assertEqual(network_bytes(candidate), self.inputs[CANDIDATE_NETWORK])
        self.assertEqual(protected_bytes(parent), protected_bytes(candidate))
        self.assertEqual((self.scope['network_words'], self.scope['edited_words'], self.scope['shape']),
                         (4324, 147, [3, 49]))
        self.assertFalse(self.binder.producer_evidence['fresh_runtime_equivalence_attested'])
        self.assertFalse(self.binder.producer_evidence['model_quality_admitted'])

    def test_02_exact_whole_binary64_units_and_capacity(self):
        self.assertEqual(units(0), units(1 << 63))
        self.assertEqual(units(1), 1)
        self.assertEqual(units(0x0010000000000000), 1 << 52)
        self.assertEqual(units(0x3FF0000000000000), 1 << 1074)
        self.assertEqual(units(0xBFF0000000000000), -(1 << 1074))
        # A finite F64 word can contain an F32-Inf low half. This checks the
        # new norm decoder, not a repeat native-kernel qualification.
        self.assertEqual(units(0x3FF000007F800000), ((1 << 52) | 0x7F800000) << 1022)
        for bad in [True, -1, 1 << 64, 0x7FF0000000000000, 0xFFF0000000000000,
                    0x7FF8000000000001, 0x7FF0000000000001]:
            with self.assertRaises(ValueError):
                units(bad)
        maximum = 0x7FEFFFFFFFFFFFFF
        positive = struct.pack('<147Q', *([maximum] * 147))
        negative = struct.pack('<147Q', *([maximum | (1 << 63)] * 147))
        exact = squared_units(positive, negative)
        self.assertEqual(exact, 147 * (2 * ((1 << 2098) - (1 << 2045))) ** 2)
        self.assertLessEqual(exact.bit_length(), 4206)
        self.assertEqual(INTEGER_BITS, 4224)

    def test_03_original_center_radius_matches_archived_exact_audit(self):
        gate = admit_radius(self.inputs[CANDIDATE_THETA], self.inputs[PARENT_THETA])
        self.assertTrue(gate['passed'])
        audit = json.loads(self.inputs['evidence/STORAGE_AUDIT_RESULT.json'])['exact_displacement_squared']
        self.assertEqual(Fraction(int(gate['sum_squared_integer']), 1 << 2148),
                         Fraction(int(audit['numerator']), int(audit['denominator'])))
        self.assertEqual(admit_radius(self.inputs[PARENT_THETA], self.inputs[PARENT_THETA])['sum_squared_integer'], '0')
        huge = struct.pack('<147Q', *([0x7FEFFFFFFFFFFFFF] * 147))
        self.assertFalse(admit_radius(huge, self.inputs[PARENT_THETA])['passed'])
        with self.assertRaises(ValueError):
            admit_radius(self.inputs[CANDIDATE_THETA], self.inputs[CANDIDATE_THETA])
        with self.assertRaises(ValueError):
            admit_radius(self.inputs[CANDIDATE_THETA], self.inputs[PARENT_THETA], radius_squared_exact='1')

    def test_04_full_gzip_composition_and_exact_inverse_no_recompression(self):
        self.assertEqual(self.binder.assemble(self.inputs[PARENT], self.inputs[CANDIDATE_THETA], self.scope),
                         self.inputs[CANDIDATE])
        self.assertEqual(self.binder.assemble(self.inputs[CANDIDATE], self.inputs[PARENT_THETA],
                                             self.scope, inverse=True), self.inputs[PARENT])
        wrong = bytearray(self.inputs[CANDIDATE_THETA]); wrong[0] ^= 1
        self.refusal('E_WSP_F64_NATIVE', lambda: self.binder.assemble(self.inputs[PARENT], bytes(wrong), self.scope))

    def test_05_all_fixed_source_and_evidence_bytes_required(self):
        names = [PARENT, CANDIDATE, CANDIDATE_THETA,
                 'evidence/PRECISION_RESULT.json', 'retained/materials/source_closure/SOURCE_IDENTITY.json']
        for name in names:
            changed = dict(self.inputs)
            raw = bytearray(changed[name]); raw[-1] ^= 1
            changed[name] = bytes(raw)
            self.refusal('E_WSP_F64_INPUTS', lambda: PinnedTarget012(changed))
        missing = dict(self.inputs); del missing[names[-1]]
        self.refusal('E_WSP_F64_INPUTS', lambda: PinnedTarget012(missing))

    def test_06_typed_scope_cannot_change_dtype_shape_center_or_producer(self):
        for field, bad in [('dtype', 'f32le'), ('norm_center_sha256', self.scope['candidate_theta_sha256']),
                           ('shape', [147]), ('edited_words', 147.0), ('network_words', 4324.0),
                           ('producer_evidence_sha256', '0' * 64), ('parent_sha256', '0' * 64),
                           ('stage_request_key', '3' * 63), ('inverse_request_key', '3' * 64)]:
            scope = {**self.scope, field: bad}
            self.refusal('E_WSP_F64_SCOPE', lambda: self.binder.validate_scope(scope))
        self.refusal('E_WSP_F64_SCOPE', lambda: self.binder.validate_scope({**self.scope, 'extension': True}))

    def test_07_whole_write_set_checked_before_any_backend_effect(self):
        head = self.create()
        original = self.binder.edits()
        bad_word = deepcopy(original); bad_word[-1][2] ^= 1
        for edits in [original[:1], list(reversed(original)), bad_word, original + [original[-1]]]:
            self.refusal('E_WSP_F64_WRITE_SET', lambda: self.owner.stage(self.scope['stage_request_key'], head,
                LEASE, edits, candidate_sha256=self.scope['candidate_sha256']))
        self.assertEqual(self.backend.log, [])
        self.assertEqual(self.owner.inspect(), head)

    def test_08_complete_model_forward_inverse_and_replay_same_cost_owner(self):
        head = self.create()
        staged = self.owner.stage(self.scope['stage_request_key'], head, LEASE, self.binder.edits(),
                                  candidate_sha256=self.scope['candidate_sha256'])
        self.assertEqual(self.backend.read(staged['candidate_artifact']), self.inputs[CANDIDATE])
        self.assertEqual(staged['head']['artifact'], head['artifact'])
        self.assertEqual(len(staged['pages']), 1)
        self.assertEqual(self.owner.stage(self.scope['stage_request_key'], head, LEASE, self.binder.edits(),
                                          candidate_sha256=self.scope['candidate_sha256']), staged)
        self.assertEqual(len(self.backend.log), 1)
        raw = wire(unqualified_decision(self.scope))
        self.trusted.add(pin(raw)['sha256'])
        decision = self.backend.put(raw, 'explicit-unqualified-fixture', {})
        inverse = self.owner.reject_unqualified(self.scope['inverse_request_key'], staged['head'], decision)
        self.assertEqual(self.backend.read(inverse['inverse_artifact']), self.inputs[PARENT])
        self.assertEqual(inverse['head']['artifact'], head['artifact'])
        self.assertEqual((inverse['head']['generation'], inverse['head']['epoch']), (0, 2))
        self.assertFalse(inverse['model_quality_admitted'])
        self.assertFalse(inverse['production_applied'])
        self.assertEqual(self.owner.reject_unqualified(self.scope['inverse_request_key'], staged['head'], decision), inverse)
        cost = self.owner.budget_status(self.scope['stage_request_key'])
        self.assertEqual((cost['pages_charged'], cost['native_calls_charged'], len(self.backend.log)), (2, 2, 2))
        self.assertEqual(cost['status'], 'complete')
        (self.root / 'FIXTURE_COMPLETED.json').write_bytes(wire({'stage': staged, 'inverse': inverse,
            'budget': cost, 'real_hia_calls': 0, 'model_calls': 0}) + b'\n')

    def test_09_inverse_reserved_before_effect_no_new_key_or_adoption(self):
        policy = {**POLICY, 'max_pages': 1, 'max_native_calls': 1}
        head = self.create(policy)
        self.refusal('E_WSP_COST_PREFLIGHT', lambda: self.owner.stage(self.scope['stage_request_key'], head,
            LEASE, self.binder.edits(), candidate_sha256=self.scope['candidate_sha256']))
        self.refusal('E_WSP_F64_SCOPE', lambda: self.owner.stage('5' * 64, head,
            LEASE, self.binder.edits(), candidate_sha256=self.scope['candidate_sha256']))
        self.refusal('E_WSP_F64_NO_ACCEPT', lambda: self.owner.decide(None, None, None))
        self.refusal('E_WSP_F64_NAMESPACE', lambda: WholeJointF64CostOwner(
            self.root / 'owner.sqlite3', self.backend, quality_validator=lambda _x: None,
            cost_contract=POLICY, binder=self.binder, container_scope=self.scope))
        self.assertEqual(self.backend.log, [])
        self.assertEqual(self.owner.inspect(), head)

    def test_10_signed_zero_and_nonQ_fields_are_not_numerically_conflated(self):
        parent = model(self.inputs[PARENT])
        # Helper-only synthetic layout: never admitted as the original model.
        words = struct.pack('<147Q', *([1 << 63] * 147))
        composed = replace_q(parent, words)
        self.assertEqual(q_bytes(composed), words)
        self.assertEqual(protected_bytes(composed), protected_bytes(parent))
        positive = deepcopy(parent); negative = deepcopy(parent)
        positive['network']['b2'][3] = 0.0
        negative['network']['b2'][3] = -0.0
        self.assertNotEqual(protected_bytes(positive), protected_bytes(negative))
        wrong = bytearray(self.inputs[PARENT]); wrong[-1] ^= 1
        self.refusal('E_WSP_F64_PARENT', lambda: self.binder.admit(bytes(wrong), self.binder.edits(), self.scope))


def run(output):
    global OUTPUT
    OUTPUT = Path(output)
    OUTPUT.mkdir(mode=0o700, exist_ok=False)
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(F64Qualification)
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    raw = stream.getvalue().encode()
    (OUTPUT / 'finite_tests.stdout').write_bytes(raw)
    return {'tests_run': result.testsRun, 'failures': len(result.failures), 'errors': len(result.errors),
            'successful': result.wasSuccessful(), 'stdout': pin(raw),
            'real_HIA_calls': 0, 'real_native_calls': 0, 'Actor_calls': 0,
            'model_training_calls': 0, 'production_changes': 0}
