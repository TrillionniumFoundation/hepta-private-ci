"""Exact bounds from an already independently verified hard-score table.

Reads saved scalar records and payload identities only. No generator, codec,
target, native operator, transcendental, gradient or optimizer is executed.
"""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / 'repo_audit_actor72_g_readonly_v1/full_readback_originals/HARD_OUTPUT_AND_EXACT_FEE_REVIEW.json'
EXPECTED = '32020f091e5384b7a62533f391acdab805e43e9b2d1cd53ecf1bda9ac8079cbf'


def q(x):
    assert set(x) == {'numerator', 'denominator'}
    r = F(int(x['numerator']), int(x['denominator']))
    assert str(r.numerator) == x['numerator'] and str(r.denominator) == x['denominator']
    return r


def encode(x):
    return {'numerator': str(x.numerator), 'denominator': str(x.denominator),
            'decimal_for_display_only': float(x)}


def main():
    raw = REPORT.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == EXPECTED
    saved = json.loads(raw)
    assert saved['passed'] is True
    assert len(saved['score_rows']) == 44 and len(saved['payloads']) == 176
    results = []
    for row in range(2):
        records = [x for x in saved['score_rows'] if x['row'] == row]
        static = [x for x in records if x['mode'] == 'static']
        dynamic = [x for x in records if x['mode'] == 'dynamic']
        assert len(static) == 1 and len(dynamic) == 21
        static = static[0]
        canonical_paths = {()} | {((a, s),) for a in (1, 2) for s in (-1, 1)} | {
            ((a, s), (b, t)) for a in (1, 2) for s in (-1, 1)
            for b in (1, 2) for t in (-1, 1)}
        assert {tuple(map(tuple, x['path'])) for x in dynamic} == canonical_paths
        qs = [q(x) for x in static['per_modality']]
        text = qs[0]
        assert text == (F(3, 5), F(9, 14))[row]
        assert text < min(qs[1:])
        for x in records:
            quality = [q(v) for v in x['per_modality']]
            assert all(0 <= a <= 1 for a in quality)
            assert q(x['gross_quality']) == sum(quality, F()) / 8 + min(quality) / 2
            tariff = x['full_tariff']
            assert q(tariff['setup_fee']) == F(1, 1024)
            assert q(tariff['copy_fee']) == q(static['full_tariff']['copy_fee'])
            units = 15 if x['mode'] == 'static' else 16 + 18 * len(x['path'])
            assert tariff['abstract_path_units'] == units
            assert q(tariff['operation_fee']) == units / F(2000)
            total = q(tariff['setup_fee']) + q(tariff['copy_fee']) + units / F(2000)
            assert q(tariff['external_total_fee']) == total
            assert q(x['external_net_reward']) == q(x['gross_quality']) - total
        assert all(q(x['per_modality'][0]) == text for x in dynamic)
        assert all(q(x['per_modality'][m]) <= qs[m] for x in dynamic for m in range(4))
        immediate = [x for x in dynamic if x['path'] == []][0]
        assert immediate['per_modality'] == static['per_modality']
        assert all(q(x['gross_quality']) < q(immediate['gross_quality']) for x in dynamic if x['path'])
        gross = q(static['gross_quality'])
        cap = (5 * text + 3) / 8
        gain = cap - gross
        continuation_fee = F(18, 2000)
        static_relative_one_step_fee = F(19, 2000)
        assert 0 < gain < continuation_fee < static_relative_one_step_fee
        necessary_text_gain = (static_relative_one_step_fee - gain) * F(8, 5)
        assert necessary_text_gain > 0
        best = max(q(x['external_net_reward']) for x in dynamic)
        assert best == q(immediate['external_net_reward'])
        assert best - q(static['external_net_reward']) == -F(1, 2000)
        payloads = [x for x in saved['payloads'] if x['row'] == row and x['mode'] == 'dynamic']
        assert len(payloads) == 84
        results.append({
            'row': row, 'context_id': 'original-bank-train-' + str(8 + row),
            'static_per_modality': [encode(x) for x in qs],
            'static_gross': encode(gross), 'fixed_text_perfect_other_modalities_cap': encode(cap),
            'maximum_gross_gain_without_text_improvement': encode(gain),
            'one_continuation_fee': encode(continuation_fee),
            'one_step_total_fee_relative_to_static': encode(static_relative_one_step_fee),
            'necessary_text_quality_increase_for_one_step_strict_external_net_gain': encode(necessary_text_gain),
            'text_quality_constant_on_all_21_paths': True,
            'nontext_quality_deltas': [{'minimum': encode(min(q(x['per_modality'][m]) - qs[m] for x in dynamic)),
                'maximum': encode(max(q(x['per_modality'][m]) - qs[m] for x in dynamic))} for m in range(1, 4)],
            'distinct_dynamic_payload_sha256_counts': [len({x['sha256'] for x in payloads if x['modality'] == m}) for m in range(4)],
            'best_dynamic_minus_static_exact_net': encode(-F(1, 2000)),
            'necessary_is_not_sufficient': True,
        })
    result = {'schema': 'ndu.retained-hard-modal-bottleneck.v1', 'passed': True,
        'input': {'bytes': len(raw), 'sha256': EXPECTED}, 'rows': results,
        'quality_formula': 'sum(q_m)/8 + min(q_m)/2',
        'upper_bound_for_fixed_text_t': '(5*t+3)/8 for every q_m in [0,1]',
        'new_scientific_model_target_codec_native_gradient_calls': 0,
        'scope': 'Exact arithmetic on two retained training inputs. Same tariff, one continuation. Necessary hard-quality target, not a sufficient NDU improvement or generalization claim.',
        'text_metric': 'The original codec score uses normalized Levenshtein distance; a changed byte is not automatically a one-unit distance improvement.',
        'runtime_cost': 'Declared abstract units; hardware tariff not calibrated.'}
    out = Path(__file__).with_name('EXACT_MODAL_BOTTLENECK.json')
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + '\n')
    print(json.dumps({'passed': True, 'rows': [{k: x[k] for k in ('row',
        'maximum_gross_gain_without_text_improvement',
        'necessary_text_quality_increase_for_one_step_strict_external_net_gain')} for x in results]}))


if __name__ == '__main__':
    main()
