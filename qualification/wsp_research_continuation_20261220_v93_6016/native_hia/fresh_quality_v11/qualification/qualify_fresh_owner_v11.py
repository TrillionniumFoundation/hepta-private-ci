"""Finite source qualification, unexecuted until the exact request is approved.

All page/producer responses below are explicit in-process fixtures. No actual
Actor, PMF traversal, process launch, HIA, solver, native code or production is
called. Live failure rollback requires the separately proposed naive endpoint.
"""
from contextlib import contextmanager
from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import patch
import quality_contract_v11 as q
from owner_metadata_v2 import OwnerRejected, wire
from word_patch import TARGET, reference
from f64_norm_v1 import admit_radius
from rn32_target012_binding_v11 import PinnedRN32Endpoint
from fresh_quality_cost_v11 import validate_policy
from fresh_quality_owner_v11 import FreshQualityOwner
from fresh_producer_v11 import FixedFreshProducer, pmf_exact

INPUT_ROOT = OUTPUT = None
GATES = {}
LEASE = {'id': 'EXPLICIT-REFERENCE-FIXTURE-NOT-HIA', 'generation': '0',
         'artifact': {'id': 'fixture-code', 'sha256': 'a' * 64}}


class ReferenceBackend:
    def __init__(self):
        self.artifacts, self.log, self.cap = {}, [], None

    def put(self, raw, kind, metadata):
        ref = {'id': 'fixture-' + str(len(self.artifacts)), **q.pin(raw)}
        self.artifacts[ref['id']] = (bytes(raw), deepcopy(ref))
        return ref

    def read(self, ref):
        raw, original = self.artifacts[ref['id']]
        assert wire(original) == wire(ref)
        return raw

    @contextmanager
    def limited(self, cap):
        assert self.cap is None and cap > 0
        self.cap = cap
        try:
            yield
        finally:
            self.cap = None

    def invoke(self, lease, function, arguments):
        assert self.cap is not None and function == TARGET
        raw = bytes.fromhex(arguments[0]['bytes_hex'])
        status, output = reference(raw, arguments[1]['byte_length'])
        self.log.append({'native_calls': 1, 'child_cpu_ns': 0,
                         'fixture_receipt_not_native_measurement': True})
        return {'termination_confirmed': True, 'status': 'returned', 'values': [status],
                'artifact': deepcopy(lease['artifact']), 'generation': lease['generation'],
                'buffers': [{'argument': 0, 'kind': 'readbuf', 'artifact': self.put(raw, '', {})},
                            {'argument': 1, 'kind': 'mutbuf', 'artifact': self.put(output, '', {})}],
                'test_fixture_only': True, 'real_native_execution': False}


def metrics(mean='1/5', calls='4', risk='1'):
    return {'mean': mean, 'calls': calls, 'pooled_CVaR95_loss': risk}


def stats(candidate=None):
    return {law: {'e6': metrics(), 'candidate': candidate or metrics('1/4', '3', '1')}
            for law in q.LAWS}


