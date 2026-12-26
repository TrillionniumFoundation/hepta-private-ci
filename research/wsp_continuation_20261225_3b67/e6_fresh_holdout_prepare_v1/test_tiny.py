"""Hand-designed, unexecuted menu: no real world, entropy or Actor.

The qualifier supplies pinned statistics sources and the NumPy environment.
This file never starts the actual holdout pipeline.
"""
from collections import Counter
import copy
from fractions import Fraction as F
from pathlib import Path
from types import SimpleNamespace
import unittest
import controls
import domain
import empirical
import one_pair_statistics
import orchestrate
import policy_flow

STATISTICS_ROOT = Path(__file__).resolve().parent / 'reference/statistics_assets'
API_ROWS = []
FIXTURE_COUNTERS = Counter()
NUMERIC_OBSERVATIONS = []
SYNTHETIC_CANDIDATE = {'bytes': 32, 'sha256': '0' * 64}


def api(name, fn, expected_error=None):
    """Declared top-level checks; nested helper calls are separate."""
    row = {'case': name, 'outcome': 'pending'}
    API_ROWS.append(row)
    try:
        value = fn()
    except BaseException as exc:
        if not isinstance(exc, ValueError) or expected_error is None or expected_error not in str(exc):
            row.update(outcome='unexpected_error', error=type(exc).__name__+': '+str(exc))
            raise
        row.update(outcome='refused', error=str(exc))
        return None
    if expected_error is not None:
        row.update(outcome='unexpected_return')
        raise AssertionError('EXPECTED_REFUSAL:' + name)
    row.update(outcome='returned')
    return value


def distribution(payoff, calls=F(1), fees=F(), completion=F()):
    return {'payoff': payoff, 'joint': {(x, int(calls)): p for x, p in payoff.items()},
            'mean': sum((x*p for x, p in payoff.items()), F()), 'calls': calls,
            'fees': fees, 'completion': completion}


def marginal(split, index, candidate_payoff):
    parent = distribution({F(): F(1)})
    child = distribution({F(candidate_payoff): F(1)})
    def project(v):
        w = domain.distribution_wire(v)
        return {k: w[k] for k in ('payoff', 'mean', 'calls', 'fees', 'completion')}
    return {'split': split, 'index': index, 'name': 'synthetic/' + split + '/' + str(index),
            'laws': {law: {'e6': project(parent), 'candidate': project(child)} for law in domain.LAWS}}


class ToyOracle:
    def __init__(self, public, law, confusion):
        self.law = law

    def posterior(self, state):
        FIXTURE_COUNTERS['synthetic_posterior_calls'] += 1
        return .5 if self.law == 'independent' else (.25 if not state['branch'] else .75)


def toy(policy=None, mode='binary'):
    public = {'id': 'synthetic/one', 'domain': 'manual-not-generator'}
    def initial(unused):
        return {'tick': 0, 'charges': 0., 'branch': 0}
    def legal(unused, state):
        return [True, state['tick'] == 0, False, False, True, False]
    def outcomes(unused, state, action, oracle):
        FIXTURE_COUNTERS['synthetic_outcomes_calls'] += 1
        return [(0.1, 0), (0.2, 1), (0.7, 2)] if mode == 'decimal' else [(.5, 0), (.5, 1)]
    def successor(unused, state, action, branch):
        return {'tick': state['tick']+1, 'charges': .25*(branch+1), 'branch': branch}
    ctx = SimpleNamespace(Oracle=ToyOracle, initial=initial, legal=legal,
                          outcomes=outcomes, successor=successor)
    interfaces = SimpleNamespace(ctx=ctx, planning={'OwnTableLaw': lambda parent, context: 'learned'})
    counts = Counter()
    def select(label, unused_public, state, mask, key):
        FIXTURE_COUNTERS['synthetic_policy_callback_calls'] += 1
        return 0 if label == 'candidate' else 1 if state['tick'] == 0 else 4
    result = policy_flow.ReachableOriginalPolicy(public, interfaces,
        SimpleNamespace(artifact={'confusion': 'synthetic'}), 'independent',
        select if policy is None else policy, counts, lambda c: None)
    return result, counts


class MemoryArtifacts:
    def __init__(self, fail_intent=False):
        self.files, self.fail_intent = {}, fail_intent

    def put(self, name, raw):
        if name in self.files:
            raise ValueError('CREATE_ONLY_FIXTURE')
        self.files[name] = raw
        return domain.pin(raw)

    def put_json(self, name, value):
        if self.fail_intent:
            raise ValueError('FIXED_INTENT_WRITE_FAILURE')
        return self.put(name, domain.wire(value))


