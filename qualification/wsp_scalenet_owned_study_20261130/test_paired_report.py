"""Manufactured whole-pack controls; no models, datasets or provider claims."""
import copy
from pathlib import Path
import tempfile
import unittest
import numpy as np
import owned_io as IO
import panels
import selection as S
import paired_report as P


def phase_costs():
    return {'TRAIN': dict(parent_phase=None, outer_phase_cpu_seconds=4.,
                outer_phase_wall_seconds=5., outer_phase_cpu_excluding_children=3.,
                outer_phase_wall_excluding_children=3.),
        'DEV': dict(parent_phase='TRAIN', outer_phase_cpu_seconds=1.,
                outer_phase_wall_seconds=2., outer_phase_cpu_excluding_children=1.,
                outer_phase_wall_excluding_children=2.),
        'CACHE': dict(parent_phase=None, outer_phase_cpu_seconds=2.,
                outer_phase_wall_seconds=3., outer_phase_cpu_excluding_children=2.,
                outer_phase_wall_excluding_children=3.)}


def result(phase, arm, body):
    return dict(schema='hepta-scalenet-owned-phase-result-v1', status='COMPLETED',
        phase=phase, arm=arm, result=body, error=None, phases=phase_costs())


def finish(store, phase, arm, value, cpu):
    original = store.json('RESULT.json', value)['artifact']
    packs = [store.pack(b) for b in ('weights', 'causal', 'observations')]
    c = dict(schema='hepta-scalenet-owned-phase-completion-v1', status='COMPLETED',
        phase=phase, arm=arm, packs=packs, soft_budget_satisfied=True, packaging_error=None,
        science_result_pin={k: original[k] for k in ('bytes', 'sha256')},
        entry_through_packaging_cpu_seconds=cpu, entry_through_packaging_wall_seconds=cpu + 1)
    store.json('PACKS.json', c)
    observation = {k: packs[2][k] for k in ('bytes', 'sha256')}
    raw = store.read('PACKS.json')
    return dict(observations_path=str(store.root / 'OBSERVATIONS.zip'), observations_pin=observation,
        completion_path=str(store.root / 'PACKS.json'), completion_pin=IO.pin(raw))


def fixtures(root, change=None):
    _, panel = panels.make()
    if change == 'order':
        x = np.arange(7000, 8000, dtype='<i8')[::-1].copy()
        panel['panels']['HELD'][0] = panels.pin(x)
    seals, original = {}, {}
    for n, arm in enumerate(P.ARMS):
        records = {key: dict(id=key, panel='DEV', status='COMPLETED',
            candidate_sha256='a' * 64, metric_sha256='b' * 64, mean_r10=.5,
            all_state_restored=True) for key in S.expected()}
        bindings = dict(arm=arm, protocol_sha256='0' * 64, source_closure_sha256='1' * 64,
            science_profile_sha256='2' * 64, checkpoint_sha256=str(3+n) * 64,
            panels_sha256=P.digest(panel))
        seals[arm] = S.seal(arm, records, bindings, dict(all_trials_completed=True, whole_model_restored=True))
        a = IO.Store(root / ('A_' + arm))
        a.json('ALL_DEV_SEAL.json', seals[arm])
        spec = finish(a, 'A', arm, result('A', arm, dict(all_dev_seal_sha256=P.digest(seals[arm]))), 8. + n)
        original[arm] = dict(RESULT=a.read('RESULT.json'), PACKS=a.read('PACKS.json'),
            PROVENANCE=IO.canonical(dict(original_observations_pack=spec['observations_pin'],
                result_pin=IO.pin(a.read('RESULT.json')), completion_pin=spec['completion_pin'],
                external_terminal_owner_chain_must_be_retained_by_controller=True)) + b'\n')
    global_barrier = S.global_seal(seals)
    inputs = {}
    for n, arm in enumerate(P.ARMS):
        store = IO.Store(root / ('B_' + arm))
        barrier, copies = copy.deepcopy(global_barrier), copy.deepcopy(original)
        if arm == 'noprice' and change == 'barrier':
            barrier['shared']['source_closure_sha256'] = 'f' * 64
        if arm == 'noprice' and change == 'cost':
            c = P.decode(copies['full']['PACKS']); c['entry_through_packaging_cpu_seconds'] += .25
            copies['full']['PACKS'] = IO.canonical(c) + b'\n'
            provenance = P.decode(copies['full']['PROVENANCE'])
            provenance['completion_pin'] = IO.pin(copies['full']['PACKS'])
            copies['full']['PROVENANCE'] = IO.canonical(provenance) + b'\n'
        store.json('ALL_DEV_GLOBAL_SEAL.json', barrier)
        store.json('PANELS.json', panel)
        for parent, files in copies.items():
            for name, raw in files.items(): store.write('parents/' + parent + '/' + name + '.json', raw)
        held = {}
        for label in P.LABELS:
            if arm == 'noprice' and change == 'seed' and label == 'FULL/2': continue
            v = np.full(P.N, .5, dtype='<f8')
            if label == 'DIRECT/JOINT': v[:200], v[200:600] = .75, .25
            if label.startswith('HEAD/centers_and_heads/'): v[:] = int(label[-1]) / 2
            if label.startswith('FULL/'): v[:] = int(label[-1]) / 4
            arrays = {role: np.column_stack((v, v, v, v)) for role in P.ROLES}
            scalars = {role: arrays[role].mean(axis=0).tolist() for role in P.ROLES}
            m = dict(mean_r10=float(np.mean([x[1] for x in scalars.values()])), directions=scalars)
            artifact = store.json('metrics/HELD/' + label + '.json',
                dict(id='HELD/' + label, panel='HELD', metrics=m, directions=arrays, receipt={}))['artifact']
            metric = {k: artifact[k] for k in ('path', 'bytes', 'sha256')}
            metric['mean_r10'] = m['mean_r10']
            held[label] = dict(id=label, selected_dev_id=barrier['selected'][arm][label],
                candidate_sha256='a' * 64, status='COMPLETED', panel='HELD', metric=metric,
                reused_identical_words_from=None, all30_original_tensor_words_restored=True)
        store.json('HELD_RESULTS.json', dict(arm=arm, results=held,
            global_dev_barrier_sha256=P.digest(barrier), no_post_held_reselection=True,
            historical_panel=True, fresh_confirmation=False, production_adoption=False))
        body = dict(global_dev_barrier_sha256=P.digest(barrier), selected_held_arms=23)
        inputs[arm] = finish(store, 'B', arm, result('B', arm, body), 10. + n)
    return inputs


