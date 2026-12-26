"""Fit two matched critics on the fixed fit rows, then freeze one calibration choice."""
import hashlib
from pathlib import Path
import time
import numpy as np
import risk_critic as critic
import critic_io as io
from critic_evaluation import CANDIDATES, evaluate
from frozen_dependencies import core, validation, sha


def fit_and_select(parameters, mean, batch, run_identity, folder, seed):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=False)
    if len(batch['observed']) != 512 or mean.tobytes() != batch['mean'].tobytes():
        raise ValueError('Fixed critic cohort or original fit normalizer differs')
    started = time.perf_counter()
    tree = core.forward(parameters, batch['observed'], mean)
    feature = tree.nodes[()].actor_features.copy()
    physical = validation.output_laws(tree, batch['labels'], batch['targets'],
                                      batch['indices'], folder/'counterfactual.png.zip')
    targets, moments, mean_loss = critic.paired_targets(physical['token_probabilities'],
                                                      physical['quality_reward_atoms'])
    np.savez_compressed(folder/'counterfactual_laws.npz', **physical, root_features=feature,
                        risk_targets=targets['risk'], mean_loss_targets=targets['mean_loss'],
                        static_moments=moments, static_mean_loss=mean_loss)
    counterfactual_seconds = time.perf_counter()-started
    del tree
    binding = {'run_identity': run_identity, 'fit_rows': 384,
               'fit_index_words_sha256': hashlib.sha256(batch['indices'][:384].tobytes()).hexdigest(),
               'counterfactual_law_sha256': sha(folder/'counterfactual_laws.npz')}
    models, records, stats = {}, {}, {}
    for kind in critic.KINDS:
        started = time.perf_counter()
        model, statistics = critic.fit(feature[:384], targets[kind][:384], kind)
        statistics['linear_fit_seconds'] = time.perf_counter()-started
        record = io.save_model(folder/(kind+'.npz'), model, binding)
        models[kind] = io.load_model(folder/record['file'], record)
        records[kind], stats[kind] = record, statistics
    centered = moments[:384]-moments[:384].mean(axis=0)
    stats['paired_risk_moment_diagnostics'] = {
        'route_variances': np.mean(centered**2, axis=0).tolist(),
        'covariances_with_emit': np.mean(centered[:, 1:]*centered[:, :1], axis=0).tolist(),
        'paired_difference_variances': np.var(targets['risk'][:384], axis=0).tolist(),
        'population_variance_reduction_claim': False}
    calibration = {k: (v if k == 'mean' else v[384:]) for k, v in batch.items()}
    candidates = evaluate(parameters, mean, calibration, models, folder/'calibration', seed)
    selected = min(range(9), key=lambda i: (-candidates[i]['metrics']['root_ce_eta4'], i))
    selection = {'schema': 'hepta.risk-advantage.calibration-selection.v1',
                 'run_identity': run_identity, 'candidate_order': list(CANDIDATES),
                 'calibration_rows': 128, 'selected_index': selected,
                 'selected_candidate': CANDIDATES[selected], 'candidates': candidates,
                 'selection_count': 1, 'validation_scoring_performed': False}
    io.write_json(folder/'SELECTION.json', selection)
    summary = {'schema': 'hepta.risk-advantage.fit.v1', 'run_identity': run_identity,
               'models': records, 'fit_statistics': stats,
               'selection_sha256': sha(folder/'SELECTION.json'),
               'selection_file': 'SELECTION.json', 'new_generator_updates': 0,
               'generator_parameter_words_before': {k: hashlib.sha256(v.tobytes()).hexdigest()
                                                    for k, v in parameters.items()},
               'cost': {'counterfactual_contexts': 512, 'counterfactual_paths': 7,
                        'counterfactual_qvi_tick_examples': 512*96,
                        'counterfactual_actor_examples': 512*7,
                        'counterfactual_head_examples': 512*7,
                        'counterfactual_initialization_examples': 512,
                        'counterfactual_physical_pngs': 512*7,
                        'counterfactual_seconds': counterfactual_seconds,
                        'linear_solves': 2, 'backpropagation_calls': 0},
               'confirmation_forward_examples': 0}
    io.write_json(folder/'FIT_SUMMARY.json', summary)
    return models, selection, summary
