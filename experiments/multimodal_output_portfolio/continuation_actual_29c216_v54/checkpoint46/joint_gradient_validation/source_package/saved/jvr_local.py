"""Sixteen-atom derivative audit by an invertible centered-moment basis."""
from fractions import Fraction as F
import jvr_words as W

PAIRS = ((0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3))


def multiply(values):
    out = F(1)
    for value in values:
        out *= value
    return out


def softmax(p, seeds, temperature):
    mean = W.total(W.scale(g, w) for w, g in zip(p, seeds))
    return tuple(W.scale(W.minus(g, mean), w / temperature) for w, g in zip(p, seeds))


def inspect(spec, result, audit):
    audit.check(type(result) is dict and set(result) == {'schema', 'input', 'law', 'law_vjp',
                'exposure_vjp', 'law_softmax_seed', 'actor_softmax_seed', 'q_not_g_counterexample'},
                'All bounded local-interface outputs')
    audit.equal(result['schema'], 'ndu.joint-validation.local-interfaces.v1', 'Local output schema')
    audit.equal(result['input'], spec, 'Complete fixed local input source')
    u = tuple(W.ratio(x) for x in spec['u'])
    audit.check(u == (F(1, 4), F(3, 8), F(1, 2), F(5, 8)), 'Fixed four actual local-law inputs')
    coeff = (F(-1, 2),) + (F(-1, 16),) * 5
    law = result['law']
    audit.check(type(law) is dict and set(law) == {'p', 'du_law_order', 'dc_diagnostic_only',
                'coefficients_trainable', 'law_order', 'law_to_project'}, 'Complete original local-law return')
    audit.equal([law['coefficients_trainable'], law['law_order'], law['law_to_project']],
                [False, ['T', 'A', 'I', 'V'], [0, 2, 1, 3]], 'Fixed coefficient and project order contract')
    p = tuple(W.ratio(x) for x in law['p'])
    du = tuple(tuple(W.ratio(x) for x in row) for row in law['du_law_order'])
    dc = tuple(tuple(W.ratio(x) for x in row) for row in law['dc_diagnostic_only'])
    audit.check(len(p) == 16 and len(du) == 4 and len(dc) == 6 and
                all(len(row) == 16 for row in du + dc) and min(p) > 0,
                'Full positive sixteen-atom table and all derivative columns')
    bits = [tuple((i >> (3 - j)) & 1 for j in range(4)) for i in range(16)]
    z = [tuple(F(b) - x for b, x in zip(row, u)) for row in bits]
    subsets = [tuple(j for j in range(4) if mask & (1 << j)) for mask in range(16)]
    moments = {}
    for s in subsets:
        if not s:
            moments[s] = F(1)
        elif len(s) == 2:
            index = PAIRS.index(s)
            moments[s] = coeff[index] * multiply(u[j] * (1 - u[j]) for j in s)
        else:
            moments[s] = F(0)
        basis = [multiply(row[j] for j in s) for row in z]
        audit.check(sum((w * b for w, b in zip(p, basis)), F(0)) == moments[s],
                    'Unique mass centered moment ' + str(s))
        for j in range(4):
            dmoment = (coeff[PAIRS.index(s)] * (1 - 2 * u[j]) *
                       multiply(u[k] * (1 - u[k]) for k in s if k != j)) if len(s) == 2 and j in s else F(0)
            # Basis also changes with u; this term must not be omitted.
            target = dmoment + (moments[tuple(k for k in s if k != j)] if j in s else F(0))
            audit.check(sum((w * b for w, b in zip(du[j], basis)), F(0)) == target,
                        'Unique derivative moment ' + str(j) + '/' + str(s))
        for j, pair in enumerate(PAIRS):
            target = multiply(u[k] * (1 - u[k]) for k in pair) if s == pair else F(0)
            audit.check(sum((w * b for w, b in zip(dc[j], basis)), F(0)) == target,
                        'Diagnostic coefficient moment ' + str(j) + '/' + str(s))
    audit.check(sum(p) == 1 and all(sum(row) == 0 for row in du + dc), 'Mass/tangent constraints, not sufficient alone')
    # Registry expected value comes from the complete invertible 16-moment check above.
    audit.equal(law['du_law_order'][0], [W.rat(x) for x in du[0]],
                'All first probability derivative moments passed', target='local/du/0')
    seeds = tuple(W.point(F(i, 16)) for i in range(16))
    audit.equal([spec['probability_seed_numerators'], spec['probability_seed_denominator']],
                [list(range(16)), 16], 'Fixed linear atom-index cotangent')
    bars = tuple(W.total(W.scale(g, a) for g, a in zip(seeds, col)) for col in du)
    project = (bars[0], bars[2], bars[1], bars[3])
    expected_vjp = {'law_probability_bar': [W.pack(x) for x in bars],
                    'project_probability_bar': [W.pack(x) for x in project],
                    'coefficient_owner_mutated': False, 'actual_kernel_vjp_called': False}
    audit.equal(result['law_vjp'], expected_vjp, 'Complete four-law VJP contractions and modal permutation')
    audit.equal(result['law_vjp']['project_probability_bar'], [W.pack(x) for x in project],
                'A/I physical slot permutation', target='local/project_probability_bar')
    audit.check(bars == tuple(W.point(F(x, 16)) for x in (8, 4, 2, 1)),
                'Independent preserved-marginal derivative witness distinguishes A and I')
    alpha = tuple(W.ratio(x) for x in spec['alpha'])
    drives = tuple(tuple(W.ratio(x) for x in row) for row in spec['drives'])
    held_seed = tuple(W.point(W.ratio(x)) for x in spec['held_seed'])
    audit.check(alpha == (F(1, 4),) * 4 and len(drives) == 4 and all(len(d) == 5 for d in drives)
                and len(held_seed) == 5, 'Bounded simultaneous exposure fixture')
    held = tuple(sum((a * d[j] for a, d in zip(alpha, drives)), F(0)) for j in range(5))
    drive_bar = tuple(tuple(W.scale(g, a) for g in held_seed) for a in alpha)
    share_bar = tuple(W.total(W.scale(g, x) for g, x in zip(held_seed, d)) for d in drives)
    expected_exposure = {'held_real': [W.rat(x) for x in held],
        'drive_bar': [[W.pack(x) for x in row] for row in drive_bar],
        'share_bar': [W.pack(x) for x in share_bar],
        'actual_RN64_left_fold_reproduced': False, 'physical_pullback_qualified': False}
    audit.equal(result['exposure_vjp'], expected_exposure, 'Full real exposure adjoint, no machine-rounding claim')
    law_seed = softmax(p, seeds, W.ratio(spec['law_softmax_temperature']))
    actor_seed = softmax(alpha, share_bar, W.ratio(spec['actor_softmax_temperature']))
    audit.equal(result['law_softmax_seed'], [W.pack(x) for x in law_seed], 'Probability-logit derivative with normalized g')
    audit.equal(result['actor_softmax_seed'], [W.pack(x) for x in actor_seed], 'Exposure-actor logit derivative')
    audit.check(W.total(law_seed) == W.point(F(0)) and W.total(actor_seed) == W.point(F(0)),
                'Both softmax cotangents annihilate constant logits')
    root = W.unpack(spec['counterexample_sqrt2_enclosure'])
    audit.check(root == (F(7, 5), F(3, 2)) and root[0] ** 2 < 2 < root[1] ** 2,
                'Hand-specified strict sqrt-two rational enclosure; no new root search')
    wrong = W.scale(W.quotient(W.point(F(1)), root), F(-1, 4))
    wrong_logit = W.scale(W.quotient(W.point(F(1)), root), F(-1, 16))
    counter = {'p': [['1', '2'], ['1', '2']], 'v': [['0', '1'], ['1', '1']],
        'h': ['1', '4'], 'beta': ['1', '2'], 'sqrt2': W.pack(root),
        'direction': [['-1', '1'], ['1', '1']], 'correct_probability_direction': ['1', '1'],
        'wrong_q_direction': W.pack(wrong), 'correct_second_logit': ['1', '4'],
        'wrong_q_second_logit': W.pack(wrong_logit), 'strict_wrong_sign': True}
    audit.equal(result['q_not_g_counterexample'], counter, 'Same-box q-versus-g sign counterexample')
    audit.check(wrong[1] < 0 and wrong_logit[1] < 0, 'Counterexample has genuinely opposite strict signs')
    return {'centered_moment_relations': 16 * 11, 'law_atoms': 16, 'probability_columns': 4,
            'coefficient_diagnostic_columns': 6, 'softmax_interfaces': 2, 'exposure_width': 5,
            'q_is_not_probability_derivative': True}
