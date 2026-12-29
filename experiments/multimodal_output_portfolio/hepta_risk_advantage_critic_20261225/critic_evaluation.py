"""Execute every frozen candidate and retain physical PNG and UTF-8 outputs."""
import hashlib
from pathlib import Path
import time
import zipfile
import numpy as np
import risk_critic as critic
import critic_inference
from frozen_dependencies import inference, validation, sha
from critic_io import write_json

CANDIDATES = (*critic.NAMES, 'risk_advantage_critic', 'mean_loss_advantage_critic')


def evaluate(parameters, mean, batch, models, folder, seed):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=False)
    if set(models) != set(critic.KINDS):
        raise ValueError('Both predeclared matched critics are required')
    n = len(batch['observed'])
    uniforms = np.random.default_rng(202612274+seed).random(n)
    candidates = []
    for index, name in enumerate(CANDIDATES):
        started = time.perf_counter()
        out = folder/name
        out.mkdir()
        if index < 7:
            execution = inference.infer_static(parameters, mean, batch['observed'],
                        route=critic.PATHS[index], token_uniforms=uniforms)
        else:
            execution = critic_inference.infer(parameters, mean, batch['observed'],
                        models[critic.KINDS[index-7]], token_uniforms=uniforms)
        metrics, arrays = validation.execution_law(execution, batch['labels'], batch['targets'],
                                                  batch['indices'], out/'images.png.zip')
        gross = arrays['atom_reward']+critic.PRICE*arrays['charged_work'][:, None]
        gross_moment = np.sum(arrays['atom_probability']*np.exp(-critic.ETA*gross), axis=1)
        metrics.update(root_quality_ce_eta4=critic.ce(gross_moment),
                       root_ce_eta4_common_work4=critic.ce(gross_moment)-4*critic.PRICE)
        np.savez_compressed(out/'law.npz', **arrays)
        details = {'terminal_state': execution['terminal_state'], 'token_uniforms': uniforms}
        for key in ('root_features', 'predicted_advantages', 'route_indices'):
            if key in execution:
                details[key] = execution[key]
        np.savez_compressed(out/'execution_arrays.npz', **details)
        tokens = []
        with zipfile.ZipFile(out/'tokens.utf8.zip', 'x', zipfile.ZIP_DEFLATED) as archive:
            for row, digit in zip(batch['indices'], execution['sampled_tokens']):
                raw = str(int(digit)).encode('utf-8')
                if len(raw) != 1 or int(raw.decode('utf-8')) != int(digit):
                    raise AssertionError('Physical token serialization differs')
                archive.writestr(f'{int(row):04d}.txt', raw)
                tokens.append({'index': int(row), 'token': int(digit),
                               'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)})
        write_json(out/'tokens.json', tokens)
        route_indices = [critic.PATHS.index(tuple(route[:depth]))
                         for route, depth in zip(execution['routes'], execution['generations'])]
        cost = {'qvi_tick_examples': execution['qvi_tick_examples'],
                'qvi_step_calls': execution['qvi_step_calls'],
                'controller_examples': execution['controller_evaluations'],
                'legacy_actor_examples': execution.get('legacy_actor_evaluations', 0),
                'initialization_examples': n, 'paired_head_examples': n,
                'physical_pngs': n, 'physical_tokens': n,
                'generation_seconds': execution['wall_seconds'],
                'execution_codec_and_retention_seconds': time.perf_counter()-started,
                'maximum_mass_error': execution['maximum_mass_error'],
                'abstract_work_sum': int(execution['charged_work'].sum())}
        write_json(out/'execution.json', cost)
        candidates.append({'candidate_index': index, 'candidate_id': name,
                'metrics': metrics, 'route_counts': np.bincount(route_indices, minlength=7).tolist(),
                'cost': cost, 'law_file': name+'/law.npz', 'law_sha256': sha(out/'law.npz'),
                'png_archive_sha256': sha(out/'images.png.zip'),
                'token_archive_sha256': sha(out/'tokens.utf8.zip'),
                'execution_arrays_sha256': sha(out/'execution_arrays.npz')})
    return candidates