class Controls(unittest.TestCase):
    def test_complete_two_parent_paired_arrays_three_seeds_and_cost_dedup(self):
        with tempfile.TemporaryDirectory() as temp:
            inputs = fixtures(Path(temp)); work = {}
            out = P.evaluate(inputs, work)
            self.assertTrue(work['completed'])
            self.assertEqual(work['held_arm_records_completed'], 46)
            self.assertEqual(work['direction_arrays_completed'], 276)
            self.assertEqual(work['bootstrap_replicates_completed'], 2000)
            self.assertEqual(work['paired_bootstrap_means_completed'], 12000)
            self.assertEqual(work['image_indices_resampled'], 2000000)
            for arm in P.ARMS:
                rows = out['comparisons'][arm]
                for name in ('KEEP', 'HEAD_THREE_SEED_MEAN'):
                    row = rows[name]
                    self.assertAlmostEqual(row['mean_image_delta'], -.05)
                    self.assertEqual((row['improved'], row['worsened'], row['tied']), (200, 400, 400))
                self.assertAlmostEqual(rows['FULL_THREE_SEED_MEAN']['mean_image_delta'], .2)
                self.assertEqual(rows['FULL_THREE_SEED_MEAN']['baseline_labels'], ['FULL/0', 'FULL/1', 'FULL/2'])
                self.assertEqual(len(out['original_metrics'][arm]), 23)
                self.assertEqual(out['original_metrics'][arm]['HEAD/centers_and_heads/2']['mean_r10'], 1.)
                raw = out['private_arrays'][arm]['KEEP']
                self.assertEqual(raw['direction_delta'].shape, (6, 1000))
                self.assertEqual(raw['bootstrap_means'].shape, (2000,))
                self.assertFalse(raw['image_delta'].flags.writeable)
            c = out['costs']
            self.assertEqual(sum(x['entry_through_packaging']['cpu_seconds'] for x in c['phase_a_once'].values()), 17.)
            self.assertEqual(c['phase_a_once']['full']['leaf_phase_cpu_seconds'], 3.)
            self.assertEqual(c['phase_a_once']['full']['all_phase_cpu_seconds_excluding_children'], 6.)
            self.assertIsNone(c['phase_b']['full']['outer_owner_cost']['cpu_seconds'])
            self.assertFalse(out['descriptive_resampling']['fresh_pvalue'])
            self.assertFalse(out['held_selection_performed'])

    def test_missing_seed_or_reordered_image_groups_refuse_before_resampling(self):
        for change in ('seed', 'order'):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as temp:
                inputs = fixtures(Path(temp), change); work = {}
                with self.assertRaisesRegex(ValueError, 'all23|image-group'):
                    P.evaluate(inputs, work)
                self.assertFalse(work['completed'])
                self.assertEqual(work.get('bootstrap_replicates_attempted', 0), 0)

    def test_changed_global_barrier_or_duplicated_cost_bytes_refuse(self):
        for change in ('barrier', 'cost'):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as temp:
                inputs = fixtures(Path(temp), change); work = {}
                with self.assertRaisesRegex(ValueError, 'same exact global barrier|cost bytes'):
                    P.evaluate(inputs, work)
                self.assertFalse(work['completed'])
                self.assertEqual(work.get('bootstrap_replicates_attempted', 0), 0)


if __name__ == '__main__':
    unittest.main()
