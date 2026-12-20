"""Recover an already-computed plan from immutable saved JSON; no science."""
import hashlib
import json
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
PINS = {
    'catalog': ('COLUMN_CATALOG.json', 53047, '968c7c10bea2f5a0d9b2b5543ef8f79a190901a207130b8c1de603cbec8a43c5'),
    'certificates': ('CERTIFICATES.json', 240329, '3e70300ccdb1ea35875276f62fbe77eb562f51b120af4a4e63f523c1aa466219'),
    'audit': ('AUDIT.json', 53914, 'b95427bff1628f441cca8f0d1a8f460f153831faadc5f28a628922cb5c71a5b0'),
    'translation': ('CE_TRANSLATION.json', 2885, '11cc0afdaf3f3610d5cf476b9f9520b39b22f44cfcd21ce8ce162c2d2f816e9e'),
    'old': ('BASELINE_INTERVAL.json', 1400, '3169ae2efc665aa76467292fe8291ed5e1195bceb935cfdf9d11cc0920555bd1'),
}
CHECKS = []


def check(name, condition):
    CHECKS.append({'name': name, 'passed': bool(condition)})
    if not condition:
        raise ValueError(name)


def f(x):
    return F(int(x[0]), int(x[1]))


def rat(x):
    return [str(x.numerator), str(x.denominator)]


