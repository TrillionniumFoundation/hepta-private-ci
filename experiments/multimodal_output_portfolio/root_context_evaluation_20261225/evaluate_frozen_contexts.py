"""Single frozen-policy evaluation on declared new public synthetic contexts."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import resource
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
SOURCE = Path(os.environ.get('HEPTA_WEIGHTED_ROOT_SOURCE', str(HERE.parent / 'weighted_root_control_20261225')))


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    protocol = json.loads((HERE / 'PROTOCOL.json').read_bytes())
    freeze = json.loads((HERE / 'SOURCE_MANIFEST.json').read_bytes())
    for name, item in freeze['files'].items():
        if digest(HERE / name) != item['sha256']:
            raise RuntimeError('source changed after freeze: ' + name)
    if digest(SOURCE / 'SOURCE_MANIFEST.json') != protocol['source_manifest_sha256']:
        raise RuntimeError('upstream source manifest mismatch')
    checkpoint = SOURCE / 'results/local_public_synthetic_v1/RETAINED_ARRAYS.npz'
    if digest(checkpoint) != protocol['checkpoint_sha256']:
        raise RuntimeError('frozen checkpoint mismatch')
    resource.setrlimit(resource.RLIMIT_CPU, (90, 100))
    resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
    resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))
    sys.path.insert(0, str(SOURCE))
    import numpy as np
    import weighted_control_core as core
    from weighted_control_dependencies import target_law
    from weighted_control_objective import evaluate
    from weighted_control_qualification_support import path_law, external_net_ce
    from weighted_visible_kernel import FrozenVisibleKernel
    from verify_weighted_root_control import identity, profiler

    result = {'schema': protocol['schema'], 'passed': False, 'protocol': protocol,
              'source_identity': identity(), 'models': {}, 'environment': {
                  'python': platform.python_version(), 'numpy': np.__version__,
                  'thread_environment': {k: os.environ.get(k) for k in (
                      'OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS')}}}
    arrays, paths, counters = {}, {}, {}
    start = time.monotonic()
    previous = sys.getprofile()
    sys.setprofile(profiler(counters))
    try:
        with np.load(checkpoint, allow_pickle=False) as old:
            mean = old['mean'].copy()
            signal = FrozenVisibleKernel(old['visible_kernel_weight'].copy(), old['visible_kernel_bias'].copy())
            provider = target_law.FrozenAffineLawMap(old['target_map_weight'].copy(),
                old['target_map_bias'].copy(), old['target_labels'].copy(), old['target_templates'].copy())
            rng = np.random.Generator(np.random.PCG64(protocol['seed']))
            observed = np.zeros((protocol['context_count'], 64), dtype=np.float64)
            visible = np.asarray(core.VISIBLE)
            if visible.dtype != np.bool_ or visible.shape != (64,) or int(visible.sum()) != 32:
                raise ValueError('the frozen 32-of-64 visible mask contract changed')
            observed[:, visible] = rng.uniform(.34, .66, (protocol['context_count'], int(visible.sum())))
            if any(np.array_equal(row, prior) for row in observed for prior in old['observed']):
                raise AssertionError('new context exactly equals an old fitting context')
            arrays.update(observed=observed, mean=mean)
            for name in protocol['models']:
                parameters = {k: old[name + '_parameter_' + k].copy() for k in core.SHAPES}
                for k, value in parameters.items():
                    arrays[name + '_parameter_' + k] = value
                before = dict(counters)
                with np.errstate(over='raise', invalid='raise', divide='raise', under='ignore'):
                    tree = core.forward(parameters, observed, mean, signal)
                    objective = evaluate(tree, provider.bind(observed))
                records = path_law(tree, objective)
                ce = external_net_ce(records)
                if abs(ce - objective.metrics['root_physical_flat_ce_diagnostic']) > 2e-13:
                    raise AssertionError('independent complete-path CE mismatch')
                context_moments, context_work = [], []
                for i in range(len(observed)):
                    rows = [row for row in records if row['context'] == i]
                    context_moments.append(math.fsum(row['mass'] * math.exp(-4 * row['external_net_terminal_ce']) for row in rows))
                    context_work.append(math.fsum(row['mass'] * row['work_units'] for row in rows))
                for i, (path, node) in enumerate(tree.nodes.items()):
                    arrays[f'{name}_node_{i}_outputs'] = node.outputs
                    arrays[f'{name}_node_{i}_policy'] = node.policy
                    arrays[f'{name}_node_{i}_state'] = node.state.flat()
                direct_moments = np.exp(-4 * (objective.leaves[()].value - 4 * core.PRICE))
                arrays[name + '_context_moments'] = np.array(context_moments)
                arrays[name + '_context_work'] = np.array(context_work)
                arrays[name + '_direct_emit_context_moments'] = direct_moments
                paths[name] = records
                result['models'][name] = {'metrics': objective.metrics, 'independent_external_ce': ce,
                    'direct_emit_diagnostic_ce': -math.log(math.fsum(direct_moments) / len(observed))/4,
                    'direct_emit_diagnostic_work': 4,
                    'actual_calls': {k: v - before.get(k, 0) for k, v in counters.items() if v != before.get(k, 0)}}
                (args.output / 'PREFIX.json').write_text(json.dumps(result, indent=2) + '\n')
        difference = arrays['candidate_2_context_moments'] - arrays['baseline_context_moments']
        width = math.exp(.08) - math.exp(-4)
        radius = width * math.sqrt(2 * math.log(40) / protocol['context_count'])
        center = math.fsum(difference) / len(difference)
        result['paired_population_moment_check'] = {'n': len(difference), 'alpha': .05,
            'mean_difference': center, 'hoeffding_radius': radius,
            'lower': center-radius, 'upper': center+radius,
            'noninferiority_supported': center+radius <= 0,
            'contexts_with_lower_candidate_moment': int(np.count_nonzero(difference < 0)),
            'contexts_with_higher_candidate_moment': int(np.count_nonzero(difference > 0)),
            'interpretation': 'Lower moment means higher external CE; one fixed synthetic-population comparison,no selection'}
        result['source_identity_after'] = identity()
        result['passed'] = True
    except Exception as error:
        result.update(exception=type(error).__name__, reason=str(error), traceback=traceback.format_exc())
    finally:
        sys.setprofile(previous)
        result.update(wall_seconds=time.monotonic()-start, actual_calls=counters)
        np.savez_compressed(args.output / 'RETAINED_ARRAYS.npz', **arrays)
        (args.output / 'PATH_LAWS.json').write_text(json.dumps(paths, separators=(',', ':')) + '\n')
        (args.output / 'RESULT.json').write_text(json.dumps(result, indent=2) + '\n')
        manifest = {p.name: {'bytes': p.stat().st_size, 'sha256': digest(p)} for p in args.output.iterdir() if p.is_file()}
        (args.output / 'RESULT_MANIFEST.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps({'passed': result['passed'], 'wall_seconds': result['wall_seconds'],
                      'models': result['models'], 'population': result.get('paired_population_moment_check')}, indent=2))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
