"""Source-binding, integer-domain and known-challenge counterexamples."""
import copy
from itertools import product

import integer_relation as integer


def execute(p, packets, batch, challenge, batch_digest, arms, invoke):
    checks = []
    for name in ['stale_exact_relabeled_current', 'single_entry_delta', 'legacy_rounded_float']:
        for arm in arms:
            result = invoke(arm, p, packets[name], batch['packets'][name])
            checks.append({'name': name, 'arm': arm, 'result': result,
                           'pass': not result['arithmetic_pass']})
    for arm in arms:
        try:
            invoke(arm, p, packets['self_chosen_old_input'], batch['packets']['self_chosen_old_input'])
            checks.append({'name': 'old_input_substitution', 'arm': arm, 'pass': False})
        except ValueError as error:
            checks.append({'name': 'old_input_substitution', 'arm': arm,
                           'refusal': str(error), 'pass': True})
    vectors = list(product(range(7), repeat=3))
    count = sum(v[0]-v[1] == 0 for v in vectors)
    checks.append({'name': 'integer_rank_one_exhaustive', 'vectors': len(vectors),
        'accepted': count, 'two_independent_numerator': count**2,
        'two_independent_denominator': len(vectors)**2, 'uses_modular_arithmetic': False,
        'pass': count == 49 and len(vectors) == 343})
    kernel = (1, 10, -7)
    known = ((1, 2, 3), (4, 1, 2))
    values = [sum(x*y for x, y in zip(kernel, v)) for v in known]
    checks.append({'name': 'integer_known_challenge_toy', 'error': kernel, 'vectors': known,
                   'exact_products': values, 'pass': values == [0, 0] and any(kernel)})
    honest = packets['honest_current_exact']
    altered, attack = integer.known_challenge_attack(p, honest, challenge)
    commitment_refusal = None
    try:
        integer.verify(p, altered, batch['packets']['honest_current_exact'], challenge, batch_digest)
    except ValueError as error:
        commitment_refusal = str(error)
    # Deliberately bypass the original commitment. This is NOT protocol success.
    a, g = integer.base.open_packet(p, altered, integer.base.digest(altered))
    bypass = integer.check_integer_products(p, a, g, challenge['vectors'])
    direct = integer.symmetric_recompute(p, altered, integer.base.digest(altered))
    attack.update({'original_commitment_refused': commitment_refusal is not None,
        'original_commitment_refusal': commitment_refusal,
        'commitment_gate_deliberately_bypassed_for_arithmetic_diagnostic': True,
        'arithmetic_without_commitment': bypass, 'exact_recomputation': direct,
        'protocol_acceptance': False,
        'pass': commitment_refusal is not None and bypass['arithmetic_pass']
                and not direct['arithmetic_pass'] and altered != honest})
    checks.append({'name': 'main_profile_known_challenge_attack', **attack})
    for name, coordinate in [('negative_coordinate', -1), ('coordinate_at_upper_bound', 1 << 32)]:
        bad = copy.deepcopy(challenge)
        bad['vectors'][0][0] = coordinate
        try:
            integer.verify(p, honest, batch['packets']['honest_current_exact'], bad, batch_digest)
            checks.append({'name': name, 'pass': False})
        except ValueError as error:
            checks.append({'name': name, 'refusal': str(error), 'pass': True})
    return {'checks': checks, 'all_pass': all(row['pass'] for row in checks)}, altered
