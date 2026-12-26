"""Fixed-size synthetic fit isolation, full panel choice, and target-free outputs."""
import hashlib
import json
from unittest.mock import patch
import zipfile
import numpy as np
import fee_training
from fee_dependencies import base, core, critic, prior_inference, q, sha, write_json
from fee_evaluation import CANDIDATES, combine, evaluate, select
from fee_originals import PRIOR_NAMES


def check(teacher, folder, source):
    p, _, _, _, mean = base.fixture.fixture(teacher)
    original_words = {key: hashlib.sha256(value.tobytes()).hexdigest() for key, value in p.items()}
    rng = np.random.default_rng(2026122773)
    target = rng.integers(0, 17, (512, 64)).astype(np.float64)/16
    observed = np.where(core.VISIBLE, target, 0.)
    prepared = core.prepare(p, observed, mean)
    initial = q.initial_state(p['body'], prepared.encoded, p['adapter'])
    z = prior_inference.root_features(initial, prepared.encoded)
    feature = next((j for j in range(15) if len(np.unique(z[:384, j])) >= 32), None)
    if feature is None:
        raise AssertionError('Synthetic fit fixture lacks a varying visible feature')
    threshold = float(np.sort(z[:384, feature])[192])
    left = z[:, feature] <= threshold
    desired_moment = np.full((512, 7), .8)
    desired_moment[:, 0] = np.where(left, .4, .6)
    desired_moment[:, 1] = np.where(left, .6, .4)
    probability = np.zeros((512, 7, 10))
    probability[:, :, 0] = 1.
    quality = np.broadcast_to((-np.log(desired_moment)/critic.ETA+
                              critic.PRICE*critic.STATIC_WORK)[..., None], probability.shape).copy()
    _, moments, losses = critic.paired_targets(probability, quality)
    bank = {'root_features': z, 'indices': np.arange(10000, 10512),
            'static_moments': moments, 'static_mean_loss': losses}
    np.savez_compressed(folder/'synthetic_bank.npz', **bank,
                        token_probabilities=probability, quality_reward_atoms=quality)
    identity = {'synthetic_only': True, 'source_identity': source,
                'prior_bank_sha256': sha(folder/'synthetic_bank.npz')}
    calls = []
    original_fit = fee_training.fit

    def bounded_fit(features, targets, kind):
        expected = bank['static_moments' if kind == 'risk' else 'static_mean_loss'][:384]
        if features.tobytes() != z[:384].tobytes() or targets.tobytes() != expected.tobytes():
            raise AssertionError('Fit used rows outside its fixed 384-row bank slice')
        calls.append({'kind': kind, 'fit_rows': len(features)})
        return original_fit(features, targets, kind)

    with patch.object(fee_training, 'fit', bounded_fit), \
            patch.object(core, 'forward', side_effect=AssertionError('The bank was regenerated')), \
            patch.object(q, 'step', side_effect=AssertionError('Fit performed physical QVI steps')):
        models, summary = fee_training.fit_models(bank, identity, folder/'fit')
    calibration = {'observed': observed[384:], 'targets': target[384:],
                   'labels': rng.integers(0, 10, 128), 'indices': bank['indices'][384:], 'mean': mean}
    new = evaluate(p, mean, calibration, models, folder/'calibration', rng.random(128))
    # These nine literal scores test panel composition only; they are not claimed physical outputs.
    prior = [{'candidate_index': i, 'candidate_id': name,
              'metrics': {'root_ce_eta4': -1., 'contexts': 128},
              'origin': {'kind': 'synthetic_reference_metadata'}} for i, name in enumerate(PRIOR_NAMES)]
    panel = combine(prior, new)
    chosen = select(panel)
    tied = [{**candidate, 'metrics': {**candidate['metrics'], 'root_ce_eta4': 0.}} for candidate in panel]
    if select(tied) != 0:
        raise AssertionError('Exact calibration ties did not retain the lower fixed index')
    selection = {'candidate_order': list(CANDIDATES), 'selected_index': chosen,
                 'candidates': panel, 'selection_count': 1, 'synthetic_reference_metadata': True}
    write_json(folder/'SELECTION.json', selection)
    seal = sha(folder/'SELECTION.json')
    targets = rng.uniform(.1, .9, (5, 64))
    validation = {'observed': np.where(core.VISIBLE, targets, 0.), 'targets': targets,
                  'labels': rng.integers(0, 10, 5), 'indices': np.arange(20000, 20005), 'mean': mean}
    uniforms = rng.random(5)
    actual = evaluate(p, mean, validation, models, folder/'validation', uniforms)
    changed = {**validation, 'targets': 1-validation['targets'], 'labels': (validation['labels']+1) % 10}
    perturbed = evaluate(p, mean, changed, models, folder/'target_perturbed', uniforms)
    for original, other in zip(actual, perturbed):
        name = original['candidate_id']
        with np.load(folder/'validation'/name/'law.npz', allow_pickle=False) as a, \
                np.load(folder/'target_perturbed'/name/'law.npz', allow_pickle=False) as b:
            for key in ('atom_probability', 'image_u8', 'outputs', 'sampled_tokens', 'routes',
                        'generations', 'charged_work', 'controller_calls'):
                if a[key].tobytes() != b[key].tobytes():
                    raise AssertionError('Offline target perturbation changed inference: '+key)
            if np.array_equal(a['atom_reward'], b['atom_reward']):
                raise AssertionError('The offline target perturbation did not change reward')
        if original['execution_arrays_sha256'] != other['execution_arrays_sha256']:
            with np.load(folder/'validation'/name/'execution_arrays.npz', allow_pickle=False) as a, \
                    np.load(folder/'target_perturbed'/name/'execution_arrays.npz', allow_pickle=False) as b:
                if set(a.files) != set(b.files) or any(a[key].tobytes() != b[key].tobytes() for key in a.files):
                    raise AssertionError('Offline targets changed terminal state or tree visits')
    if (sha(folder/'SELECTION.json') != seal or json.loads((folder/'SELECTION.json').read_text()) != selection
            or original_words != {key: hashlib.sha256(value.tobytes()).hexdigest() for key, value in p.items()}):
        raise AssertionError('Evaluation changed the selected panel or frozen generator')
    payloads = 0
    for phase, rows in [('calibration', 128), ('validation', 5), ('target_perturbed', 5)]:
        for name in CANDIDATES[-2:]:
            for filename in ('images.png.zip', 'tokens.utf8.zip'):
                with zipfile.ZipFile(folder/phase/name/filename) as archive:
                    if len(archive.namelist()) != rows or archive.testzip() is not None:
                        raise AssertionError('Synthetic physical output archive is incomplete')
                    payloads += rows
    return {'fit_calls': calls, 'calibration_rows': 128, 'validation_rows': 5,
            'target_perturbed_rows': 5, 'panel_candidates': len(panel), 'selected_index': chosen,
            'selection_sha256': seal, 'retained_png_plus_utf8_payloads': payloads,
            'offline_target_changes_leave_inference_words_unchanged': True,
            'generator_words_unchanged': True, 'new_bank_forward_calls_during_fit': 0,
            'synthetic_bank_has_declared_numerical_rewards_not_claimed_decoder_rewards': True,
            'benchmark_rows': 0, 'fit_summary_sha256': sha(folder/'fit/FIT_SUMMARY.json')}
