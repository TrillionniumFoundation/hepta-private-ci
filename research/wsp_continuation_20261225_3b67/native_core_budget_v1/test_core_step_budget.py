"""Prepared bounded engineering tests. Importing this file does not run tests.

Run only from a separately assembled, pinned overlay installation after review.
No LDL159, floating-point oracle, model, optimizer, native image, or dataset is
used. Tiny actual Core calls distinguish successful return from finite stops.
"""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from hepta.hia_core_step_budget import (
    FIELD, POLICY_SCHEMA, DEFAULT_PROFILE, RESEARCH_PROFILE, DEFAULT_STEPS,
    RESEARCH_MAX_STEPS, CoreStepBudgetRejected, checked_policy, context_policy,
    check_context, check_reference_request, check_reference_report_policy,
    require_hosted_observation_policy)
from hepta.hia_agent_service import HIAAgentService, _vm_observation
from hepta.hia_agent_runner import run_reference_batch
from hepta.hia_agent_store import AgentRejected
from hepta.hia_opcodes import (
    EXECUTION_RESOURCE_FIELDS, ExecutionObservationRejected,
    validate_execution_observation)
from hepta.hia_program import HIAProgramRejected
from hepta.hia_program_runtime import execute_program


TINY = '''hia-asm.v1 hepta.hia.program.v8 explicit_core_tick_contract
fn copy_one(src:readbuf,dst:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(src:readbuf,dst:mutbuf)
  index:usize = const() {"value":0}
  value:u8 = buffer.load(src,index)
  _ = buffer.store(dst,index,value)
  status:u32 = const() {"value":0}
  ret(status)
end
fn scalar() -> (u32) effects() entry(entry)
block entry()
  status:u32 = const() {"value":0}
  ret(status)
end
'''
EXPORTS = (('copy_one', 1),)
CASE = {'function': 'copy_one', 'arguments': [{'bytes_hex': '7f'}, {'bytes_hex': 'a5'}]}
SCALAR_CASE = {'function': 'scalar', 'arguments': []}


def policy(count, profile=RESEARCH_PROFILE):
    return {'schema': POLICY_SCHEMA, 'profile': profile, FIELD: count}


def program():
    from hepta.hia_agent_assembly import assemble_program
    return assemble_program(TINY)


def workload():
    return {'schema': 'hepta.hia.agent.workload.v2',
            'foreign_buffer_exports': [{'function': 'copy_one', 'max_buffer_bytes': 1}],
            'cases': [deepcopy(CASE)], 'warmup_iterations': 0, 'repetitions': 1}


def context_arguments(service, key, count=None):
    objective = {'schema': 'hepta.hia.agent.objective.v1', 'metric': 'artifact_bytes',
                 'required_claims': ['core_admission'], 'allow_unchanged': True,
                 'min_improvement_ratio': 0.0}
    cost = {'schema': 'hepta.hia.agent.cost-policy.v1', 'external_costs': {
        'model_tokens': None, 'model_wall_ns': None, 'discovery_wall_ns': None},
        'external_costs_complete': False, 'expected_invocations': '0'}
    budget = {'max_candidates': 1, 'max_model_tokens': 0, 'max_total_wall_ms': 60000,
              'max_native_wall_ms': 1000, 'max_memory_bytes': str(256 * 1024**2),
              'cost_policy': service.store.json(cost, 'core-budget-test-data')}
    if count is not None:
        budget[FIELD] = count
    return {'catalog_sha256': service.catalog_sha256, 'request_key': key,
            'compiler_profile': service.profiles['compiler'],
            'target_profile': service.profiles['target'], 'baseline_program': None,
            'workload': service.store.json(workload(), 'core-budget-test-data'),
            'objective': service.store.json(objective, 'core-budget-test-data'),
            'budget': budget}


