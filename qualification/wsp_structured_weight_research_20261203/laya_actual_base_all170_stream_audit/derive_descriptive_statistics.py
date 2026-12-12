"""Post hoc exact summaries of saved scan moments; no new weight read or model evaluation."""
from pathlib import Path
from fractions import Fraction
from decimal import Decimal, localcontext
from collections import defaultdict
import hashlib
import json
import resource
import time


def dyadic(x):
    n, e = int(x['coefficient_hex'], 16), x['exponent2']
    return Fraction(n << e, 1) if e >= 0 else Fraction(n, 1 << -e)


def exact(x):
    return {'numerator_hex': format(x.numerator, 'x'), 'denominator_hex': format(x.denominator, 'x')}


def display(x, sqrt=False):
    with localcontext() as c:
        c.prec = 25
        value = Decimal(x.numerator) / Decimal(x.denominator)
        return str(value.sqrt() if sqrt else value)


def main():
    start = time.monotonic()
    root = Path(__file__).resolve().parent
    inputs = [('actual_v1/RESULT.json', '691d4ef3818aa202918d5e83db43ee624b9d86e7d6336c4bf645930cb466f506'),
              ('actual_v1/ACT_FIRST_LAYER_GROUPS.json', '70b3eda9dddf083f94c3cbe33e9788b7c6067b695d44308e0cf39ef52e9a5cac')]
    objects = []
    for name, digest in inputs:
        raw = (root / name).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == digest
        objects.append(json.loads(raw))
    result, groups = objects
    tensors = result['all_tensor_statistics']
    categories = defaultdict(lambda: {'parameters': 0, 'tensors': 0})
    summaries = []
    all_zero = []
    for item in tensors:
        name, s = item['tensor'], item['statistics']
        category = ('encoder_token_embeddings' if 'tok_embeddings' in name else
                    'encoder_blocks_and_norms' if name.startswith('encoder.') else
                    'pair_head' if name.startswith('head.') else
                    'ACT_head' if name.startswith('act_head.') else
                    'scorer' if name.startswith('scorer.') else 'other')
        categories[category]['parameters'] += s['count']
        categories[category]['tensors'] += 1
        assert s['finite_count'] == s['count']
        norm2 = dyadic(s['finite_squared_sum'])
        mean = dyadic(s['finite_signed_sum']) / s['count']
        summaries.append({'tensor': name, 'shape': item['shape'], 'count': s['count'],
                          'minimum': display(dyadic(s['finite_minimum'])),
                          'maximum': display(dyadic(s['finite_maximum'])),
                          'mean': display(mean), 'RMS': display(norm2 / s['count'], sqrt=True),
                          'squared_norm': exact(norm2), 'squared_norm_descriptive': display(norm2)})
        if norm2 == 0:
            all_zero.append(name)
    total_pooled = Fraction(0)
    total_confidence = Fraction(0)
    row_summaries = []
    for r in groups['rows']:
        pooled = dyadic(r['pooled_768']['finite_squared_sum'])
        confidence = dyadic(r['confidence_4']['finite_squared_sum'])
        total_pooled += pooled
        total_confidence += confidence
        assert r['pooled_768']['count'] == 768 and r['confidence_4']['count'] == 4
        row_summaries.append({'row': r['row'], 'pooled_squared_norm': exact(pooled),
                              'confidence_squared_norm': exact(confidence),
                              'confidence_norm_fraction': exact(confidence / (pooled + confidence)),
                              'confidence_norm_fraction_descriptive': display(confidence / (pooled + confidence)),
                              'confidence_vs_pooled_per_parameter_RMS_ratio': display(192 * confidence / pooled, sqrt=True)})
    act = next(t for t in tensors if t['tensor'] == 'act_head.0.weight')
    assert total_pooled + total_confidence == dyadic(act['statistics']['finite_squared_sum'])
    assert sum(x['parameters'] for x in categories.values()) == result['total_parameters']
    assert sum(x['tensors'] for x in categories.values()) == 170
    usage = resource.getrusage(resource.RUSAGE_SELF)
    out = {'schema': 'hepta.laya.actual-base.posthoc-exact-summary.v1',
           'status': 'DESCRIPTIVE_ONLY_NOT_QUALITY_OR_DEFECT_CERTIFICATE',
           'inputs': [{'path': n, 'sha256': h} for n, h in inputs],
           'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
           'category_counts': dict(categories), 'tensor_summaries': summaries,
           'all_zero_tensors': all_zero,
           'nan_count': sum(t['statistics']['nan_count'] for t in tensors),
           'infinity_count': sum(t['statistics']['positive_infinity_count'] + t['statistics']['negative_infinity_count'] for t in tensors),
           'signed_zero_count': sum(t['statistics']['positive_zero_count'] + t['statistics']['negative_zero_count'] for t in tensors),
           'F16_subnormal_nonzero_count': sum(t['statistics']['subnormal_nonzero_count'] for t in tensors if t['dtype'] == 'F16'),
           'temperature_original_words': next(t['original_word_hex'] for t in tensors if t['tensor'] == 'temperature'),
           'ACT_first_layer': {'pooled_squared_norm': exact(total_pooled),
                              'confidence_squared_norm': exact(total_confidence),
                              'confidence_norm_fraction': exact(total_confidence / (total_pooled + total_confidence)),
                              'confidence_norm_fraction_descriptive': display(total_confidence / (total_pooled + total_confidence)),
                              'confidence_vs_pooled_per_parameter_RMS_ratio': display(192 * total_confidence / total_pooled, sqrt=True),
                              'all256_group_sums_match_original_tensor_exactly': True, 'rows': row_summaries},
           'cost': {'self_CPU_through_snapshot': usage.ru_utime + usage.ru_stime,
                    'main_wall_through_snapshot': time.monotonic() - start,
                    'scope': 'Post hoc saved-moment aggregation only. Final result serialization/fsync/stdout tail excluded.'},
           'limitations': ['Norms compare parameters, not activation-weighted contributions, calibration, class discrimination or economic utility.',
                           'A nonzero subnormal count is descriptive; no assumption that the deployed backend flushes it.',
                           'Original base identity differs from the current six-tensor adapter, whose complete earlier audit remains separate.',
                           'Observed finite weights and a matching hash do not prove that a trained function has no defect.']}
    raw = (json.dumps(out, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    with (root / 'DESCRIPTIVE_SUMMARY.json').open('xb') as f:
        f.write(raw)
    print(json.dumps({'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
                      'category_counts': out['category_counts'],
                      'ACT': {k: v for k, v in out['ACT_first_layer'].items() if k != 'rows'},
                      'cost': out['cost']}))


if __name__ == '__main__':
    main()