class HandMenu(unittest.TestCase):
    def test_01_complete_manual_flow(self):
        w, counts = toy()
        a = api('flow.learned.e6', lambda: w.evaluate('learned', 'e6'))
        b = api('flow.learned.candidate', lambda: w.evaluate('learned', 'candidate'))
        c = api('flow.independent.e6', lambda: w.evaluate('independent', 'e6'))
        d = api('flow.independent.candidate', lambda: w.evaluate('independent', 'candidate'))
        self.assertEqual(a, {'payoff': {F(3,4): F(3,8), F(-5,4): F(1,8), F(1,2): F(1,8), F(-3,2): F(3,8)},
            'joint': {(F(3,4),2): F(3,8), (F(-5,4),2): F(1,8), (F(1,2),2): F(1,8), (F(-3,2),2): F(3,8)},
            'mean': F(-3,8), 'calls': F(2), 'fees': F(3,8), 'completion': F(1)})
        self.assertEqual(c['payoff'], {F(3,4): F(1,4), F(-5,4): F(1,4), F(1,2): F(1,4), F(-3,2): F(1,4)})
        self.assertEqual(c['mean'], F(-3,8))
        self.assertEqual(b, distribution({F(): F(1)})); self.assertEqual(d, b)
        self.assertEqual(counts['policy_callback_attempts'], 4)
        self.assertEqual(counts['complete_conditional_PMFs'], 4)
        self.assertEqual(counts['positive_decision_visits'], 8)
        self.assertEqual(counts['unique_physical_states'], 3)

    def test_02_physical_cache_excludes_formal_fee(self):
        w, counts = toy()
        self.assertEqual(api('cache.first_fee', lambda: w.action('e6', w.root, F())), 1)
        self.assertEqual(api('cache.second_fee', lambda: w.action('e6', w.root, F(1,4))), 1)
        self.assertEqual(counts['policy_callback_attempts'], 1)
        self.assertEqual(counts['physical_policy_cache_hits'], 1)
        self.assertEqual(counts['unique_augmented_states'], 2)

    def test_03_exact_F64_row_normalization(self):
        w, unused = toy(mode='decimal')
        edges = api('edges.normalized_decimal', lambda: w.edges('learned', w.root, 1))
        self.assertEqual([p for p, child, fee in edges],
            [F(3602879701896397,36028797018963967),
             F(7205759403792794,36028797018963967),
             F(25220157913274776,36028797018963967)])

    def test_04_action_and_law_refusals(self):
        w, unused = toy(policy=lambda *args: True)
        api('flow.bool_action', lambda: w.evaluate('learned','e6'), 'ACTUAL_LEGAL_ACTION')
        w, unused = toy()
        api('flow.unknown_law', lambda: w.evaluate('future','e6'), 'DECLARED_LAW_MODEL_PAIR')
        w.interfaces.ctx.legal = lambda *args: [False]*6
        api('flow.empty_mask', lambda: w.evaluate('learned','e6'), 'ORIGINAL_SIX_ACTION_MASK')

    def test_05_joint_and_scalar_contracts(self):
        value = distribution({F(-1): F(1,4), F(1): F(3,4)}, F(2), completion=F(1))
        raw = domain.distribution_wire(value)
        self.assertEqual(api('joint.roundtrip', lambda: domain.parsed_distribution(raw)), value)
        bad = copy.deepcopy(raw); bad['calls'] = '1'
        api('joint.wrong_calls', lambda: domain.parsed_distribution(bad), 'EXACT_MEAN_CALLS')
        bad = copy.deepcopy(raw); bad['joint'][0][1] = True
        api('joint.bool_tick', lambda: domain.parsed_distribution(bad), 'JOINT_ROW_AND_CALLS')
        api('fraction.unreduced', lambda: domain.rational('2/2'), 'CANONICAL_REDUCED_FRACTION')
        api('fraction.bool', lambda: domain.rational(True), 'FRACTION_STRING')

    def test_06_CVaR_mixture_not_average(self):
        p = empirical.Pool(2, F(2), Counter())
        p.add(('iid',0), distribution({F(): F(1)}))
        p.add(('iid',1), distribution({F(-1): F(1)}, F(7)))
        r = api('pool.mixture_tail', p.report)
        self.assertEqual(r['risk'], ['1','1'])
        self.assertEqual(r['mean'], ['-1/2','-1/2'])
        self.assertEqual(r['calls'], ['4','4'])
        self.assertEqual(r['J'], ['-79/100','-79/100'])
        self.assertEqual((domain.conditional_cvar({F():F(1)})+
                          domain.conditional_cvar({F(-1):F(1)}))/2, F(1,2))

    def test_07_Q96_missing_mass_enclosure(self):
        p = empirical.Pool(2, F(2), Counter())
        v = distribution({F(-1):F(1,3),F():F(1,3),F(1):F(1,3)})
        for index in range(2): p.add(('iid',index), v)
        r = api('pool.thirds_enclosure', p.report)
        self.assertEqual(F(r['missing_mass']), F(1,1<<96))
        self.assertEqual(tuple(map(F,r['risk'])), (F(1),F(1)+F(20,1<<96)))
        self.assertEqual(tuple(map(F,r['mean'])), (F(-2,1<<96),F(1,1<<96)))

    def test_08_pool_refusals(self):
        p = empirical.Pool(2,F(2),Counter());v=distribution({F():F(1)})
        p.add(('iid',0),v)
        api('pool.duplicate',lambda:p.add(('iid',0),v),'ONE_COMPLETE_WORLD_PER_POOL')
        api('pool.partial',p.report,'NO_PARTIAL_POOL_REPORT')
        api('pool.nonunit_tail',lambda:empirical.unit_tail({F():1},2),'COMPLETE_UNIT_GRID_PMF')

    def test_09_identical_empirical_models(self):
        c=Counter();p=empirical.EmpiricalMixtures({s:F(2) for s in domain.COHORTS},c,pairs=2)
        for split in ('iid','ood'):
            for i in range(2):
                v=distribution({F(i):F(1)})
                p.add(split,i,{law:{label:copy.deepcopy(v) for label in domain.LABELS} for law in domain.LAWS})
        r=api('empirical.identical',p.report)
        self.assertEqual(len(r['rows']),12)
        self.assertEqual(c['complete_pooled_CVaR_tail_integrals'],24)
        self.assertTrue(all(all(x==['0','0'] for x in row['intervals'].values()) for row in r['differences']))
        self.assertTrue(all(not row['empirical_relative_Pareto_and_strict_J_proved'] for row in r['differences']))

    def test_10_poisoned_empirical_accumulator(self):
        p=empirical.EmpiricalMixtures({s:F(2) for s in domain.COHORTS},Counter(),pairs=2)
        api('empirical.missing_law',lambda:p.add('iid',0,{}),'EXACT_EMPIRICAL_WORLD_ID')
        api('empirical.poisoned_report',p.report,'ALL_PREDECLARED_WORLDS_REQUIRED')

    def test_11_entropy_fixture_and_no_retry(self):
        old=orchestrate.os;calls=[];out=MemoryArtifacts();counts=Counter()
        def fixed(n):
            calls.append(n);FIXTURE_COUNTERS['FAKE_entropy_callback_calls']+=1
            return bytes(n)
        orchestrate.os=SimpleNamespace(urandom=fixed)
        try:
            tape,p=api('entropy.fixed_callback',lambda:orchestrate.acquire_entropy(
                out,SYNTHETIC_CANDIDATE,{'sha256':'1'*64},counts))
            self.assertEqual(tape,bytes(32768));self.assertEqual(p,domain.pin(tape))
            self.assertEqual(calls,[32768])
            self.assertEqual(list(out.files),['ENTROPY_INTENT.private.json','ENTROPY.private.bin','ENTROPY_RETAINED.private.json'])
            api('entropy.no_retry',lambda:orchestrate.acquire_entropy(
                out,SYNTHETIC_CANDIDATE,{'sha256':'1'*64},counts),'ONE_ENTROPY_ACQUISITION')
        finally: orchestrate.os=old

    def test_12_entropy_intent_failure_before_callback(self):
        old=orchestrate.os;calls=[];counts=Counter()
        orchestrate.os=SimpleNamespace(urandom=lambda n:calls.append(n))
        try:
            api('entropy.intent_failure',lambda:orchestrate.acquire_entropy(
                MemoryArtifacts(True),SYNTHETIC_CANDIDATE,{'sha256':'1'*64},counts),'FIXED_INTENT_WRITE_FAILURE')
            self.assertEqual(calls,[]);self.assertEqual(counts['entropy_acquisition_attempts'],0)
        finally: orchestrate.os=old

    def test_13_joint_projection(self):
        row={'split':'iid','index':0,'name':'synthetic/projection',
             'laws':{law:{label:domain.distribution_wire(distribution({F():F(1)}))
                         for label in domain.LABELS} for law in domain.LAWS}}
        r=api('projection.complete',lambda:orchestrate.marginal_record(row))
        self.assertEqual(r,marginal('iid',0,0)|{'name':'synthetic/projection'})
        row['laws']['learned']['e6']['calls']='2'
        api('projection.bad_joint',lambda:orchestrate.marginal_record(row),'EXACT_MEAN_CALLS')

    def test_14_paired_cross_term_and_reports(self):
        stats=api('statistics.construct',lambda:one_pair_statistics.FreshPairStatistics(
            STATISTICS_ROOT,expected_pairs=2,evidence_scope='synthetic-component-qualification',
            candidate_eta='1',candidate_bindings={'candidate':SYNTHETIC_CANDIDATE}))
        api('statistics.pair0',lambda:stats.accumulate_pair(0,marginal('iid',0,1),marginal('ood',0,-1)))
        api('statistics.pair1',lambda:stats.accumulate_pair(1,marginal('iid',1,-1),marginal('ood',1,1)))
        iid_index=len(stats.grid['iid']);pooled_index=len(stats.grid['pooled'])
        iid_mean,iid_var=stats.moments['iid'].scalar(iid_index)
        pooled_mean,pooled_var=stats.moments['pooled'].scalar(pooled_index)
        self.assertLessEqual(iid_mean,0);self.assertGreaterEqual(iid_var,2)
        self.assertLessEqual(pooled_mean,0);self.assertLessEqual(pooled_var,F(1,1<<62))
        self.assertEqual(stats.moments['pooled'].count,2)
        r=api('statistics.report',stats.report)
        self.assertEqual(r['interval_coordinates'],3030);self.assertEqual(len(r['summaries']),6)
        self.assertFalse(r['current_population_qualification']);self.assertFalse(r['production_adoption'])
        self.assertTrue(all(not x['finite_sample_inequalities_pass'] for x in r['summaries']))
        NUMERIC_OBSERVATIONS.append({'iid_mean_lower':str(iid_mean),'iid_variance_upper':str(iid_var),
            'pooled_mean_lower':str(pooled_mean),'pooled_variance_upper':str(pooled_var),
            'expected_exact_pooled_mean_and_variance':'0','expected_exact_iid_variance':'2',
            'report':r})
        api('statistics.duplicate_pair',lambda:stats.accumulate_pair(1,marginal('iid',1,-1),marginal('ood',1,1)),'PAIR_ID')
        api('statistics.poisoned',stats.report,'POISONED_STATISTICS')

    def test_15_statistics_negative_binding(self):
        def make(**kw):
            args={'expected_pairs':2,'evidence_scope':'synthetic-component-qualification',
                  'candidate_eta':'1','candidate_bindings':{'candidate':SYNTHETIC_CANDIDATE}}
            args.update(kw);return one_pair_statistics.FreshPairStatistics(STATISTICS_ROOT,**args)
        api('statistics.one_observation',lambda:make(expected_pairs=1),'EXPECTED_PAIRS')
        api('statistics.changed_eta',lambda:make(candidate_eta='0'),'FRESH_PREDECLARED_FIXED_ETA_ONE')
        api('statistics.unbound_candidate',lambda:make(candidate_bindings={}), 'ONE_FROZEN_B2_CANDIDATE_BINDING')

    def test_16_admission_refuses_unbound_source(self):
        api('admission.missing_closed_inputs',lambda:controls.admit({},None,'none',None,Counter()),'CLOSED_FRESH_INPUT_SET')
        data={k:b'' for k in controls.INPUT_NAMES}
        api('admission.null_candidate',lambda:controls.admit(data,None,'none',None,Counter()),'EXACT_INPUT_IDENTITY')
        api('admission.wrong_candidate_bytes',lambda:controls.admit(data,SYNTHETIC_CANDIDATE,'none',None,Counter()),
            'ONE_PRESELECTED_CANDIDATE')


def run_prepared_suite():
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(HandMenu)
    result=unittest.TestResult();suite.run(result)
    return {'methods':result.testsRun,'failures':[{'test':str(t),'traceback':v} for t,v in result.failures],
            'errors':[{'test':str(t),'traceback':v} for t,v in result.errors],
            'top_level_cases':API_ROWS,'counts':{'top_level_attempts':len(API_ROWS),
                'returns':sum(r['outcome']=='returned' for r in API_ROWS),
                'expected_refusals':sum(r['outcome']=='refused' for r in API_ROWS)},
            'synthetic_helper_counters':dict(FIXTURE_COUNTERS),'numeric_observations':NUMERIC_OBSERVATIONS,
            'actual_Actor_calls':0,'actual_entropy_calls':0,'generated_worlds':0,
            'TRAIN_TEST_reads':0,'real_world_PMFS':0,
            'conditional_manual_PMFS':sum(r['case'] in ('flow.learned.e6','flow.learned.candidate',
                'flow.independent.e6','flow.independent.candidate') and r['outcome']=='returned' for r in API_ROWS),
            'Core_calls':0,'native_calls':0,'decision':None,'adoption_authorized':False}