class CoreBudgetContractTests(unittest.TestCase):
    def test_authority_caps_and_exact_integer_types(self):
        self.assertIsNone(context_policy({}, None, EXPORTS))
        self.assertEqual(context_policy({}, RESEARCH_PROFILE, EXPORTS), policy(DEFAULT_STEPS))
        for count in (1, DEFAULT_STEPS):
            self.assertEqual(context_policy({FIELD: count}, None, EXPORTS),
                             policy(count, DEFAULT_PROFILE))
        self.assertEqual(context_policy({FIELD: RESEARCH_MAX_STEPS}, RESEARCH_PROFILE, EXPORTS),
                         policy(RESEARCH_MAX_STEPS))
        for count in (True, False, 1.0, '1', 0, -1, DEFAULT_STEPS + 1, 10**1000):
            with self.subTest(default_bad=count), self.assertRaises(CoreStepBudgetRejected):
                context_policy({FIELD: count}, None, EXPORTS)
        for count in (True, 1.0, 0, -1, RESEARCH_MAX_STEPS + 1, 10**1000):
            with self.subTest(research_bad=count), self.assertRaises(CoreStepBudgetRejected):
                context_policy({FIELD: count}, RESEARCH_PROFILE, EXPORTS)
        with self.assertRaises(CoreStepBudgetRejected):
            context_policy({FIELD: 10}, RESEARCH_PROFILE, ())
        with self.assertRaises(CoreStepBudgetRejected):
            context_policy({}, 'caller-invented-profile', EXPORTS)

    def test_retained_policy_and_selector_binding(self):
        context = {'budget': {FIELD: 41}, 'foreign_buffer_exports': [list(x) for x in EXPORTS],
                   'core_step_administrator_profile': RESEARCH_PROFILE,
                   'core_step_policy': policy(41)}
        self.assertEqual(check_context(context, RESEARCH_PROFILE), policy(41))
        mutations = []
        for field, value in (('core_step_policy', policy(42)),
                             ('core_step_administrator_profile', DEFAULT_PROFILE)):
            bad = deepcopy(context); bad[field] = value; mutations.append(bad)
        bad = deepcopy(context); bad['budget'][FIELD] = 42; mutations.append(bad)
        bad = deepcopy(context); del bad['core_step_policy']; mutations.append(bad)
        for bad in mutations:
            with self.subTest(bad=bad), self.assertRaises(CoreStepBudgetRejected):
                check_context(bad, RESEARCH_PROFILE)
        with self.assertRaises(CoreStepBudgetRejected):
            check_context(context, None)
        default = {'budget': {}, 'foreign_buffer_exports': [list(x) for x in EXPORTS]}
        self.assertIsNone(check_context(default, None))
        with self.assertRaises(CoreStepBudgetRejected):
            check_context(default, RESEARCH_PROFILE)

    def test_policy_is_not_native_execution_authority(self):
        for mode in ('native', 'selfhost-scalar-leaf-execution', 'unknown'):
            with self.subTest(mode=mode), self.assertRaises(CoreStepBudgetRejected):
                check_reference_request(mode, policy(100), EXPORTS)
        with self.assertRaises(CoreStepBudgetRejected):
            check_reference_request('reference', policy(100), ())
        selected = 'hepta.hia_execution_observation_selection.selected_execution_observation'
        with patch(selected, return_value=object()):
            with self.assertRaises(CoreStepBudgetRejected):
                require_hosted_observation_policy(policy(100))
            with self.assertRaises(ExecutionObservationRejected):
                validate_execution_observation('returned', {k: 0 for k in EXECUTION_RESOURCE_FIELDS},
                    steps=3, max_steps=100, max_heap_bytes=0, core_step_policy=policy(100))

    def test_native_observation_default_owner_still_selected(self):
        owner = unittest.mock.Mock()
        owner.invoke.return_value = 'original-owner-result'
        ledger = {k: 0 for k in EXECUTION_RESOURCE_FIELDS}
        selected = 'hepta.hia_execution_observation_selection.selected_execution_observation'
        with patch(selected, return_value=owner):
            self.assertEqual(validate_execution_observation('returned', ledger,
                steps=3, max_steps=7, max_heap_bytes=0), 'original-owner-result')
        owner.invoke.assert_called_once_with('validate_execution_observation',
            ('returned', ledger, (3, 7, 0, None, False, False, 0)))

    def test_ledger_extended_cap_keeps_conservation_and_stop_rules(self):
        ledger = {k: 0 for k in EXECUTION_RESOURCE_FIELDS}
        validate_execution_observation('returned', ledger, steps=3,
            max_steps=RESEARCH_MAX_STEPS, max_heap_bytes=0,
            core_step_policy=policy(RESEARCH_MAX_STEPS))
        with self.assertRaises(ExecutionObservationRejected):
            validate_execution_observation('returned', ledger, steps=3,
                max_steps=DEFAULT_STEPS + 1, max_heap_bytes=0)
        with self.assertRaises(ExecutionObservationRejected):
            validate_execution_observation('returned', ledger, steps=3,
                max_steps=RESEARCH_MAX_STEPS, max_heap_bytes=0, core_step_policy=policy(7))
        invalid = dict(ledger); invalid['loans_started'] = 1
        with self.assertRaises(ExecutionObservationRejected):
            validate_execution_observation('returned', invalid, steps=3,
                max_steps=100, max_heap_bytes=0, core_step_policy=policy(100))
        validate_execution_observation('budget_exceeded', ledger, steps=8, max_steps=7,
            max_heap_bytes=0, error_code='steps', core_step_policy=policy(7))
        with self.assertRaises(ExecutionObservationRejected):
            validate_execution_observation('budget_exceeded', ledger, steps=7, max_steps=7,
                max_heap_bytes=0, error_code='steps', core_step_policy=policy(7))

    def test_tiny_core_return_stops_and_actual_snapshot_bytes(self):
        p = program()
        normal = _vm_observation(p, CASE, foreign_buffer_exports=EXPORTS,
                                 core_step_policy=policy(RESEARCH_MAX_STEPS))
        self.assertEqual((normal['status'], normal['values'], normal['ledger']['steps']),
                         ('returned', [0], 6))
        self.assertEqual(normal['ledger']['core_step_policy'], policy(RESEARCH_MAX_STEPS))
        self.assertEqual([r['sha256'] for r in normal['buffers']], [sha256(b'\x7f').hexdigest()] * 2)
        before_write = _vm_observation(p, CASE, foreign_buffer_exports=EXPORTS,
                                       core_step_policy=policy(3))
        after_write = _vm_observation(p, CASE, foreign_buffer_exports=EXPORTS,
                                      core_step_policy=policy(4))
        for result, limit in ((before_write, 3), (after_write, 4)):
            self.assertEqual(result['status'], 'budget_exceeded')
            self.assertEqual(result['budget_code'], 'steps')
            self.assertEqual(result['ledger']['steps'], limit + 1)
            self.assertEqual(result['ledger']['core_step_policy'], policy(limit))
        self.assertEqual(before_write['buffers'][1]['sha256'], sha256(b'\xa5').hexdigest())
        self.assertEqual(after_write['buffers'][1]['sha256'], sha256(b'\x7f').hexdigest())
        legacy = _vm_observation(p, CASE, foreign_buffer_exports=EXPORTS)
        self.assertNotIn('core_step_policy', legacy['ledger'])
        self.assertEqual(legacy['buffers'], normal['buffers'])
        scalar = _vm_observation(p, SCALAR_CASE, foreign_buffer_exports=EXPORTS,
                                 core_step_policy=policy(1))
        self.assertEqual(scalar['status'], 'returned')
        self.assertNotIn('core_step_policy', scalar['ledger'])
        with self.assertRaises(HIAProgramRejected):
            execute_program(p, 'scalar', [], max_steps=DEFAULT_STEPS + 1)

    def test_child_request_report_roundtrip_and_stopped_prefix(self):
        p = program()
        with tempfile.TemporaryDirectory(prefix='hia-core-budget-test-') as scratch:
            full = run_reference_batch(p, [deepcopy(CASE), deepcopy(SCALAR_CASE)],
                timeout_ms=5000, memory_bytes=256 * 1024**2,
                foreign_buffer_exports=EXPORTS, core_step_policy=policy(RESEARCH_MAX_STEPS),
                _temporary_root=scratch)
            self.assertEqual(full['status'], 'returned')
            self.assertIs(full['termination_confirmed'], True)
            self.assertIs(full['report']['complete'], True)
            self.assertEqual(full['report']['core_step_policy'], policy(RESEARCH_MAX_STEPS))
            self.assertEqual(full['report']['observations'][0]['ledger']['core_step_policy'],
                             policy(RESEARCH_MAX_STEPS))
            self.assertNotIn('core_step_policy', full['report']['observations'][1]['ledger'])
            stopped = run_reference_batch(p, [deepcopy(CASE), deepcopy(CASE)],
                timeout_ms=5000, memory_bytes=256 * 1024**2,
                foreign_buffer_exports=EXPORTS, core_step_policy=policy(3), _temporary_root=scratch)
            self.assertEqual(stopped['status'], 'returned')
            self.assertIs(stopped['report']['complete'], False)
            self.assertEqual(stopped['report']['completed_cases'], 1)
            self.assertEqual(stopped['report']['observations'][0]['status'], 'budget_exceeded')
        report = full['report']
        for mutate in ('top_policy', 'row_policy', 'ticks', 'false_complete'):
            bad = deepcopy(report)
            if mutate == 'top_policy': bad['core_step_policy'] = policy(41)
            elif mutate == 'row_policy': bad['observations'][0]['ledger']['core_step_policy'] = policy(41)
            elif mutate == 'ticks': bad['observations'][0]['ledger']['steps'] = RESEARCH_MAX_STEPS + 1
            else: bad['complete'] = False
            with self.subTest(mutate=mutate), self.assertRaises(CoreStepBudgetRejected):
                check_reference_report_policy(bad, policy(RESEARCH_MAX_STEPS),
                    [CASE, SCALAR_CASE], EXPORTS)
        for error in (None, 'steps', [], {'code': 'invented'}):
            bad = deepcopy(stopped['report'])
            bad['observations'][0]['ledger']['error'] = error
            with self.subTest(error=error), self.assertRaises(CoreStepBudgetRejected):
                check_reference_report_policy(bad, policy(3), [CASE, CASE], EXPORTS)

    def test_catalog_and_projection_are_bound(self):
        from hepta.hia_agent_contract import CATALOG_PATH
        catalog_raw = CATALOG_PATH.read_bytes()
        catalog = json.loads(catalog_raw)
        projection = json.loads((CATALOG_PATH.parent / 'HIA_MCP_SCHEMA_PROJECTION.json').read_bytes())
        self.assertEqual(projection['catalog_sha256'], sha256(catalog_raw).hexdigest())
        self.assertEqual(catalog['tools'], projection['tools'])
        schema = next(t for t in catalog['tools'] if t['name'] == 'hia_context')['inputSchema']
        budget = schema['properties']['budget']
        self.assertEqual((budget['properties'][FIELD]['minimum'], budget['properties'][FIELD]['maximum']),
                         (1, RESEARCH_MAX_STEPS))
        self.assertNotIn(FIELD, budget['required'])
        self.assertNotIn('core_step_administrator_profile', budget['properties'])

    def test_service_context_and_replay_do_not_raise_default_authority(self):
        with tempfile.TemporaryDirectory(prefix='hia-core-budget-default-') as scratch:
            service = HIAAgentService(scratch)
            try:
                rejected = service.call('hia_context', context_arguments(service, 'cap-denied', DEFAULT_STEPS + 1))
                self.assertEqual(rejected['status'], 'rejected')
                self.assertEqual(rejected['error']['code'], 'E_HIA_CORE_STEP_BUDGET')
                args = context_arguments(service, 'legacy-no-override')
                result = service.call('hia_context', deepcopy(args))
                self.assertEqual(result['status'], 'completed')
                manifest, _ = service.store.get_json(result['result']['manifest'])
                self.assertNotIn('core_step_policy', manifest)
                self.assertNotIn('core_step_administrator_profile', manifest)
                self.assertEqual(service.call('hia_context', deepcopy(args)), result)
            finally:
                service.close()

    def test_service_research_context_identity_replay_and_cross_selection(self):
        with tempfile.TemporaryDirectory(prefix='hia-core-budget-research-') as scratch:
            service = HIAAgentService(scratch, core_step_profile=RESEARCH_PROFILE)
            try:
                args = context_arguments(service, 'explicit-100m', RESEARCH_MAX_STEPS)
                result = service.call('hia_context', deepcopy(args))
                self.assertEqual(result['status'], 'completed')
                retained = service._context(result['result']['context'])
                self.assertEqual(retained['core_step_policy'], policy(RESEARCH_MAX_STEPS))
                binding = service._journal_request_binding('hia_context', args)
                self.assertEqual(binding['core_step_administrator_profile'], RESEARCH_PROFILE)
                self.assertEqual(binding['core_step_implementation'], {key: service.identities[key]
                    for key in ('worker_sha256', 'backend_sha256', 'catalog_sha256')})
                count_before = service.store.db.execute('SELECT COUNT(*) FROM contexts').fetchone()[0]
                self.assertEqual(service.call('hia_context', deepcopy(args)), result)
                self.assertEqual(service.store.db.execute('SELECT COUNT(*) FROM contexts').fetchone()[0], count_before)
                changed = deepcopy(args); changed['budget'][FIELD] = 99
                self.assertEqual(service.call('hia_context', changed)['status'], 'rejected')
                stale = dict(service.identities); stale['worker_sha256'] = '0' * 64
                with patch('hepta.hia_agent_service.installation_manifest', return_value=stale):
                    self.assertEqual(service.call('hia_context', deepcopy(args))['status'], 'rejected')
            finally:
                service.close()
            default = HIAAgentService(scratch)
            try:
                with self.assertRaises(AgentRejected):
                    default._context(result['result']['context'])
                self.assertEqual(default.call('hia_context', deepcopy(args))['status'], 'rejected')
            finally:
                default.close()

    def test_service_rejects_integral_float_without_normalizing_it(self):
        with tempfile.TemporaryDirectory(prefix='hia-core-budget-float-') as scratch:
            service = HIAAgentService(scratch, core_step_profile=RESEARCH_PROFILE)
            try:
                result = service.call('hia_context', context_arguments(service, 'float-not-count', 100.0))
                self.assertEqual(result['status'], 'rejected')
                self.assertEqual(result['error']['code'], 'E_HIA_CORE_STEP_BUDGET')
                self.assertEqual(service.store.db.execute('SELECT COUNT(*) FROM contexts').fetchone()[0], 0)
            finally:
                service.close()

    def test_constructor_rejects_selected_old_owner_before_state_creation(self):
        selected = 'hepta.hia_execution_observation_selection.selected_execution_observation'
        with tempfile.TemporaryDirectory(prefix='hia-core-budget-owner-') as root:
            state = Path(root) / 'not-created'
            with patch(selected, return_value=object()):
                with self.assertRaises(CoreStepBudgetRejected):
                    HIAAgentService(state, core_step_profile=RESEARCH_PROFILE)
            self.assertFalse(state.exists())


if __name__ == '__main__':
    unittest.main()
