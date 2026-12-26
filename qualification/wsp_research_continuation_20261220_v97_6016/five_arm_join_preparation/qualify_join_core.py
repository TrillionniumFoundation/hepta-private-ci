"""Ten hand-solvable saved-data fixtures; zero model or research-data calls."""
from fractions import Fraction as F
import copy
import hashlib
import io
import json
from pathlib import Path
import resource
import struct
import sys
import time
import unittest

resource.setrlimit(resource.RLIMIT_CPU, (4, 5))
resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
import five_arm_join_core as c


def arithmetic():
    return c.Arithmetic(lambda *_: None, maximum=100000)


def toy():
    law = {'posterior': [F(0)] * 3,
           'edges': [[[(F(1), 1, F(1, 8))], [], []],
                     [[(F(1), 2, F(1, 8))], [], []], [[], [], []]]}
    actions = {'e6': [4, 4, 4], 'rn32': [4, 4, 4], 'adam': [4, 4, 4],
               'b': [4, 1, 4], 'qb': [1, 1, 4]}
    common = {'mean': F(1), 'calls': F(1), 'cvar_loss95': F(-1),
              'values': [F(1)] * 3, 'call_values': [F(1)] * 3,
              'occupancy': [F(1), F(0), F(0)]}
    outcomes = {m: copy.deepcopy(common) for m in c.MODELS}
    outcomes['b'].update(values=[F(1), F(7, 8), F(1)], call_values=[F(1), F(2), F(1)])
    outcomes['qb'].update(mean=F(3, 4), calls=F(3), cvar_loss95=F(-3, 4),
                         values=[F(3, 4), F(7, 8), F(1)], call_values=[F(3), F(2), F(1)],
                         occupancy=[F(1)] * 3)
    return law, actions, outcomes


