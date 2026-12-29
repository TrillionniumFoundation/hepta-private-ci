"""Check the actual rational hypotheses of the uniform recursive upper bound."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json

B = Path(__file__).resolve().parent
R = B.parent
I = R / 'repo_audit_actor72_g_readonly_v1/actual_originals'
PINS = {'SAVED_PAYOFF_WORDS.json': '5b4bdbf75125c53177e116f3e1a9ce8be07bd42d63b43354ced9ad970a77506b',
        'READBACK_RESULT.json': '2d305a7fb6673d13d0a72a63030c59bec800d41020fd881083d6a1a221f403cd'}
PATHS = {()} | {((a, s),) for a in (1, 2) for s in (-1, 1)} | {
    ((a, s), (b, t)) for a in (1, 2) for s in (-1, 1)
    for b in (1, 2) for t in (-1, 1)}


def rational(obj):
    assert set(obj) == {'numerator', 'denominator'}
    return F(int(obj['numerator']), int(obj['denominator']))


def main():
    data = {}
    for name, sha in PINS.items():
        raw = (I / name).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == sha
        data[name] = json.loads(raw)
    readback = data['READBACK_RESULT.json']
    assert readback['passed'] and readback['saved_returns_verified']
    assert readback['original_G_status'] == 'FAILED'
    assert readback['original_G_normal_exit_code'] == 1
    assert readback['actual_returned_calls'] == readback['recorded_return_calls'] == readback['durable_return_calls'] == 1342
    assert readback['checks_passed'] == 19343
    tool = json.loads((R / 'root_actor72_actual_g1/independent_root_readback/STATUS_TOOL.original.json').read_text())
    normal = tool.get('structuredContent') or json.loads(''.join(x['text'] for x in tool['content'] if x['type'] == 'text'))
    assert normal['job_id'] == readback['audit_normal_job_id'] == '1a2b574323e-d253-38b30'
    assert normal['state'] == 'succeeded' and normal['exit_code'] == 0
    assert normal['output_complete'] and normal['output_durable'] and normal['terminal_publication_confirmed']
    outrows = []
    for row in data['SAVED_PAYOFF_WORDS.json']['rows']:
        terminal = {tuple(map(tuple, item['path'])): rational(item['external_net_reward']) for item in row['terminals']}
        assert len(row['terminals']) == len(terminal) == 21 and set(terminal) == PATHS
        assert min(terminal.values()) > 0
        static = rational(row['static_external_net_reward'])
        maximum = max(terminal.values())
        winners = [p for p, v in terminal.items() if v == maximum]
        gap = static - maximum
        assert winners == [()] and gap == F(1, 2000)
        extra = rational(row['extra_root_fee_exact'])
        assert extra >= 0
        outrows.append({'context_id': row['context_id'], 'minimum_net': str(min(terminal.values())),
                        'maximum_net': str(maximum), 'static_net': str(static),
                        'best_path': [], 'strict_uniform_gap': str(gap),
                        'extra_root_fee_exact_common_to_both': str(extra),
                        'checked_terminal_paths': 21})
    assert len(outrows) == 2
    result = {'schema': 'ndu.actual-hard.uniform-recursive-dominance.v1', 'passed': True,
              'source_identities': PINS, 'independent_normal': normal['job_id'],
              'rows': outrows, 'recursive_dynamic_minus_static_upper': '-1/2000',
              'policy_class': 'Any normalized per-context, per-history routing on the retained finite tree.',
              'driver_class': 'Exact real (1+rho)*v+kappa*v^3=m-A*tanh(z)^2, rho,kappa,A>=0, normalized nonnegative regression mean.',
              'fee_law': 'Original rational path tariffs; same extra root fee on both alternatives.',
              'proof': 'UNIFORM_RECURSIVE_DOMINANCE_ZH.md',
              'actual_native_C0_or_gradient_calls': 0, 'new_generation_target_or_score_calls': 0,
              'floating_instruction_error_bound_established': False,
              'unseen_population_or_foundation_gain_claimed': False,
              'original_G_relabelled_success': False}
    target = B / 'ACTUAL_UNIFORM_RECURSIVE_DOMINANCE.json'
    with target.open('x') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2, sort_keys=True); stream.write('\n')
    print(json.dumps({'passed': True, 'gap': '-1/2000', 'rows': 2,
                      'path': str(target), 'bytes': target.stat().st_size,
                      'sha256': hashlib.sha256(target.read_bytes()).hexdigest()}))


if __name__ == '__main__':
    main()
