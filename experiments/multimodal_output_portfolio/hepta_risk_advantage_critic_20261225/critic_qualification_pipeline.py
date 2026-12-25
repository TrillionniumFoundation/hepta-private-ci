"""One synthetic fixed-size fit/calibration pipeline, including all nine outputs."""
import hashlib
import json
import zipfile
import numpy as np
from critic_evaluation import CANDIDATES, evaluate
from critic_training import fit_and_select
from frozen_dependencies import base, core, sha


def check(teacher, folder, binding):
    parameters, _, _, _, mean = base.fixture.fixture(teacher)
    before = {k: hashlib.sha256(v.tobytes()).hexdigest() for k, v in parameters.items()}
    rng = np.random.default_rng(2026122583)
    targets = rng.uniform(.15, .85, (512, 64))
    batch = {'observed': np.where(core.VISIBLE, targets, 0.), 'targets': targets,
             'labels': rng.integers(0, 10, 512), 'indices': np.arange(10000, 10512), 'mean': mean}
    models, selection, summary = fit_and_select(parameters, mean, batch, binding, folder/'fit', 17)
    selected_path = folder/'fit/SELECTION.json'
    digest_before = sha(selected_path)
    if (len(selection['candidates']) != 9 or selection['candidate_order'] != list(CANDIDATES)
            or selection['selected_index'] != min(range(9), key=lambda i:
                (-selection['candidates'][i]['metrics']['root_ce_eta4'], i))
            or any(m.fit_rows != 384 for m in models.values())):
        raise AssertionError('The fixed fit/calibration contract differs')
    with np.load(folder/'fit/counterfactual_laws.npz', allow_pickle=False) as arrays:
        z = arrays['root_features'][:384]
        expected_mean = z.mean(axis=0)
        constant = z.max(axis=0) == z.min(axis=0)
        expected_mean[constant] = z[0, constant]
        if any(m.mean.tobytes() != expected_mean.tobytes() for m in models.values()):
            raise AssertionError('Normalizer includes rows outside the 384 fit subset')
    target = rng.uniform(.15, .85, (5, 64))
    heldout = {'observed': np.where(core.VISIBLE, target, 0.), 'targets': target,
               'labels': rng.integers(0, 10, 5), 'indices': np.arange(20000, 20005), 'mean': mean}
    validation = evaluate(parameters, mean, heldout, models, folder/'synthetic_validation', 17)
    if (sha(selected_path) != digest_before
            or before != {k: hashlib.sha256(v.tobytes()).hexdigest() for k, v in parameters.items()}):
        raise AssertionError('Evaluation changed the choice or generator')
    counts = {'png': 0, 'utf8': 0}
    for split, rows in [('fit/calibration', 128), ('synthetic_validation', 5)]:
        for name in CANDIDATES:
            for kind, filename in [('png', 'images.png.zip'), ('utf8', 'tokens.utf8.zip')]:
                with zipfile.ZipFile(folder/split/name/filename) as archive:
                    if len(archive.namelist()) != rows or archive.testzip() is not None:
                        raise AssertionError('Physical candidate archive is incomplete')
                    counts[kind] += rows
    if json.loads(selected_path.read_text()) != selection:
        raise AssertionError('JSON roundtrip changed the fixed candidate order or choice')
    return {'synthetic_fit_rows': 384, 'synthetic_calibration_rows': 128,
            'synthetic_validation_rows': 5, 'physical_payloads': counts,
            'selected': selection['selected_candidate'], 'selection_sha256': digest_before,
            'validation_candidates': len(validation), 'generator_words_unchanged': True,
            'counterfactual_cost': summary['cost'], 'benchmark_rows': 0}