class Cases(unittest.TestCase):
    def test_01_mixed_tail_is_not_average_world_tail(self):
        q = arithmetic()
        self.assertEqual(c.pmf_statistics({F(-1): F(1, 2), F(1): F(1, 2)}, q), (F(0), F(1)))
        low = c.pmf_statistics({F(-1): F(1)}, q)[1]
        high = c.pmf_statistics({F(1): F(1)}, q)[1]
        self.assertEqual((low + high) / 2, 0)

    def test_02_first_legal_tie_and_illegal_larger_value(self):
        self.assertEqual(c.first_legal([0, 2, 2, 9, 0, -1], [True, True, True, False, True, True]), 1)

    def test_03_full_return_projection_word_binding(self):
        words = [0., 2., 2., 9., 0., -1., .5] + [0.] * 43
        full = c.FULL_HEADER.pack(b'F50W', 1) + c.F50.pack(*words)
        graph = bytes(range(32))
        small = c.PROJECTION_HEADER.pack(b'VP17', 1, graph, hashlib.sha256(full).digest())
        small += c.PROJECTION_ROW.pack(1, 2., .5)
        mask = [[True, True, True, False, True, True]]
        self.assertEqual(c.verify_return_projection(full, small, graph.hex(), mask)[0], [1])
        broken = small[:-8] + struct.pack('<d', .25)
        with self.assertRaises(ValueError):
            c.verify_return_projection(full, broken, graph.hex(), mask)

    def test_04_exact_decomposition_of_two_extra_fees(self):
        law, actions, outcomes = toy()
        out = c.mechanisms(law, actions, outcomes, arithmetic(), lambda *_: None)
        value = out['factorial_interaction']['mean']
        self.assertEqual(c.unpack_exact(value['total']), F(-1, 4))
        self.assertEqual(c.unpack_exact(value['decision_competition']), F(-1, 8))
        self.assertEqual(c.unpack_exact(value['B_occupation_migration']), F(-1, 8))
        self.assertEqual(c.unpack_exact(value['Q_occupation_migration']), F(0))
        self.assertEqual(c.unpack_exact(out['factorial_interaction']['calls']['total']), 2)

    def test_05_unreachable_bad_row_is_kept_separately(self):
        law, actions, outcomes = toy()
        out = c.mechanisms(law, actions, outcomes, arithmetic(), lambda *_: None)
        b = out['parent_advantage_and_first_hit']['b']
        self.assertEqual(b['all_state_negative_parent_advantage_count'], 1)
        self.assertEqual(c.unpack_exact(b['negative_advantage_candidate_occupation']), 0)
        self.assertEqual(c.unpack_exact(b['first_disagreement_probability']), 0)
        self.assertEqual(c.unpack_exact(out['parent_advantage_and_first_hit']['qb']['first_disagreement_probability']), 1)

    def test_06_bad_parent_value_cannot_silently_pass(self):
        law, actions, outcomes = toy()
        outcomes['e6']['values'][1] = F(99, 100)
        with self.assertRaises(ValueError):
            c.mechanisms(law, actions, outcomes, arithmetic(), lambda *_: None)

    def test_07_exact_scalar_requires_reduced_positive_denominator(self):
        self.assertEqual(c.unpack_exact(c.exact(F(-2, 3))), F(-2, 3))
        for value in ({'n_hex': '0x2', 'd_hex': '0x4', 'display_binary64': .5},
                      {'n_hex': '0x1', 'd_hex': '-0x2', 'display_binary64': -.5}):
            with self.assertRaises(ValueError):
                c.unpack_exact(value)

    def test_08_all64_equal_mixture_and48_separate_contrasts(self):
        worlds = []
        for i in range(64):
            reward = F(-1 if i < 32 else 1)
            row = {'mean': reward, 'calls': F(1), 'cvar_loss95': -reward, 'pmf': {reward: F(1)}}
            worlds.append({law: {m: copy.deepcopy(row) for m in c.MODELS} for law in c.LAWS})
        out, pools = c.summarize(worlds, arithmetic())
        self.assertEqual(out['new_descriptive_contrasts'], 48)
        self.assertEqual(len(pools), 30)
        aggregate = out['groups']['equal_domain_mixture']['own']['models']['e6']
        self.assertEqual(c.unpack_exact(aggregate['mean']), 0)
        self.assertEqual(c.unpack_exact(aggregate['cvar_loss95']), 1)
        self.assertFalse(out['original_28_confidence_events_reused_or_expanded'])


    def test_09_any_single_reversal_is_distinct_from_both_single_reversals(self):
        parent = [0., 1., 0., 0., .75, -.75, .875] + [0.] * 43
        q_head, b_head, joint = parent.copy(), parent.copy(), parent.copy()
        q_head[1] = .5
        b_head[4:7] = [.25, -.25, .625]
        joint[1] = .5
        joint[4:7] = [.25, -.25, .625]
        rows = {'e6': parent, 'rn32': q_head, 'adam': parent, 'b': b_head, 'qb': joint}
        data = {name: [c.F50.pack(*row)] for name, row in rows.items()}
        out = c.verify_factorial_words(data, [[True, True, False, False, True, True]])
        self.assertEqual(out['all_four_action_contingencies'], [{'actions': [1, 4, 1, 1], 'states': 1}])
        self.assertEqual(out['joint_returns_to_parent_after_any_single_change_rows'], 1)
        self.assertEqual(out['joint_returns_to_parent_after_both_single_changes_rows'], 0)

    def test_10_strict_pareto_need_not_be_strict_ndu_at_zero_prices(self):
        old = {'mean': F(1), 'cvar_loss95': F(-1), 'calls': F(2)}
        new = dict(old, calls=F(1))
        out = c.compare(new, old, [(0, new, old)], arithmetic())
        self.assertTrue(out['finite_cohort_joint_noninferiority'])
        self.assertTrue(out['finite_cohort_Pareto_at_least_one_strict'])
        self.assertFalse(out['finite_cohort_NDU_strict_for_every_nonnegative_price'])
        self.assertEqual(c.unpack_exact(out['NDU_affine_difference']['constant_mean']), 0)
        self.assertEqual(c.unpack_exact(out['NDU_affine_difference']['kappa_coefficient']), 0)
        self.assertEqual(c.unpack_exact(out['NDU_affine_difference']['call_cost_coefficient']), 1)


def main():
    if len(sys.argv) != 2:
        return 2
    root = Path(sys.argv[1])
    root.mkdir(mode=0o700, exist_ok=False)
    source = Path(c.__file__).read_bytes()
    wall, cpu = time.monotonic(), time.process_time()
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Cases))
    record = {'schema': 'five-arm-join-hand-solved-qualification-v2', 'tests': result.testsRun,
        'failures': len(result.failures), 'errors': len(result.errors),
        'passed': result.wasSuccessful() and result.testsRun == 10,
        'source_bytes': len(source), 'source_sha256': hashlib.sha256(source).hexdigest(),
        'source_unchanged': Path(c.__file__).read_bytes() == source,
        'CPU_seconds': time.process_time() - cpu, 'wall_seconds_before_persistence': time.monotonic() - wall,
        'model_or_research_checkpoint_calls': 0, 'real_confirmation_worlds_read': 0,
        'fixtures_are_hand_solved_synthetic_cases_not_model_quality_samples': True}
    record['passed'] = record['passed'] and record['source_unchanged']
    (root/'UNITTEST_OUTPUT.txt').write_text(stream.getvalue())
    (root/'RESULT.json').write_text(json.dumps(record, sort_keys=True, indent=2) + '\n')
    print(json.dumps(record, sort_keys=True))
    return 0 if record['passed'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