class Qualification(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs, cls.binders = {}, {}
        for name in q.ENDPOINTS:
            cls.inputs[name] = {p.name: p.read_bytes() for p in (INPUT_ROOT / name).iterdir()}
            cls.binders[name] = PinnedRN32Endpoint(name, cls.inputs[name])

    def setUp(self):
        self.root = OUTPUT / self._testMethodName
        self.root.mkdir(mode=0o700)
        self.owner = None

    def tearDown(self):
        if self.owner is not None:
            self.owner.close()

    def make(self, endpoint):
        binder = self.binders[endpoint]
        self.backend = ReferenceBackend()
        # Explicit fixture construction, not an alternative production origin.
        producer = FixedFreshProducer.__new__(FixedFreshProducer)
        producer.cfg = {'endpoint': endpoint}
        producer.configuration_sha256 = '5' * 64
        producer.identity = {'test_fixture_only': True, 'configuration_sha256': '5' * 64}
        scope = binder.scope('1' * 64, '2' * 64, '3' * 64, '5' * 64)
        self.owner = FreshQualityOwner(self.root / 'owner.sqlite3', self.backend,
            binder=binder, container_scope=scope, producer=producer)
        head = self.owner.initialize(self.backend.put(binder.parent, '', {}))
        return binder, scope, head

    def fixture_trial(self, endpoint, qualified):
        binder, scope, head = self.make(endpoint)
        context = {'test_fixture_only': True, 'endpoint': endpoint}
        receipt = {'termination_confirmed': True, 'child_launched': False,
                   'qualified': qualified, 'fixture_not_fresh_scientific_evidence': True,
                   'context_sha256': q.pin(wire(context))['sha256']}
        with patch.object(FixedFreshProducer, 'prepare', return_value=context), \
             patch.object(FixedFreshProducer, 'run', return_value=receipt):
            outcome = self.owner.run_trial(head, LEASE)
        return binder, scope, head, outcome

    def test_01_two_frozen_endpoints_and_original_parent(self):
        self.assertEqual(set(self.binders), {'guard_rn32_v92', 'naive_rn32_v91'})
        self.assertEqual(self.binders['guard_rn32_v92'].parent, self.binders['naive_rn32_v91'].parent)
        self.assertNotEqual(self.binders['guard_rn32_v92'].candidate, self.binders['naive_rn32_v91'].candidate)
        with self.assertRaises(RuntimeError): q.endpoint('arbitrary_new_candidate')

    def test_02_both_original_center_storage_gates(self):
        # This is an actual finite integer admission prerequisite, not Actor
        # quality. A false naive gate blocks the proposed real negative trial.
        for name, binder in self.binders.items():
            GATES[name] = admit_radius(binder.candidate_q, binder.parent_q)
            self.assertTrue(GATES[name]['passed'], name + ' is not eligible at the unchanged original radius')
            self.assertEqual(GATES[name]['center_sha256'], q.PARENT_Q['sha256'])

    def test_03_original_byte_sources_cannot_be_swapped(self):
        changed = dict(self.inputs['guard_rn32_v92'])
        changed['CANDIDATE.json.gz'] = self.binders['naive_rn32_v91'].candidate
        with self.assertRaises(OwnerRejected): PinnedRN32Endpoint('guard_rn32_v92', changed)

    def test_04_full_checkpoint_composition_both_directions(self):
        for binder in self.binders.values():
            scope = binder.scope('1' * 64, '2' * 64, '3' * 64, '5' * 64)
            self.assertEqual(binder.assemble(binder.parent, binder.candidate_q, scope), binder.candidate)
            self.assertEqual(binder.assemble(binder.candidate, binder.parent_q, scope, inverse=True), binder.parent)

    def test_05_scope_cannot_change_center_dtype_or_endpoint(self):
        binder = self.binders['guard_rn32_v92']
        scope = binder.scope('1' * 64, '2' * 64, '3' * 64, '5' * 64)
        for field, value in [('dtype', 'f32le'), ('endpoint', 'naive_rn32_v91'),
                             ('norm_center_sha256', binder.selected['candidate_Q147']['sha256']),
                             ('edited_words', 147.0), ('quality_request_key', '1' * 64)]:
            with self.assertRaises(OwnerRejected): binder.validate_scope({**scope, field: value})

    def test_06_complete_cpu_and_inverse_pre_reservation(self):
        policy = validate_policy(q.FIXED_COST)
        self.assertEqual(policy['quality_cpu_cap_ms'] + policy['max_host_cpu_ms'] + 2000, 108000)
        self.assertEqual(2 * policy['max_total_cpu_ms'], 216000)
        self.assertEqual((2 * q.CHILD_LIMITS['actual_Actor_predict_calls_max'],
                          2 * q.CHILD_LIMITS['complete_PMF_calls_max']), (307936, 1416))
        for key in ('max_pages', 'quality_cpu_cap_ms', 'max_total_wall_ms'):
            changed = dict(policy); changed[key] += 1
            with self.assertRaises(OwnerRejected): validate_policy(changed)

    def test_07_exact_quality_both_laws(self):
        self.assertTrue(all(x['passed'] for x in q.compare_exact(stats()).values()))
        pair = stats(); pair['independent']['candidate'] = metrics('1/6', '3', '1')
        self.assertFalse(q.compare_exact(pair)['independent']['passed'])

    def test_08_mean_is_strict_calls_and_risk_are_nonstrict(self):
        self.assertFalse(q.compare_exact(stats(metrics()))['learned']['passed'])
        self.assertTrue(q.compare_exact(stats(metrics('1/4', '4', '1')))['learned']['passed'])
        self.assertFalse(q.compare_exact(stats(metrics('1/4', '4', '5/4')))['learned']['passed'])

    def test_09_actual_full_pmf_values_are_recomputed(self):
        value = {'value': '1/2', 'calls': '2', 'cvar95': '1',
                 'pmf': [{'payoff': '-1', 'mass': '1/4'}, {'payoff': '1', 'mass': '3/4'}]}
        self.assertEqual(str(pmf_exact(value)[1]), '1/2')
        bad = deepcopy(value); bad['value'] = '3/4'
        with self.assertRaises(RuntimeError): pmf_exact(bad)
        bad = deepcopy(value); bad['pmf'].append(bad['pmf'][0])
        with self.assertRaises(RuntimeError): pmf_exact(bad)

    def test_10_passing_fixture_restoration_is_named_cleanup(self):
        binder, scope, head, result = self.fixture_trial('guard_rn32_v92', True)
        self.assertEqual(result['inverse']['reason'], 'QUALITY_PASSED_ISOLATED_TRIAL_RESTORED')
        self.assertTrue(result['inverse']['quality_qualified'])
        self.assertEqual(self.owner.read(result['inverse']['inverse_artifact']), binder.parent)
        self.assertEqual(self.owner.inspect()['epoch'], 3)

    def test_11_failed_fixture_takes_same_owner_automatic_inverse(self):
        binder, scope, head, result = self.fixture_trial('naive_rn32_v91', False)
        self.assertEqual(result['inverse']['reason'], 'QUALITY_FAILED_AUTOMATIC_INVERSE')
        cost = self.owner.budget_status(scope['stage_request_key'])
        self.assertEqual(cost['status'], 'complete')
        self.assertEqual(cost['pages_charged'], 2)
        self.assertEqual(len(cost['quality_calls']), 1)
        self.assertEqual(cost['quality_cpu_charged_ns'], 91000000000)
        self.assertEqual(self.owner.read(result['inverse']['inverse_artifact']), binder.parent)

    def test_12_retained_unknown_fixture_cannot_inverse_or_restart(self):
        binder, scope, head = self.make('guard_rn32_v92')
        with patch.object(FixedFreshProducer, 'prepare', return_value={'test_fixture_only': True}), \
             patch.object(FixedFreshProducer, 'run', side_effect=RuntimeError('explicit unconfirmed response fixture')):
            with self.assertRaises(RuntimeError): self.owner.run_trial(head, LEASE)
        self.assertEqual(len(self.backend.log), 1)
        self.assertEqual(self.owner.budget_status(scope['stage_request_key'])['status'], 'unknown')
        with self.assertRaises(OwnerRejected): self.owner.run_trial(head, LEASE)
        self.assertEqual(len(self.backend.log), 1)

    def test_13_caller_quality_api_is_not_available(self):
        self.make('guard_rn32_v92')
        with self.assertRaises(OwnerRejected): self.owner.decide('caller-key', {}, {'sha256': 'a' * 64})
        with self.assertRaises(OwnerRejected): self.owner.raw.reject_unqualified('caller-key', {}, {})
        self.assertEqual(len(self.backend.log), 0)

    def test_14_lifecycle_replay_does_not_reset_charges(self):
        binder, scope, head, result = self.fixture_trial('guard_rn32_v92', True)
        cost = self.owner.budget_status(scope['stage_request_key'])
        with self.assertRaises(OwnerRejected): self.owner.run_trial(head, LEASE)
        self.assertEqual(self.owner.budget_status(scope['stage_request_key']), cost)
        self.assertEqual(len(self.backend.log), 2)
