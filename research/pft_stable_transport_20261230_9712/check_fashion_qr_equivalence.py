"""Numerical shard equivalence on sealed training anchors; no test access."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
import numpy as np


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--experiment-root', type=Path, required=True)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--selection-manifest', type=Path, required=True)
    parser.add_argument('--source-manifest-sha256', required=True)
    parser.add_argument('--selection-sha256', required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    sys.path.insert(0, str(args.experiment_root))
    sys.path.insert(0, str(args.source_root))
    from experiment_common import verify_sources, partitions, read_images, preprocess, extract_features
    from run_stage2 import load_sealed
    from tools.parameter_field.distributed_stable import summarize_stable, merge_stable, solve_stable_summary
    protocol, manifest = verify_sources(args.source_manifest_sha256)
    sealed, loaded = load_sealed(args, protocol)
    train = next(x for x in manifest['files'] if x['role'] == 'train_images')
    image_path = args.experiment_root / 'cache' / train['name']
    if sha(image_path) != train['sha256']:
        raise ValueError('existing training-image cache identity mismatch')
    indices = partitions(protocol)['protect']
    inputs = preprocess(read_images(image_path, 60000)[indices])
    rows = []
    for report, values, old_body, new_body in loaded:
        h0, h1 = extract_features(inputs, old_body), extract_features(inputs, new_body)
        prior = values['head__base']
        targets = h0 @ prior.T
        coordinate_id = report['changed_parameter_sha256'] + ':pooled-hidden33-v1'
        lookup = {x['id']: x for x in report['candidates']}
        for family in ['anchors_32', 'anchors_400']:
            chosen = report['selected_ids'][family]
            spec = lookup[chosen]
            if spec['method'] != 'stable_transport':
                rows.append({'seed': report['seed'], 'family': family, 'status': 'not_stable_candidate', 'id': chosen})
                continue
            n = spec['anchors']
            contract = 'global-uniform-mass-1/' + str(n)
            blocks = np.array_split(np.arange(n), 4)
            leaves = [summarize_stable(h1[k], targets[k], np.full(len(k), 1/n), indices[k],
                                       coordinate_id=coordinate_id, weight_contract_id=contract) for k in blocks]
            combined = merge_stable(merge_stable(leaves[0], leaves[1]), merge_stable(leaves[2], leaves[3]))
            solved = solve_stable_summary(combined, prior, expected_coordinate_id=coordinate_id,
                                          expected_weight_contract_id=contract, ridge=spec['ridge_used'],
                                          radius=spec['radius_used'], storage_dtype='float64')
            expected = values[spec['head_key']]
            error = float(np.max(np.abs(solved.field - expected)))
            ref_objective = spec['solver']['stored_regularized_objective']
            objective_error = abs(solved.diagnostics['stored_regularized_objective'] - ref_objective)
            field_ok = bool(np.allclose(solved.field, expected, atol=1e-8, rtol=1e-8))
            objective_ok = bool(objective_error <= 1e-10 + 1e-8 * abs(ref_objective))
            leaf_bytes = sum(x.quadratic.r.nbytes + x.quadratic.rhs.nbytes + 8 for x in leaves)
            rows.append({'seed': report['seed'], 'family': family, 'id': chosen, 'status': 'computed',
                         'head_key_unchanged': spec['head_key'], 'fixed_ridge': spec['ridge_used'],
                         'fixed_radius': spec['radius_used'], 'original_anchors': n,
                         'logical_worker_count': 4, 'shard_sizes': [len(k) for k in blocks],
                         'max_abs_field_error': error, 'field_allclose_passed': field_ok,
                         'objective_abs_error': objective_error, 'objective_comparison_passed': objective_ok,
                         'raw_weighted_design_target_bytes': int(n * (h1.shape[1] + targets.shape[1]) * 8),
                         'all_leaf_numeric_summary_bytes': int(leaf_bytes),
                         'row_identity_bytes_for_either_transport': n * 8,
                         'coordinator_numeric_summary_bytes': solved.diagnostics['numeric_summary_bytes'],
                         'restored_irreducible_half_squared_error': solved.diagnostics['irreducible_half_squared_error'],
                         'solver_diagnostics': solved.diagnostics})
    result = {
        'schema': 'hepta.frozen-fashion-qr-equivalence.v1',
        'selection_manifest_sha256': args.selection_sha256,
        'source_manifest_sha256': args.source_manifest_sha256,
        'script_sha256': sha(__file__),
        'additional_source_sha256': {name: sha(args.source_root / 'tools/parameter_field' / name)
                                    for name in ['distributed_stable.py', 'mergeable_readout.py', 'stable_transport.py']},
        'training_images_sha256': train['sha256'], 'training_labels_read': False,
        'test_images_or_labels_read': False, 'new_hyperparameter_selection': False,
        'frozen_checkpoint_files_modified': False,
        'equivalence_atol': 1e-8, 'equivalence_rtol': 1e-8,
        'objective_atol': 1e-10, 'objective_rtol': 1e-8,
        'network_execution_performed': False,
        'network_protocol_and_serialization_bytes_measured': False,
        'scope': 'Four logical shards on one CPU; finite-objective equivalence and numeric payload accounting only',
        'all_six_presealed_stable_fields_equivalent': len(rows) == 6 and all(
            r.get('field_allclose_passed') and r.get('objective_comparison_passed') for r in rows),
        'records': rows, 'wall_seconds': time.perf_counter() - started,
        'wide_short_counterexample_bytes': {
            'shape': [42, 768, 2], 'shards': [11, 11, 10, 10],
            'raw_weighted_design_target': 42 * 770 * 8,
            'all_leaf_numeric_summaries': 42 * 770 * 8 + 4 * 8,
            'reason': 'Each shard has fewer rows than features, so reduced QR cannot reduce its numeric matrix dimensions.'}}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
    print(json.dumps({'all_six_equivalent': result['all_six_presealed_stable_fields_equivalent'],
                      'wall_seconds': result['wall_seconds'], 'output_sha256': sha(args.out)}))
    if not result['all_six_presealed_stable_fields_equivalent']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
