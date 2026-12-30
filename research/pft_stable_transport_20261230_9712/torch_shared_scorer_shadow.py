"""Replay fixed, private shared-head candidates in the original Torch operation order.

This program does not fit weights, execute the encoder, update any production
file, select candidates, or assert a population-quality improvement.
"""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import sys
import time

import numpy as np
import torch
from torch.nn import functional as F


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def array_identity(value):
    return {"shape": list(value.shape), "dtype": str(value.dtype),
            "sha256": hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest()}


def max_error(left, right):
    return float(np.max(np.abs(left.astype(np.float64) - right.astype(np.float64))))


def load_arrays(path):
    with np.load(path, allow_pickle=False) as archive:
        return {name: archive[name].copy() for name in archive.files}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--inputs', type=Path, required=True)
    parser.add_argument('--candidates', type=Path, required=True)
    parser.add_argument('--binding', type=Path, required=True)
    parser.add_argument('--qualification', type=Path, required=True)
    parser.add_argument('--protocol', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    if str(torch.__version__) != '2.13.0+cpu' or torch.version.cuda is not None or torch.version.hip is not None:
        raise RuntimeError('Original CPU Torch environment mismatch')
    qualification = json.loads(args.qualification.read_text())
    binding = json.loads(args.binding.read_text())
    protocol = json.loads(args.protocol.read_text())
    identities = {name: digest(getattr(args, name))
                  for name in ('inputs', 'candidates', 'binding', 'qualification', 'protocol')}
    if (identities['inputs'] != qualification['input_sha256']
            or identities['candidates'] != qualification['candidate_archive_sha256']
            or identities['binding'] != qualification['binding_sha256']
            or identities['protocol'] != qualification['protocol_sha256']
            or identities['inputs'] != protocol['input_npz_sha256']):
        raise RuntimeError('Frozen input identity mismatch')
    original = load_arrays(args.inputs)
    candidates = load_arrays(args.candidates)
    groups = binding['groups']
    if len(groups) != 6 or protocol['features'] != 768 or protocol['candidates_per_group'] != 7:
        raise RuntimeError('Declared group shape mismatch')
    expected = [row['id'] for row in qualification['records'] if row['status'] == 'computed']
    actual = sorted(name.removesuffix('__A32') for name in candidates if name.endswith('__A32'))
    if sorted(expected) != actual or len(expected) != 14:
        raise RuntimeError('Candidate archive coverage mismatch')

    def tensor(value, shape):
        if value.dtype != np.float32 or value.shape != shape or not np.isfinite(value).all():
            raise ValueError('Expected finite exact-shaped F32 tensor')
        return torch.from_numpy(np.ascontiguousarray(value)).contiguous()

    weight = tensor(original['base_scorer3_weight_f32'], (1, 768))
    bias = tensor(original['base_scorer3_bias_f32'], (1,))
    fixed_b = tensor(original['child_scorer3_B'], (1, 1))
    original_a = tensor(original['child_scorer3_A'], (1, 768))
    row_index = torch.tensor([0], dtype=torch.int64, device='cpu')
    features = []
    captured = []
    for group in groups:
        prefix = group['prefix']
        features.append(tensor(original[prefix + '_child_h3'], (1, 7, 768)))
        stored = original[prefix + '_child_logits']
        if stored.dtype != np.float32 or stored.shape != (1, 7):
            raise RuntimeError('Captured-logit shape mismatch')
        captured.append(stored.copy())

    def replay(a):
        results = []
        with torch.no_grad():
            for x in features:
                # Keep each original [1, 7, 768] group separate. This is the
                # source RowLoRALinear order, including index_add semantics.
                y = F.linear(x, weight, bias).index_add(
                    -1, row_index, F.linear(F.linear(x, a), fixed_b))
                if y.dtype != torch.float32 or y.shape != (1, 7, 1) or y.device.type != 'cpu':
                    raise RuntimeError('Native replay dtype/device/shape mismatch')
                results.append(y.squeeze(-1).detach().numpy().copy())
        return results

    baseline = replay(original_a)
    baseline_rows = [{"group": group['prefix'],
                      "max_abs_error_vs_captured_torch": max_error(now, old),
                      "bitwise_equal_captured_torch": bool(np.array_equal(now.view(np.uint32), old.view(np.uint32))),
                      "finite": bool(np.isfinite(now).all()),
                      "logits_identity": array_identity(now)}
                     for group, now, old in zip(groups, baseline, captured)]
    records = []
    for identifier in expected:
        try:
            values = candidates[identifier + '__A32']
            a = tensor(values, (1, 768))
            predicted = replay(a)
            reference = candidates[identifier + '__numpy_logits32']
            if reference.dtype != np.float32 or reference.shape != (6, 7):
                raise RuntimeError('Declared NumPy reference mismatch')
            per_group = [{"group": group['prefix'],
                          "max_abs_error_vs_numpy": max_error(now, reference[i:i+1]),
                          "argmax_matches_numpy": bool(np.array_equal(now.argmax(-1), reference[i:i+1].argmax(-1))),
                          "finite": bool(np.isfinite(now).all()),
                          "logits_identity": array_identity(now)}
                         for i, (group, now) in enumerate(zip(groups, predicted))]
            stacked = np.concatenate(predicted, axis=0)
            records.append({"id": identifier, "status": "completed",
                            "A32_identity": array_identity(values),
                            "native_logits_identity": array_identity(stacked),
                            "max_abs_error_vs_numpy": max(row['max_abs_error_vs_numpy'] for row in per_group),
                            "all_argmax_match_numpy": all(row['argmax_matches_numpy'] for row in per_group),
                            "finite_actual_torch_float32_replay": all(row['finite'] for row in per_group),
                            "per_group": per_group})
        except Exception as error:
            records.append({"id": identifier, "status": "failed",
                            "error_type": type(error).__name__, "error": str(error),
                            "finite_actual_torch_float32_replay": False})
    if any(digest(getattr(args, name)) != sha for name, sha in identities.items()):
        raise RuntimeError('Read-only inputs changed')
    if torch.cuda.is_initialized():
        raise RuntimeError('Unexpected GPU initialization')
    cost = resource.getrusage(resource.RUSAGE_SELF)
    output = {"schema": "pft-laya-original-torch-fixed-shadow-v1",
              "inputs_sha256": identities['inputs'],
              "candidate_archive_sha256": identities['candidates'],
              "binding_sha256": identities['binding'],
              "qualification_sha256": identities['qualification'],
              "protocol_sha256": identities['protocol'],
              "source_sha256": digest(Path(__file__)),
              "python": sys.version, "numpy": np.__version__, "torch": str(torch.__version__),
              "device": "cpu", "compute_dtype": "torch.float32",
              "torch_threads": torch.get_num_threads(), "torch_interop_threads": torch.get_num_interop_threads(),
              "group_input_shape": [1, 7, 768], "group_count": len(groups),
              "groups_concatenated_for_linear_execution": False,
              "execution_order": "F.linear(x,W,bias).index_add(-1,[0],F.linear(F.linear(x,A),B))",
              "baseline": baseline_rows,
              "baseline_bitwise_equal_all_groups": all(row['bitwise_equal_captured_torch'] for row in baseline_rows),
              "baseline_max_abs_error_vs_captured": max(row['max_abs_error_vs_captured_torch'] for row in baseline_rows),
              "expected_computed_candidates": len(expected), "records": records,
              "prior_uncomputed_configuration_failures": [{"id": row['id'], "error_type": row.get('error_type'),
                                                            "error": row.get('error')}
                                                           for row in qualification['records'] if row['status'] != 'computed'],
              "all_computed_candidates_finite_actual_torch_float32": all(row['finite_actual_torch_float32_replay'] for row in records),
              "cross_library_error_tolerance_gate_predeclared": False,
              "all_inputs_unchanged": True, "encoder_forwards": 0, "fitting_steps": 0,
              "production_writes": 0, "GPU_initialized": False,
              "population_quality_evaluated": False,
              "cost": {"wall_seconds_after_import": time.perf_counter()-started,
                       "process_user_seconds": cost.ru_utime, "process_system_seconds": cost.ru_stime,
                       "process_max_rss_kib": cost.ru_maxrss}}
    args.output.write_text(json.dumps(output, indent=2, allow_nan=False) + '\n')
    print(json.dumps({"output_sha256": digest(args.output), "bytes": args.output.stat().st_size,
                      "baseline_bitwise_equal_all_groups": output['baseline_bitwise_equal_all_groups'],
                      "baseline_max_abs_error_vs_captured": output['baseline_max_abs_error_vs_captured'],
                      "candidate_count": len(records),
                      "all_computed_candidates_finite_actual_torch_float32": output['all_computed_candidates_finite_actual_torch_float32'],
                      "candidate_max_abs_error_vs_numpy": max(row.get('max_abs_error_vs_numpy', 0.0) for row in records),
                      "cost": output['cost']}), flush=True)
    if not output['all_computed_candidates_finite_actual_torch_float32']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
