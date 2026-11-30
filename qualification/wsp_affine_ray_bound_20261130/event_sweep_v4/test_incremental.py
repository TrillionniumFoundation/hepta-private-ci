"""Four manufactured controls for incremental ordered DP; no original inputs."""
import time
START_CPU, START_WALL = time.process_time(), time.monotonic()
import copy
import hashlib
import json
from pathlib import Path
import resource
import unittest
import incremental_dp as K
import ordered_dp as D

RECORDS = []


def row(*actions):
    return [a in actions for a in range(6)]


def graph(n, order=None):
    return dict(states=list(range(n)), order=list(range(n)) if order is None else order,
                initial=0, masks=[row(0) for _ in range(n)],
                terminal=[[0.] * 6 for _ in range(n)],
                edges=[[[], [], []] for _ in range(n)])


def chain():
    g = graph(3)
    g['masks'] = [row(0, 1), row(0, 1), row(0, 4)]
    g['terminal'][0][0] = -10.
    g['terminal'][2][4] = 2.
    g['edges'][0][0] = [(1., 1, 0.)]
    g['edges'][1][0] = [(1., 2, 0.)]
    return g, [row(1), row(1), row(0)]


class IncrementalControls(unittest.TestCase):
    def setUp(self):
        self.work, self.reference = {}, {}

    def tearDown(self):
        item = dict(name=self._testMethodName, incremental_work=self.work, reference_work=self.reference)
        RECORDS.append(item)
        print('INCREMENTAL_CONTROL ' + json.dumps(item, sort_keys=True), flush=True)

    def full(self, g, allowed):
        return D.upper({'graph': g}, allowed, self.reference, lambda: None)['values']

    def same(self, engine, g):
        values = self.full(g, engine.snapshot_allowed())
        self.assertEqual(tuple(map(K.word, engine.snapshot_values())), tuple(map(K.word, values)))

    def test_mask_add_remove_and_same_value_action_change(self):
        g, allowed = chain()
        engine = K.Engine(g, allowed, self.full(g, allowed), self.work)
        first = engine.apply([(2, row(0, 4))])
        self.assertEqual(first['recomputed_nodes'], 3)
        self.assertEqual(len(first['value_changes']), 3)
        self.same(engine, g)
        second = engine.apply([(2, row(0))])
        self.assertEqual(second['recomputed_nodes'], 3)
        self.assertEqual(len(second['value_changes']), 3)
        self.same(engine, g)
        # Both choices give zero, but the smallest-index action changes to0.
        third = engine.apply([(1, row(0, 1))])
        self.assertEqual(third['recomputed_nodes'], 1)
        self.assertEqual(third['value_changes'], [])
        self.same(engine, g)
        unchanged = engine.apply([(1, row(0, 1))])
        self.assertEqual(unchanged['touched_nodes'], 0)
        self.assertEqual(unchanged['recomputed_nodes'], 0)
        self.assertEqual(unchanged['value_changes'], [])

    def test_simultaneous_ancestor_leaf_diamond_and_dormant_action(self):
        # State ids are deliberately not topological ranks. State2 initially
        # prefers its fixed terminal, but its dormant READ becomes best later.
        g = graph(4, [0, 3, 2, 1])
        g['masks'] = [row(0, 1), row(0, 4), row(0, 1), row(0, 1)]
        g['terminal'][0][0], g['terminal'][1][4] = -10., 2.
        g['terminal'][2][0], g['terminal'][3][0] = 1., -1.
        g['edges'][0][0] = [(.25, 3, 0.), (.75, 2, 0.)]
        g['edges'][2][0] = [(.5, 1, 0.), (.5, 1, 0.)]
        g['edges'][3][0] = [(1., 1, 0.)]
        allowed = [row(1), row(0), row(0, 1), row(1)]
        engine = K.Engine(g, allowed, self.full(g, allowed), self.work)
        event = engine.apply([(0, row(0, 1)), (1, row(0, 4))])
        self.assertEqual(event['touched_nodes'], 4)
        self.assertEqual(event['recomputed_nodes'], 4)
        self.assertEqual([x[0] for x in event['value_changes']], [1, 2, 3, 0])
        self.assertEqual(engine.initial_value(), 2.)
        self.same(engine, g)

    def test_signed_zero_words_propagate_but_zero_probability_does_not(self):
        g = graph(2)
        g['masks'] = [row(1), row(0, 4)]
        g['terminal'][1][0], g['terminal'][1][4] = -0., 0.
        g['edges'][0][0] = [(1., 1, 0.)]
        allowed = [row(1), row(0)]
        engine = K.Engine(g, allowed, self.full(g, allowed), self.work)
        event = engine.apply([(1, row(4))])
        self.assertEqual(event['recomputed_nodes'], 2)
        self.assertEqual(event['value_changes'], [(1, K.word(-0.), K.word(0.))])
        self.same(engine, g)
        zero = copy.deepcopy(g)
        zero['edges'][0][0] = [(-0., 1, 0.)]
        engine = K.Engine(zero, allowed, self.full(zero, allowed), self.work)
        event = engine.apply([(1, row(4))])
        self.assertEqual(event['recomputed_nodes'], 1)
        self.same(engine, zero)

    def test_invalid_topology_masks_and_budget_failure_are_fail_closed(self):
        g, allowed = chain()
        baseline = self.full(g, allowed)
        variants = []
        bad = copy.deepcopy(g); bad['order'] = [0, 0, 2]; variants.append(bad)
        bad = copy.deepcopy(g); bad['order'] = [False, 1, 2]; variants.append(bad)
        bad = copy.deepcopy(g); bad['edges'][1][0] = [(1., 0, 0.)]; variants.append(bad)
        bad = copy.deepcopy(g); bad['edges'][1][0] = [(0., 0, 0.)]; variants.append(bad)
        bad = copy.deepcopy(g); bad['edges'][0][0] = [(-.5, 1, 0.)]; variants.append(bad)
        bad = copy.deepcopy(g); bad['edges'][0][0] = [(1., 1, float('nan'))]; variants.append(bad)
        for bad in variants:
            with self.assertRaises(ValueError): K.Engine(bad, allowed, baseline, self.work)
        with self.assertRaises(ValueError): K.Engine(g, allowed, [0., float('inf'), 0.], self.work)
        engine = K.Engine(g, allowed, baseline, self.work)
        original = engine.snapshot_values(), engine.snapshot_allowed()
        for changes in [[(2, row())], [(2, row(1))], [(2, row(0)), (2, row(4))], [(False, row(1))]]:
            with self.assertRaises(ValueError): engine.apply(changes)
            self.assertTrue(engine.usable)
            self.assertFalse(engine.last_attempt['state_may_be_partial'])
            self.assertEqual((engine.snapshot_values(), engine.snapshot_allowed()), original)
        work = {}
        def budget():
            if work.get('incremental_nodes_recomputed', 0):
                raise TimeoutError('manufactured failure after one completed node')
        engine = K.Engine(g, allowed, baseline, work, budget)
        with self.assertRaises(TimeoutError): engine.apply([(2, row(0, 4))])
        self.assertFalse(engine.usable)
        self.assertFalse(engine.last_attempt['complete'])
        self.assertTrue(engine.last_attempt['state_may_be_partial'])
        self.assertEqual(engine.last_attempt['recomputed_nodes'], 1)
        self.assertEqual(engine.last_attempt['value_changes'], [(2, K.word(0.), K.word(2.))])
        for read in [engine.initial_value, engine.initial_word, engine.snapshot_values, engine.snapshot_allowed]:
            with self.assertRaises(RuntimeError): read()
        with self.assertRaises(RuntimeError): engine.apply([])
        self.work['injected_failure_prefix'] = work


