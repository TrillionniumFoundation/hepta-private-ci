"""Two newly executed trees, exact terminal laws, and all physical output originals."""
import hashlib
from pathlib import Path
import time
import zipfile
import numpy as np
import fee_tree as trees
from fee_dependencies import validation, sha, write_json
from fee_inference import infer
from fee_originals import PRIOR_NAMES

CANDIDATES = (*PRIOR_NAMES, *trees.NAMES)


def evaluate(parameters, mean, batch, models, folder, uniforms):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=False)
    if set(models) != set(trees.KINDS):
        raise ValueError('Both matched fee-aware trees are required')
    candidates = []
    for offset, kind in enumerate(trees.KINDS):
        started = time.perf_counter()
        name = trees.NAMES[offset]
        out = folder/name
        out.mkdir()
        execution = infer(parameters, mean, batch['observed'], models[kind], token_uniforms=uniforms)
        metrics, arrays = validation.execution_law(execution, batch['labels'], batch['targets'],
                                                  batch['indices'], out/'images.png.zip')
        np.savez_compressed(out/'law.npz', **arrays)
        names = ('terminal_state', 'root_features', 'route_indices', 'tree_depth',
                 'visited_nodes', 'left_branch', 'leaf_indices')
        np.savez_compressed(out/'execution_arrays.npz', token_uniforms=uniforms,
                            **{key: execution[key] for key in names})
        tokens = []
        with zipfile.ZipFile(out/'tokens.utf8.zip', 'x', zipfile.ZIP_DEFLATED) as archive:
            for row, digit in zip(batch['indices'], execution['sampled_tokens']):
                raw = str(int(digit)).encode('utf-8')
                if len(raw) != 1 or int(raw.decode('utf-8')) != int(digit):
                    raise AssertionError('Physical token serialization differs')
                archive.writestr(f'{int(row):04d}.txt', raw)
                tokens.append({'index': int(row), 'token': int(digit), 'bytes': len(raw),
                               'sha256': hashlib.sha256(raw).hexdigest()})
        write_json(out/'tokens.json', tokens)
        cost = {'qvi_tick_examples': execution['qvi_tick_examples'],
                'qvi_step_calls': execution['qvi_step_calls'],
                'controller_examples': execution['controller_evaluations'],
                'tree_tests': execution['tree_tests'], 'legacy_actor_examples': 0,
                'linear_critic_examples': 0, 'initialization_examples': len(uniforms),
                'paired_head_examples': len(uniforms), 'physical_pngs': len(uniforms),
                'physical_tokens': len(uniforms), 'abstract_work_sum': int(execution['charged_work'].sum()),
                'generation_seconds': execution['wall_seconds'],
                'execution_codec_and_retention_seconds': time.perf_counter()-started,
                'maximum_mass_error': execution['maximum_mass_error']}
        write_json(out/'execution.json', cost)
        candidates.append({'candidate_index': 9+offset, 'candidate_id': name, 'metrics': metrics,
            'route_counts': np.bincount(execution['route_indices'], minlength=7).tolist(),
            'tree_depth_counts': np.bincount(execution['tree_depth'], minlength=5).tolist(),
            'cost': cost, 'law_file': name+'/law.npz', 'law_sha256': sha(out/'law.npz'),
            'png_archive_sha256': sha(out/'images.png.zip'),
            'token_archive_sha256': sha(out/'tokens.utf8.zip'),
            'execution_arrays_sha256': sha(out/'execution_arrays.npz'),
            'origin': {'kind': 'new_fee_aware_tree_execution'}})
    return candidates


def combine(prior, new):
    result = [*prior, *new]
    if (len(result) != len(CANDIDATES) or any(c['candidate_index'] != i or c['candidate_id'] != name
            for i, (c, name) in enumerate(zip(result, CANDIDATES)))):
        raise ValueError('The complete fixed eleven-candidate panel is required')
    for candidate in result:
        if not np.isfinite(candidate['metrics']['root_ce_eta4']):
            raise ValueError('Nonfinite calibration or report score')
    return result


def select(candidates):
    if len(candidates) != len(CANDIDATES):
        raise ValueError('Selection requires the complete frozen panel')
    combine(candidates[:9], candidates[9:])
    return min(range(len(CANDIDATES)), key=lambda i: (-candidates[i]['metrics']['root_ce_eta4'], i))
