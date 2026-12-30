"""Eight saved-relation rejection cases; no perturbed model evaluations."""
from fractions import Fraction as F
import jvr_words as W


def inspect(saved, result, local, audit):
    f = {x['id']: x for x in result['forward']}
    r = {x['id']: x for x in result['reverse']}
    reset = r['reset_to_shared_continuation0']['child_seeds'][0]['seed']
    direct = next(x['seed'] for x in r['request0']['child_seeds'] if x['child'] == 'shared_continuation0')
    u0 = W.ratio(local['input']['u'][0])
    masses = tuple(W.ratio(x) for x in local['law']['p'])
    omitted = [W.rat(p * (F((i >> 3) & 1) - u0) / (u0 * (1 - u0))) for i, p in enumerate(masses)]
    duplicate = W.plus(W.unpack(result['gradient'][0]), W.scale(W.unpack(r['leaf0']['upstream']), F(1, 64)))
    definitions = [
        ('Q_AS_PROBABILITY_SEED', 'forward/shared_continuation0/g', f['shared_continuation0']['q']),
        ('OMIT_VALUE_PATH', 'reverse/leaf0/upstream', W.pack(W.point(F(0)))),
        ('DISCOUNT_RESET', 'reverse/reset_to_shared_continuation0/child_seed', W.pack(W.scale(W.unpack(reset), F(4, 5)))),
        ('OVERWRITE_SHARED_SEED', 'reverse/shared_continuation0/upstream', direct),
        ('USE_MU_AS_TOP_RISK_SEED', 'forward/fixed_mu_initial_risk/q', [W.pack(W.point(F(1, 2)))] * 2),
        ('OMIT_CORRELATION_DERIVATIVE', 'local/du/0', omitted),
        ('WRONG_MODAL_PERMUTATION', 'local/project_probability_bar', local['law_vjp']['law_probability_bar']),
        ('DUPLICATE_TOTAL_STATE_DERIVATIVE', 'gradient/0', W.pack(duplicate)),
    ]
    audit.check(type(saved) is dict and set(saved) == {'schema', 'semantics', 'cases'} and
                saved['schema'] == 'ndu.joint-validation.saved-mutations.v1' and
                saved['semantics'] == 'patch_saved_relation_not_new_model_or_training_run' and
                type(saved['cases']) is list and len(saved['cases']) == 8,
                'Complete eight original mutation descriptions')
    audit.equal(set(audit.targets) == {x[1] for x in definitions}, True, 'Every required positive relation is registered')
    outcomes = []
    for index, ((identity, target, replacement), row) in enumerate(zip(definitions, saved['cases'])):
        original = audit.targets[target]
        expected = {'id': identity, 'target': target, 'original': original['original'],
                    'replacement': replacement, 'actual_rejection_by_separate_reader': None}
        audit.equal(row, expected, 'Exact finite mutation construction ' + identity)
        W.equal_relation(row['original'], original['expected'], original['label'])
        audit.check(W.canonical(row['original']) != W.canonical(replacement), 'Nonvacuous mutation ' + identity)
        rejected, message = False, None
        try:
            # Same strict relation as the proven positive node/unique moment solution.
            W.equal_relation(replacement, original['expected'], original['label'])
        except W.RelationError as exc:
            rejected, message = True, str(exc)
        audit.check(rejected and message == original['label'], 'Expected saved relation rejects ' + identity)
        outcome = {'index': index, 'id': identity, 'target': target, 'rejected': rejected,
                   'positive_relation': original['label'], 'original': row['original'], 'replacement': replacement,
                   'new_model_call': False, 'new_training_call': False}
        outcomes.append(outcome)
    return {'schema': 'ndu.joint-validation.negative-checks.v1', 'passed': True,
            'negative_cases': 8, 'all_rejected': True, 'cases': outcomes,
            'scope': 'exact saved-relation corruption, not an observed failed training algorithm'}