def decimal(x, places=24):
    scale = 10**places
    a = x.numerator * scale
    lo, hi = a // x.denominator, -((-a) // x.denominator)
    def fmt(n):
        return ('-' if n < 0 else '') + str(abs(n) // scale) + '.' + str(abs(n) % scale).zfill(places)
    return [fmt(lo), fmt(hi)]


def encoded(obj):
    return (json.dumps(obj, sort_keys=True, indent=2) + '\n').encode()


def main():
    data = {}
    for role, (name, size, sha) in PINS.items():
        raw = (HERE / 'inputs' / name).read_bytes()
        check('input:' + role, len(raw) == size and hashlib.sha256(raw).hexdigest() == sha)
        data[role] = json.loads(raw)
    cats = {(r['domain'], r['context']): {c['id']: c for c in r['columns']} for r in data['catalog']['roots']}
    certs = {(r['domain'], r['context']): r for r in data['certificates']['complete_roots_only']}
    audits = sorted(data['audit']['roots'], key=lambda r: (r['domain'], r['context_for_audit_only']))
    K, roots, deltas = 1 << 64, [], []
    for a in audits:
        identity = a['domain'], a['context_for_audit_only']
        cat, cert = cats[identity], certs[identity]
        members = [cat[m['column_id']] for m in a['members']]
        A, B = members[0], members[1] if len(members) == 2 else None
        p = f(a['members'][0]['weight'])
        threshold = -((-K * p.numerator) // p.denominator) if B else K
        p64 = F(threshold, K)
        kappa = [f(x) for x in cert['original_kappa']]
        quality_A = [f(x) for x in A['quality']]
        quality = [p64 * quality_A[m] + (1-p64) * f(B['quality'][m]) for m in range(4)] if B else quality_A
        cost_success = [p64*f(A[k]) + (1-p64)*f(B[k]) for k in ('cost', 'upper_cost')] if B else [f(A[k]) for k in ('cost', 'upper_cost')]
        cost_error = [f(A[k]) for k in ('cost', 'upper_cost')]
        slope = f(A['upper_cost']) - f(B['cost']) if B else F(0)
        worst_delta, success_delta = (1-p)*slope, (p64-p)*slope
        for m in range(4):
            check('floor:' + str((identity, m)), quality[m] >= kappa[m] and quality_A[m] >= kappa[m])
        # Frozen b380a46 matrix_rows 273-278 and price 587: first local
        # rows are minimum-mass rows. A positive root row plus count>1
        # proves the same baseline-off-face flag without regenerating FACES.
        witness = any(f(cert['pricing']['local_dual'][i]) > 0 and cat['baseline']['counts'][0][i] > 1 for i in range(5))
        check('baseline_off_local_face:' + str(identity), witness)
        roots.append({
            'domain': identity[0], 'context_for_audit_only': identity[1], 'root_public_key': a['root_public_key'],
            'column_A': A['id'], 'column_B': B['id'] if B else None, 'draw_seed_word': B is not None,
            'threshold_unsigned_decimal': str(threshold) if B else None,
            'threshold_hi_u32': threshold >> 32 if B else None,
            'threshold_lo_u32': threshold & ((1 << 32)-1) if B else None,
            'signed_biased_order_threshold_i64': str(threshold-(1 << 63)) if threshold < K else None,
            'probability_A_on_success': rat(p64), 'probability_A_on_error': ['1', '1'],
            'original_rows': [{'modality': m, 'original_kappa': rat(kappa[m]), 'U64_success_mean': rat(quality[m]),
                               'reported_error_mean': rat(quality_A[m]), 'all_error_probabilities_safe': True} for m in range(4)],
            'cost_on_success': [rat(x) for x in cost_success], 'cost_on_error': [rat(x) for x in cost_error],
            'worst_true_cost_increase_vs_saved_mixture': rat(worst_delta),
            'baseline_on_positive_local_dual_face': False,
        })
        deltas.append((identity[0], success_delta, worst_delta))
    old = data['old']['ce_interval']['upper']
    old_hi = F(int(old['numerator']), int(old['denominator']))
    bounds = {}
    for domain in sorted({r['domain'] for r in roots}):
        translated = data['translation']['domains'][domain]
        L, ce_lo = f(translated['cost_interval'][0]), f(translated['CE_interval'][0])
        out = {}
        for label, index in [('successful_uniform_word', 1), ('arbitrary_preaction_reported_errors', 2)]:
            delta = sum((r[index] for r in deltas if r[0] == domain), F(0)) / 8
            loss = delta / L
            gain = ce_lo-loss-old_hi
            direct, requantized = gain-F(1,1 << 32), gain-F(1,1 << 31)
            check('positive_fee:' + domain + ':' + label, requantized > 0)
            out[label] = {
                'true_cost_increase_bound': rat(delta), 'CE_loss_bound_delta_over_L': rat(loss),
                'CE_loss_bound_decimal': decimal(loss), 'new_CE_lower': rat(ce_lo-loss),
                'gain_lower_vs_saved_old_upper': rat(gain), 'gain_lower_decimal': decimal(gain),
                'strict_additional_fee_ceiling_after_Q32': rat(direct),
                'strict_additional_fee_ceiling_with_requantization': rat(requantized),
                'fee_ceiling_decimal_requantized': decimal(requantized),
            }
        bounds[domain] = out
    plan = {
        'schema': 'hepta.p50.u64-safe-column.proposed.v1', 'status': 'PROPOSED_NOT_EXECUTED',
        'root_prior': ['1','8'], 'fixed_seed_word_bits': 64, 'root_rows': roots,
        'net_bounds_from_existing_CE_translation': bounds, 'new_exp_log_LP_DP_model_sampling_calls': 0,
        'random_source': 'Conditional on each admitted public root, a successful word is exactly uniform; conditional on the entire pre-action outcome (success/error and word), every later action-conditional physical chance kernel remains the original kernel. Reported pre-action error selects complete column A. Error rates may depend on the public root; biased success and future-chance leakage are not covered.',
        'deployment_cost': None, 'general_g_claim': False, 'shared_NN_realization_claim': False,
    }
    raw = encoded(plan)
    expected = '51b421d2faa13455fddb1e6db401ec2ffd09c2dfe0ddad343a12696509af2d14'
    check('original_bytes_exact', len(raw) == 63763)
    check('original_sha_exact', hashlib.sha256(raw).hexdigest() == expected)
    for role, (name, size, sha) in PINS.items():
        reread = (HERE / 'inputs' / name).read_bytes()
        check('input_unchanged:' + role, len(reread) == size and hashlib.sha256(reread).hexdigest() == sha)
    with (HERE / 'U64_PLAN_RECONSTRUCTED.json').open('xb') as stream:
        stream.write(raw)
    receipt = {
        'schema': 'hepta.p50.u64-plan-recovery.v1', 'status': 'BYTE_IDENTICAL_SAVED_DATA_RECONSTRUCTION',
        'original_size': 63763, 'original_sha256': expected, 'reconstructed_size': len(raw),
        'reconstructed_sha256': hashlib.sha256(raw).hexdigest(), 'checks': CHECKS,
        'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'no_old_reader_or_scientific_source_imported': True,
        'LP_DP_exp_log_model_codec_sampling_calls': 0, 'controller_executed': False,
        'note': 'Exact restoration of a completed pre-offline JSON, not a new scientific experiment. Baseline-off-local-face flags use the first positive root minimum row of the same saved dual.'
    }
    with (HERE / 'RECOVERY_RECEIPT.json').open('xb') as stream:
        stream.write(encoded(receipt))
    print(json.dumps({'status': receipt['status'], 'bytes': len(raw), 'sha256': expected, 'checks': len(CHECKS)}))


if __name__ == '__main__':
    main()
