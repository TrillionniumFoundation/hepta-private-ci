"""Exact small counterexamples for the assumptions of the relation proof."""
import copy
from itertools import product

import numpy as np

import relation as rel


def run(p, honest, commitment, challenge, batch_digest):
    vectors = list(product(range(7), repeat=3))
    accepted = sum(sum(a*b for a, b in zip((1, 2, 3), v)) % 7 == 0 for v in vectors)
    known = ((1, 2, 3), (4, 1, 2))
    chosen_error = (1, 3, 0)
    known_pass = all(sum(a*b for a, b in zip(chosen_error, v)) % 7 == 0 for v in known)
    aggregate_pass = all((v[0] + (-v[0])) % 7 == 0 for v in vectors)
    individual_pass = sum(v[0] == 0 for v in vectors)
    crt_alias = all((-17 - 18) % q == 0 for q in (5, 7))
    q = (1 << 31)-1
    dot_input = np.full(4, q-1, dtype=np.int64)
    wrapped = int(np.dot(dot_input, dot_input))
    correct = sum(int(x)*int(x) for x in dot_input)
    arithmetic = [
        {'name': 'exhaustive_rank_one', 'challenges': len(vectors), 'acceptances': accepted,
         'two_independent_round_numerator': accepted**2,
         'two_independent_round_denominator': len(vectors)**2,
         'two_round_count_method': 'product of the complete independent one-round counts',
         'pass': len(vectors) == 343 and accepted == 49},
        {'name': 'postchallenge_error', 'vectors': known, 'chosen_nonzero_error': chosen_error,
         'both_false_checks_pass': known_pass, 'pass': known_pass and any(chosen_error)},
        {'name': 'opposite_client_errors', 'all_aggregate_checks_pass': aggregate_pass,
         'individual_acceptances': individual_pass,
         'pass': aggregate_pass and individual_pass == 49},
        {'name': 'crt_range_precondition_needed', 'actual': -17, 'claimed': 18, 'bound': 20,
         'product': 35, 'both_residues_equal': crt_alias, 'pass': crt_alias and 35 <= 2*20},
        {'name': 'int64_dot_overflow', 'exact_integer_dot': str(correct), 'wrapped_int64_dot': wrapped,
         'exact_mod_prime': correct % q, 'wrapped_mod_prime': wrapped % q,
         'pass': correct > (1 << 63)-1 and correct % q == 4 and wrapped % q != correct % q},
    ]
    changed = copy.deepcopy(honest)
    changed['G'][0][0] = str(int(changed['G'][0][0])+1)
    wrong_input = copy.deepcopy(honest)
    wrong_input['input_commitment'] = '0'*64
    out_of_range = copy.deepcopy(honest)
    out_of_range['A'][0][0] = str(p['bound']+1)
    noncanonical = copy.deepcopy(honest)
    noncanonical['A'][0][0] = '00'
    invalid_challenge = copy.deepcopy(challenge)
    invalid_challenge['vectors'][str(p['primes'][0])][0][0] = p['primes'][0]
    trials = [
        ('changed_after_commit', lambda: rel.open_packet(p, changed, commitment)),
        ('wrong_trusted_input', lambda: rel.open_packet(p, wrong_input, rel.digest(wrong_input))),
        ('range_refusal', lambda: rel.open_packet(p, out_of_range, rel.digest(out_of_range))),
        ('noncanonical_integer', lambda: rel.open_packet(p, noncanonical, rel.digest(noncanonical))),
        ('invalid_challenge', lambda: rel.verify(p, honest, commitment, invalid_challenge, batch_digest)),
        ('nan_input', lambda: rel.lift(np.array([[np.nan]], dtype=np.float64))),
        ('finer_dyadic_input', lambda: rel.lift(np.array([[2.**-81]], dtype=np.float64))),
        ('magnitude_input', lambda: rel.lift(np.array([[17.]], dtype=np.float64))),
    ]
    refusals = []
    for name, operation in trials:
        try:
            operation()
            refusals.append({'name': name, 'refused': False, 'pass': False})
        except ValueError as error:
            refusals.append({'name': name, 'refused': True, 'reason': str(error), 'pass': True})
    return {'arithmetic_assumption_controls': arithmetic, 'refusals': refusals,
            'all_pass': all(row['pass'] for row in arithmetic+refusals)}