if __name__ == '__main__':
    root = Path(__file__).resolve().parent
    names = ['incremental_dp.py', 'ordered_dp.py', 'exact_dag_certificate.py', 'test_incremental.py', 'THEORY.md']
    pins = {n: {'bytes': len((root/n).read_bytes()), 'sha256': hashlib.sha256((root/n).read_bytes()).hexdigest()} for n in names}
    before = root/'CONTROL_SOURCE.json'
    with before.open('x') as stream: json.dump(pins, stream, sort_keys=True, indent=2); stream.write('\n')
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(IncrementalControls)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    after = {n: {'bytes': len((root/n).read_bytes()), 'sha256': hashlib.sha256((root/n).read_bytes()).hexdigest()} for n in names}
    record = dict(schema='hepta-incremental-dp-manufactured-controls-v1', all_pass=result.wasSuccessful() and pins == after and result.testsRun == 4 and len(RECORDS) == 4,
        controls_run=result.testsRun, errors=len(result.errors), failures=len(result.failures), source_unchanged=pins == after,
        records=RECORDS, manufactured_reference_full_DPs=sum(x['reference_work'].get('relaxed_ordered_DPs_completed', 0) for x in RECORDS),
        original_inputs_read=0, model_forwards=0, hidden_forwards=0, head_forwards=0, original_policy_DPs=0,
        body_cpu_seconds=time.process_time()-START_CPU, body_wall_seconds=time.monotonic()-START_WALL,
        cumulative_process_cpu_seconds=resource.getrusage(resource.RUSAGE_SELF).ru_utime+resource.getrusage(resource.RUSAGE_SELF).ru_stime,
        cost_scope='Four manufactured controls and imports after the initial time import; final receipt write excluded.',
        actual_graph_or_owner_qualification=False)
    with (root/'CONTROL_RESULT.json').open('x') as stream: json.dump(record, stream, sort_keys=True, indent=2); stream.write('\n')
    print('INCREMENTAL_RESULT '+json.dumps(record, sort_keys=True), flush=True)
    raise SystemExit(0 if record['all_pass'] else 1)
