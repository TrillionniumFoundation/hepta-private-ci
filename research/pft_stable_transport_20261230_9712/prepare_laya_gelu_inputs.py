"""Bind the original small scorer tensors to a consistent F64 edit reference."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import struct
import sys
import numpy as np
import scipy

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.parameter_field.gelu_scorer import gelu_exact

IDENTITIES = {
    'base': '242fbf9af6a180f06cf5cf355c4fb977d1495d3418494520d3cb344c09fe01df',
    'fresh': '7d6f31c7e956e055ae934777945b0062a64b679b60e9902dc17116b273ed42f1',
    'adapter': '94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0',
    'binding': '3e7260c2c2166f1c668e6f1143b3e83a52daba7cdc1fd325f0eea9bebf80a54c',
    'native_z': '41c24b96f65d9c7fbad0ecbc76d8a4958dcba2dce9f25b50840d625efb7d8d04',
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    for name in IDENTITIES:
        parser.add_argument('--' + name.replace('_', '-'), type=Path, required=True)
    parser.add_argument('--private-output', type=Path, required=True)
    parser.add_argument('--manifest', type=Path, required=True)
    args = parser.parse_args()
    if args.private_output.exists() or args.manifest.exists():
        raise ValueError('Preserve previously prepared evidence')
    raw = {name: getattr(args, name).read_bytes() for name in IDENTITIES}
    if any(sha(raw[name]) != expected for name, expected in IDENTITIES.items()):
        raise ValueError('Original input identity mismatch')
    base = raw['base']
    arrays = {}
    for key, shape, lo, hi in [
        ('base_ln_bias', (768,), 0, 1536),
        ('base_ln_weight', (768,), 1536, 3072),
        ('base_b1', (768,), 3072, 4608),
        ('base_w1', (768, 768), 4608, 1184256),
        ('base_b3', (1,), 1184256, 1184258),
        ('base_w3', (768,), 1184258, 1185794),
    ]:
        arrays[key] = np.frombuffer(base[lo:hi], dtype='<f2').reshape(shape).astype(np.float64)
    child = raw['adapter']
    length = struct.unpack('<Q', child[:8])[0]
    header = json.loads(child[8:8 + length])
    begin = 8 + length
    for key, tensor, shape in [
        ('a1', 'model.scorer.1.A', (2, 768)),
        ('b1', 'model.scorer.1.B', (4, 2)),
        ('a3', 'model.scorer.3.A', (1, 768)),
        ('b3', 'model.scorer.3.B', (1, 1)),
    ]:
        spec = header[tensor]
        if spec['dtype'] != 'F32' or tuple(spec['shape']) != shape:
            raise ValueError('Original adapter schema mismatch')
        lo, hi = spec['data_offsets']
        arrays[key] = np.frombuffer(child[begin + lo:begin + hi], dtype='<f4').reshape(shape).astype(np.float64)
    binding = json.loads(raw['binding'])
    groups = binding['groups']
    if len(groups) != 6 or binding['unique_historical_samples'] != 3:
        raise ValueError('Historical group contract mismatch')
    with np.load(args.fresh, allow_pickle=False) as archive:
        for key, suffix in [('h1', 'h1'), ('marker_m', 'm'), ('captured_h3', 'h3'), ('captured_logits', 'logits')]:
            source = [archive[g['prefix'] + '_child_' + suffix] for g in groups]
            expected_shape = (1, 7) if key == 'captured_logits' else (1, 7, 768)
            if any(value.dtype != np.float32 or value.shape != expected_shape for value in source):
                raise ValueError('Captured tensor layout mismatch')
            arrays[key] = np.stack([value[0] for value in source]).astype(np.float64)
    with np.load(args.native_z, allow_pickle=False) as archive:
        arrays['native_z'] = np.stack([archive[g['prefix'] + '_child_z'][0] for g in groups]).astype(np.float64)
    h1 = arrays['h1']
    z = h1 @ arrays['base_w1'].T + arrays['base_b1']
    z[:, :, :4] += (h1 @ arrays['a1'].T) @ arrays['b1'].T
    arrays['z4'] = z[:, :, :4].copy()
    arrays['h3'] = gelu_exact(z)
    arrays['head'] = arrays['base_w3'] + (arrays['b3'] @ arrays['a3'])[0]
    arrays['bias'] = arrays['base_b3'][0]
    arrays['body_scale'] = np.linalg.norm(arrays['base_w1'][:4] + arrays['b1'] @ arrays['a1'])
    arrays['head_scale'] = np.linalg.norm(arrays['head'])
    slots = []
    for group in groups:
        if sorted(group['slot_to_semantic']) != list(range(7)) or not group['historical_TRAIN_selection_exposed']:
            raise ValueError('Target mapping or exposure contract mismatch')
        slots.append(group['slot_to_semantic'].index(group['target_semantic_class']))
    arrays['target_slots'] = np.asarray(slots, dtype=np.int64)
    targets = np.full((6, 7), .1 / 6, dtype=np.float64)
    targets[np.arange(6), arrays['target_slots']] = .9
    arrays['targets'] = np.log(targets)
    if any(not np.isfinite(value).all() for value in arrays.values()):
        raise ValueError('Nonfinite bound input')
    if arrays['body_scale'] <= 0 or arrays['head_scale'] <= 0 or arrays['b3'][0, 0] == 0:
        raise ValueError('Degenerate physical coordinate scale')
    args.private_output.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(args.private_output, **arrays)
    reference = arrays['h3'] @ arrays['head'] + arrays['bias']
    manifest = {
        'schema': 'hepta.laya_gelu.input_binding.v1',
        'created_utc': datetime.now(timezone.utc).isoformat(),
        'source_sha256': sha(Path(__file__).read_bytes()),
        'source_input_sha256': IDENTITIES,
        'private_artifact': {'filename': args.private_output.name,
                             'sha256': sha(args.private_output.read_bytes()),
                             'bytes': args.private_output.stat().st_size},
        'arrays': {key: {'shape': list(np.asarray(value).shape), 'dtype': str(np.asarray(value).dtype),
                         'sha256': sha(np.ascontiguousarray(value).tobytes())}
                   for key, value in arrays.items()},
        'groups': groups, 'unique_historical_samples': 3,
        'reference': 'F64 block graph from captured F32 H1, original base and LoRA parameters; exact-form GELU evaluated in F64.',
        'body_scale': float(arrays['body_scale']), 'head_scale': float(arrays['head_scale']),
        'baseline_native_comparison': {
            'z_max_abs_error': float(np.max(np.abs(z - arrays['native_z']))),
            'h3_max_abs_error': float(np.max(np.abs(arrays['h3'] - arrays['captured_h3']))),
            'logit_max_abs_error': float(np.max(np.abs(reference - arrays['captured_logits']))),
            'reference_argmax': np.argmax(reference, axis=1).tolist(),
            'native_argmax': np.argmax(arrays['captured_logits'], axis=1).tolist(),
        },
        'numpy': np.__version__, 'scipy': scipy.__version__,
        'optimization_steps': 0, 'new_model_or_encoder_forward': False,
        'existing_scorer_block_recomputed_in_float64': True,
        'native_float32_equivalence_claimed': False, 'generalization_evaluated': False,
        'inputs_unchanged': all(sha(getattr(args, name).read_bytes()) == expected for name, expected in IDENTITIES.items()),
    }
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    args.manifest.write_text(json.dumps(manifest, indent=2, allow_nan=False) + '\n')
    print(json.dumps({'manifest_sha256': sha(args.manifest.read_bytes()),
                      'private_artifact': manifest['private_artifact'],
                      'baseline_native_comparison': manifest['baseline_native_comparison']}))


if __name__ == '__main__':
    main()
