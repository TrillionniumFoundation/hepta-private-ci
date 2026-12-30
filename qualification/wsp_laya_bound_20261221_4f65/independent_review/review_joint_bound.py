"""Independent arithmetic review of already exposed PRICE32 evidence; no models."""
from pathlib import Path
from fractions import Fraction as F
from math import isqrt
import hashlib
import json
import struct
import time

ROOT = Path('/workspace/scratch/4f65de059a71/pocket4_audit')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def decode(raw, dtype='f'):
    return [F.from_float(x[0]) for x in struct.iter_unpack('<' + dtype, raw)]


def square_norm(xs):
    return sum((x*x for x in xs), F())


def ceil_sqrt(x):
    scale = 1 << 60
    k = isqrt((x.numerator * scale * scale) // x.denominator)
    if F(k, scale) ** 2 < x:
        k += 1
    q = F(k, scale)
    assert q*q >= x
    assert k == 0 or F(k-1, scale)**2 < x
    return q


def main():
    start = time.perf_counter()
    observed = json.loads((ROOT/'joint_scorer_necessary_bound.json').read_text())
    assert observed['script_sha256'] == sha((ROOT/'joint_scorer_necessary_bound.py').read_bytes())
    assert observed['method_sha256'] == sha((ROOT/'JOINT_SCORER_BOUND_METHOD_ZH.md').read_bytes())
    verified = 0
    for key, folder in [('readout', 'actual_laya'), ('upstream', 'scorer1_inputs')]:
        base = ROOT/folder
        raw_manifest = (base/'SOURCE_MANIFEST.json').read_bytes()
        assert observed['input_manifest_sha256'][key] == sha(raw_manifest)
        for item in json.loads(raw_manifest)['files']:
            raw = (base/item['name']).read_bytes()
            assert len(raw) == item['bytes'] and sha(raw) == item['sha256']
            verified += 1
    for key, name in [('model_py_sha256','model.py'), ('resident_model_py_sha256','resident_model.py'), ('common_py_sha256','common.py')]:
        assert observed['source_identity'][key] == sha((ROOT/'source_copies'/name).read_bytes())
    up, read = ROOT/'scorer1_inputs', ROOT/'actual_laya'
    budget = observed['nominal_budget']
    # Independent Fraction conversion of IEEE values, not the producer's common-integer norm routine.
    norms = {}
    for key, folder, filename, dtype in [
        ('parent_scorer1_norm2_exact',up,'parent-scorer.1-effective.bin','f'),
        ('parent_scorer3_merged_norm2_exact',up,'parent-scorer.3-effective.bin','f'),
        ('base_ACT2_norm2_exact',up,'base-act_head.2.weight.f16.bin','e')]:
        norms[key] = square_norm(decode((folder/filename).read_bytes(), dtype))
        assert norms[key] == F(budget[key])
    r1sq = norms['parent_scorer1_norm2_exact']/40000
    r3sq = norms['parent_scorer3_merged_norm2_exact']/40000
    gsq = sum(norms.values(), F())/160000
    assert r1sq == F(budget['r1_squared_exact'])
    assert r3sq == F(budget['r3_squared_exact'])
    assert gsq == F(budget['global_squared_exact'])
    r1, r3 = ceil_sqrt(r1sq), ceil_sqrt(r3sq)
    v0 = decode((read/'parent-scorer-3.base.weight.bin').read_bytes())
    a = decode((read/'parent-scorer-3.A.bin').read_bytes())
    b, = decode((read/'parent-scorer-3.B.bin').read_bytes())
    assert len(a) == len(v0) == 768
    v = [w + b*t for w,t in zip(v0,a)]
    V, full_v = ceil_sqrt(square_norm(v[:4])), ceil_sqrt(square_norm(v))
    assert square_norm(v[:4]) == F(observed['actual_parent_factor_diagnostics']['ideal_v_first4_norm2_exact'])
    features = json.loads((up/'FEATURES.json').read_text())['rows']
    labels = json.loads((read/'CPU_INPUTS.json').read_text())['targets']
    assert len(features) == len(labels) == len(observed['rows_detail']) == 32
    cells = []
    for k in range(256):
        a3, b3 = r3*k/256, r3*(k+1)/256
        if a3*a3 <= gsq:
            cells.append((b3, min(r1, ceil_sqrt(gsq-a3*a3))))
    assert cells
    wrong = excluded_global = excluded_layer = 0
    margins_global, margins_layer = [], []
    for i, item in enumerate(observed['rows_detail']):
        label, feat = labels[i], features[i]
        assert item['index'] == label['index'] == feat['index'] == i
        assert all(label[k] == feat[k] for k in ('training_row_id','price_input_id'))
        h = decode((read/f'row-{i:02d}-parent-scorer3-input.f32.bin').read_bytes())
        x = decode((up/f'row-{i:02d}-scorer1-input.f32.bin').read_bytes())
        z = decode((read/f'row-{i:02d}-parent-logits.f32.bin').read_bytes())
        assert len(h) == len(x) == 7*768 and len(z) == 7
        y = label['target_class']
        p = max(range(7), key=z.__getitem__)
        c = max((j for j in range(7) if j != y), key=z.__getitem__)
        assert (y,p,c) == (item['target'],item['raw_prediction'],item['competitor'])
        hy,hc = h[y*768:(y+1)*768],h[c*768:(c+1)*768]
        xy,xc = x[y*768:(y+1)*768],x[c*768:(c+1)*768]
        dh = [u-w for u,w in zip(hy,hc)]
        d2 = square_norm(dh)
        k2 = square_norm(xy)+square_norm(xc)+2*abs(sum((u*w for u,w in zip(xy,xc)),F()))
        m = sum((u*w for u,w in zip(v,dh)),F())
        assert (m,d2,k2) == tuple(F(item[k]) for k in ('saved_anchor_exact_margin','D_squared_exact','K_squared_exact'))
        D,K = ceil_sqrt(d2),ceil_sqrt(k2)
        layer = r3*D + F(5,4)*r1*K*(V+r3)
        joint = max(b3*D + F(5,4)*a1*K*(V+b3) for b3,a1 in cells)
        assert joint <= layer
        assert joint == F(item['global_coupled_gain_upper_exact'])
        assert m+joint == F(item['global_coupled_margin_upper_exact'])
        assert float(m+layer) == item['per_layer_margin_upper']
        if p != y:
            wrong += 1
            excluded_global += m+joint < 0
            excluded_layer += m+layer < 0
            margins_global.append(-(m+joint))
            margins_layer.append(-(m+layer))
            if m+joint < 0:
                assert -(m+joint)/(full_v+r3) == F(item['maximum_anchor_error_norm_sum_exact'])
    assert (wrong,excluded_global,excluded_layer) == (31,31,31)
    assert observed['new_model_calls'] == observed['new_candidates'] == observed['new_gradient_calls'] == observed['new_labels'] == 0
    result = {'status':'PASS_CONDITIONAL_BOUND_ARITHMETIC_AND_SCOPE_REVIEW',
              'reviewer':'/root/wsp_literature',
              'review_script_sha256':sha(Path(__file__).read_bytes()),
              'reviewed_script_sha256':observed['script_sha256'],
              'reviewed_method_sha256':observed['method_sha256'],
              'reviewed_result_sha256':sha((ROOT/'joint_scorer_necessary_bound.json').read_bytes()),
              'input_manifest_file_entries_verified':verified,
              'rows_checked':32,'wrong_rows':wrong,
              'conditionally_excluded_per_layer':excluded_layer,
              'conditionally_excluded_global':excluded_global,
              'minimum_negative_margin_per_layer':float(min(margins_layer)),
              'minimum_negative_margin_global':float(min(margins_global)),
              'new_model_calls':0,'new_candidates':0,'new_gradient_calls':0,
              'new_evaluation_labels':0,
              'scope':'Only the declared real effective-weight balls and captured old PRICE32 anchors. Zero anchor error is conditional; global ACT reference is source-derived. Actual rounded-merged admission and candidate arithmetic error are not certified.',
              'wall_seconds':time.perf_counter()-start}
    out = Path(__file__).with_suffix('.json')
    out.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps(result,sort_keys=True))


if __name__ == '__main__':
    main()
