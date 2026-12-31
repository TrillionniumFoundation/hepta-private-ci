"""One new frozen direct rank-two construction and explicit receiver experiment."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time
from types import SimpleNamespace
import numpy as np
import scipy
import packet
import rank2_math
import receiver_benchmark
import trial_bindings as binding
from trial_bindings import EXPECTED, sha, save, record, array_records


def main(args):
    args.out.mkdir(parents=True, exist_ok=False)
    started, cpu = time.perf_counter(), time.process_time()
    result = {'schema': 'hepta.rank2-direct.construction.v1', 'status': 'failed',
        'freeze_sha256': args.freeze_sha256, 'parent_artifact_sha256': EXPECTED,
        'new_candidates_attempted': 0, 'new_candidates_completed': 0,
        'native_Torch_forwards': 0, 'full_f64_reference_groups': 0,
        'full_f64_reference_groups_attempted': 0,
        'optimizations': 0, 'private_data_previously_exposed': True,
        'holdout_groups': 0, 'production_writes': 0,
        'independent_model_generalization_claimed': False}
    paths, before = {}, {}
    try:
        freeze, paths = binding.bind(args, [sys.modules[__name__], packet,
            rank2_math, receiver_benchmark, binding])
        before = {k: sha(p) for k, p in paths.items()}
        if (platform.python_version(), np.__version__, scipy.__version__) != ('3.12.16', '2.3.5', '1.17.0'):
            raise ValueError('fixed numerical software profile changed')
        if len(os.sched_getaffinity(0)) != 1:
            raise ValueError('one CPU affinity required')
        if any(os.environ.get(k) != '1' for k in ['OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS']):
            raise ValueError('single-thread profile required')
        sys.path.insert(0, str(args.original_source.resolve()))
        import run_joint_scale as parent
        parent_args = SimpleNamespace(inputs=args.input, input_manifest=paths['input_manifest'],
            protocol=paths['protocol'], protocol_sha256=EXPECTED['protocol'],
            source_manifest=paths['source_manifest'], source_manifest_sha256=EXPECTED['source_manifest'],
            source_root=args.original_source, construction_seal=paths['seal'],
            construction_seal_sha256=EXPECTED['seal'])
        protocol, input_manifest, data = parent.binding(parent_args, load=True)
        old_result, old_candidate, analytic = parent.load_construction(parent_args, protocol)
        result['actual_npz_files_loaded'] = 3
        rows = old_candidate['selected_rows']
        if rows.dtype != np.int64 or not np.array_equal(rows, np.arange(4, 768)):
            raise ValueError('fixed selected rows changed')
        scalar = old_result['record']['scalar']
        scale, u = scalar['head_scale_binary64'], scalar['u_binary64']
        if scale != 65.88099360602811 or u != 1. / scale:
            raise ValueError('original fixed scalar mismatch')
        original = parent.core.parameters(data)
        parent_id = hashlib.sha256(json.dumps(array_records(original), sort_keys=True,
            separators=(',', ':')).encode()).hexdigest()
        result['new_candidates_attempted'] = 1
        left, right, info = rank2_math.make_factors(analytic['K'], analytic['Z0_selected'],
            analytic['original_selected_head'], analytic['targets'], analytic['fixed_contribution'],
            analytic['gamma0'], analytic['gamma1'], analytic['kappa'], u)
        final = packet.materialize_rank2(original, rows, left, right, old_candidate['base_w3_f32'])
        result['new_candidates_completed'] = 1
        result['construction_info'] = info
        result['storage_binding'] = parent.core.parameter_binding(original, final,
            final['base_w1'], old_candidate['base_w3_f32'], rows)
        if not all(result['storage_binding'][key] for key in ['all_fields_match_expected',
            'unselected_body_rows_bitwise_unchanged', 'unselected_head_coefficients_bitwise_unchanged']):
            raise ValueError('ten-field storage binding failed')
        candidate = dict(final, selected_rows=rows.copy(), targets=analytic['targets'].copy(),
            left=left, right=right)
        archive = args.out/'RANK2_DIRECT_CANDIDATE.private.npz'
        np.savez_compressed(archive, **candidate)
        archive.chmod(0o600)
        blobs = {'rank2': packet.encode_rank2(original, parent_id, rows, left, right,
                     final['base_w3'], final),
                 'dense': packet.encode_dense(original, parent_id, rows, final['base_w1'][rows],
                     final['base_w3'], final)}
        for name, blob in blobs.items():
            path = args.out/(name.upper()+'_PACKET.private.bin')
            path.write_bytes(blob)
            path.chmod(0o600)
        result['receiver'] = {}
        receiver_benchmark.benchmark(blobs, original, parent_id, final, trace=result['receiver'])
        result['full_f64_reference_groups_attempted'] = 6
        z, logits = parent.ref.reference(dict(data, base_w1=final['base_w1'].astype(np.float64),
            base_w3=final['base_w3'].astype(np.float64)))
        if z.shape != (6, 7, 768) or logits.shape != (6, 7) or not np.isfinite(z).all() or not np.isfinite(logits).all():
            raise ValueError('nonfinite or malformed full reference output')
        result['full_f64_reference_groups'] = 6
        result['f64_reference_metrics'] = parent.safe_metrics(logits, analytic['targets'], data['target_slots'])
        result['stored_preactivation_f64_minimum'] = float(z[..., rows].min())
        result['stored_f64_preactivation_at_least_5_5'] = bool(np.all(z[..., rows] >= 5.5))
        result['original_design_floor_6'] = old_result['record']['design_floor_met_in_binary64']
        result['original_Y_f64_minimum'] = old_result['record']['minimum_activation']
        result['stored_f64_metrics_are_not_interval_proof'] = True
        result['physical_cost_f64_display'] = parent.core.physical_cost(data, final['base_w1'], final['base_w3'])
        result['changed_vs_original_joint_body_words'] = int(np.count_nonzero(
            final['base_w1'].view(np.uint32) != old_candidate['base_w1_f32'].view(np.uint32)))
        save(args.out/'RANK2_DIRECT_CANDIDATE_MANIFEST.json', {
            'schema': 'hepta.rank2-direct.candidate-manifest.v1', 'freeze_sha256': args.freeze_sha256,
            'parent_id': parent_id, 'candidate': record(archive),
            'candidate_arrays': array_records(candidate), 'original_fields': array_records(original),
            'final_fields': array_records(final), 'head_copied_from_original_joint': True,
            'packet_files': [record(args.out/(k.upper()+'_PACKET.private.bin')) for k in blobs]})
        result['status'] = 'constructed_and_receivers_verified'
    except Exception as error:
        result['error'] = {'type': type(error).__name__, 'message': str(error)[:600]}
    after, after_errors = {}, {}
    for key, path in paths.items():
        try:
            after[key] = sha(path)
        except Exception as error:
            after[key] = None
            after_errors[key] = {'type': type(error).__name__, 'message': str(error)[:300]}
    if after_errors:
        result['final_binding_errors'] = after_errors
    result['bound_bytes_unchanged'] = bool(before) and before == after
    if not result['bound_bytes_unchanged']:
        result['status'] = 'failed'
    result['internal_cost'] = {'wall_seconds': time.perf_counter()-started,
        'cpu_seconds': time.process_time()-cpu,
        'peak_rss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        'scope': 'Nested after-import process scope, not added to whole child cost.'}
    save(args.out/'RANK2_DIRECT_PUBLIC_RESULTS.json', result)
    save(args.out/'RANK2_DIRECT_SEAL.json', {'schema': 'hepta.rank2-direct.seal.v1',
        'freeze_sha256': args.freeze_sha256, 'status': result['status'],
        'files': [record(p) for p in sorted(args.out.iterdir()) if p.is_file()]})
    print(json.dumps({'status': result['status'], 'new_candidates': result['new_candidates_completed'],
        'seal_sha256': sha(args.out/'RANK2_DIRECT_SEAL.json')}))
    return result['status'] == 'constructed_and_receivers_verified'


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for key in ['input', 'construction', 'original-source', 'freeze', 'out']:
        parser.add_argument('--'+key, type=Path, required=True)
    parser.add_argument('--freeze-sha256', required=True)
    raise SystemExit(0 if main(parser.parse_args()) else 2)
