"""Read-only descriptive audit of two already exposed local F32 snapshots.

No model forward, training, evaluation rows, candidate generation, or selection.
Reports unscaled B@A products; does not validate full-model relative norm budgets.
"""
import hashlib
import json
from pathlib import Path
import struct
import numpy as np


PINS = {
    'latest_adapter.safetensors': '94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0',
    'parent_adapter.safetensors': '52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73',
}


def read(path):
    raw = path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == PINS[path.name]
    n, = struct.unpack('<Q', raw[:8])
    h = json.loads(raw[8:8+n])
    result = {}
    for name, meta in h.items():
        if name == '__metadata__':
            continue
        assert meta['dtype'] == 'F32'
        a, b = meta['data_offsets']
        x = np.frombuffer(raw[8+n+a:8+n+b], dtype='<f4').reshape(meta['shape'])
        assert np.isfinite(x).all()
        result[name] = x
    return result


def stats(x):
    y = np.asarray(x, dtype=np.float64)
    return {'shape': list(x.shape), 'scalars': int(x.size),
            'nonzero': int(np.count_nonzero(x)),
            'frobenius_f64': float(np.linalg.norm(y)),
            'maximum_absolute': float(np.max(np.abs(y)))}


def main():
    root = Path(__file__).resolve().parent
    latest, parent = [read(root/name) for name in PINS]
    out = {'schema': 'hepta.exposed-checkpoint.factor-geometry.v1',
           'source_sha256': PINS, 'model_forwards': 0, 'gradient_steps': 0,
           'new_candidates': 0, 'fresh_evaluation_rows': 0,
           'operation': 'unscaled_B_times_A_in_binary64',
           'full_model_relative_budget_verified': False,
           'quality_or_production_admission': False, 'layers': {}}
    for layer in ('model.scorer.1', 'model.scorer.3', 'model.act_head.2'):
        a, b = latest[layer+'.A'], latest[layer+'.B']
        product = b.astype(np.float64) @ a.astype(np.float64)
        row = {'latest_A': stats(a), 'latest_B': stats(b),
               'latest_unscaled_product': stats(product),
               'algebraic_rank_upper_bound': int(a.shape[0]),
               'singular_values_f64': np.linalg.svd(product, compute_uv=False).tolist()}
        if layer+'.A' in parent:
            pa, pb = parent[layer+'.A'], parent[layer+'.B']
            old = pb.astype(np.float64) @ pa.astype(np.float64)
            row['parent_unscaled_product'] = stats(old)
            row['unscaled_product_difference'] = stats(product-old)
            row['A_changed_f32_words'] = int(np.count_nonzero(a.view(np.uint32) != pa.view(np.uint32)))
            row['B_changed_f32_words'] = int(np.count_nonzero(b.view(np.uint32) != pb.view(np.uint32)))
        else:
            row['parent_file_contains_layer'] = False
            row['comparison'] = 'No fabricated ACT factors were inserted into the parent file.'
        out['layers'][layer] = row
    out['latest_factor_scalars'] = sum(int(x.size) for x in latest.values())
    out['parent_factor_scalars'] = sum(int(x.size) for x in parent.values())
    target = root/'CHECKPOINT_FACTOR_GEOMETRY.json'
    with target.open('x') as f:
        json.dump(out, f, indent=2, allow_nan=False)
        f.write('\n')
    print(json.dumps(out, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
