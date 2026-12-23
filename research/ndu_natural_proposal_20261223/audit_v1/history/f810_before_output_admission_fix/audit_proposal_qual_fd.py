"""Rebuild exact directions/parameter words and recompute retained FD arithmetic."""
import hashlib
import math
import struct

from audit_bundle import need
from audit_state import f64_record
from audit_proposal_numeric import EPS64, HEADS, f64_word, same, sha


def direction(number):
    width, total = 263168, 279616
    if number < 4:
        index = (0, 4111, 263233, 263424)[number]
        vector = tuple(1.0 if i == index else 0.0 for i in range(total))
        recipe = dict(kind='coordinate', flat_index=index)
    else:
        k = number-4
        count = width if k < 2 else total-width if k == 2 else total
        normalizer = math.sqrt(count)
        vector = tuple((1.0 if ((i*(2*k+1)+k) % 17) < 8 else -1.0)/normalizer
                       if (i < width if k < 2 else i >= width if k == 2 else True) else 0.0
                       for i in range(total))
        recipe = dict(kind='periodic_sign', support='weight' if k < 2 else 'bias' if k == 2 else 'both',
            multiplier=2*k+1, offset=k, modulus=17, positive_residues=list(range(8)),
            normalization_f64_bits=f64_word(normalizer))
    raw = b''.join(struct.pack('<d', value) for value in vector)
    return vector, recipe, sha(raw)


def finite_differences(bundle, result, arrays, initial):
    need(type(result['finite_differences']) is list and len(result['finite_differences']) == 8,
         'Every fixed direction retained')
    raw = b''.join(initial['parts'][name] for name, _ in HEADS)
    parameters = tuple(item[0] for item in struct.iter_unpack('<f', raw))
    gradient = arrays['gradient64'][1]
    checked = []
    for number in range(8):
        vector, recipe, direction_sha = direction(number)
        products = tuple(g*d for g, d in zip(gradient, vector))
        independent = math.fsum(products)
        dot_allowance = 8*EPS64*len(products)*math.fsum(abs(value) for value in products)
        row = bundle.json('qualification/fd_%02d.json' % number, 16384)
        same(row, result['finite_differences'][number], 'Every original FD summary retained')
        required = {'direction', 'recipe', 'direction_f64_sha256', 'autograd_dot_f64_bits',
            'central_h_f64_bits', 'central_h2_f64_bits', 'richardson_f64_bits',
            'absolute_error_f64_bits', 'tolerance_f64_bits', 'softplus_threshold_branch_equal', 'passed'}
        need(set(row) == required and type(row['direction']) is int and row['direction'] == number
             and row['direction_f64_sha256'] == direction_sha, 'FD direction schema and raw-vector identity')
        same(row['recipe'], recipe, 'Predeclared fixed sparse/dense direction recipe')
        original_dot = f64_record(row['autograd_dot_f64_bits'])
        need(abs(original_dot-independent) <= dot_allowance, 'Raw gradient/direction dot-product allowance')
        objectives = []
        for index, (h, sign) in enumerate(((2.0**-10, -1), (2.0**-10, 1),
                                          (2.0**-11, -1), (2.0**-11, 1))):
            observation = bundle.json('qualification/fd_%02d_objective_%02d.json' % (number, index), 16384)
            expected_keys = {'direction', 'sign', 'h_f64_bits', 'objective_f64_bits', 'recipe',
                'direction_f64_sha256', 'perturbed_parameters_f64_sha256',
                'full_perturbed_parameter_words_duplicated', 'softplus_threshold_branch_equal',
                'softplus_margin_min_f64_bits', 'softplus_margin_max_f64_bits'}
            need(set(observation) == expected_keys, 'Every original FD objective schema')
            expected = dict(direction=number, sign=sign, h_f64_bits=f64_word(h), recipe=recipe,
                direction_f64_sha256=direction_sha, full_perturbed_parameter_words_duplicated=False,
                softplus_threshold_branch_equal=True)
            for key, value in expected.items():
                same(observation[key], value, 'Fixed original perturbation metadata')
            hasher = hashlib.sha256()
            for p, d in zip(parameters, vector):
                hasher.update(struct.pack('<d', p+sign*h*d))
            need(observation['perturbed_parameters_f64_sha256'] == hasher.hexdigest(),
                 'All represented perturbed parameter words reconstructed and hashed')
            need(f64_record(observation['softplus_margin_min_f64_bits'])
                 <= f64_record(observation['softplus_margin_max_f64_bits']),
                 'Recorded finite margin observation bounds')
            objective = f64_record(observation['objective_f64_bits'])
            need(objective > 0, 'Positive saved true-token-plus-margin objective')
            objectives.append(objective)
        coarse = (objectives[1]-objectives[0])/(2*2.0**-10)
        fine = (objectives[3]-objectives[2])/(2*2.0**-11)
        extrapolated = (4*fine-coarse)/3
        error = abs(extrapolated-original_dot)
        tolerance = 5e-7*(1+abs(extrapolated)+abs(original_dot))
        expected = dict(central_h_f64_bits=f64_word(coarse), central_h2_f64_bits=f64_word(fine),
            richardson_f64_bits=f64_word(extrapolated), absolute_error_f64_bits=f64_word(error),
            tolerance_f64_bits=f64_word(tolerance), softplus_threshold_branch_equal=True, passed=error <= tolerance)
        for key, value in expected.items():
            same(row[key], value, 'Original FD/Richardson/scaled-error arithmetic')
        need(expected['passed'], 'Original finite-difference scientific tolerance')
        checked.append(dict(direction=number, dot_error=abs(original_dot-independent),
            dot_allowance=dot_allowance, FD_error=error, original_threshold=tolerance))
    return dict(directions=8, original_objectives=32, checks=checked,
        all_represented_direction_and_perturbed_parameter_hashes_recomputed=True,
        unretained_logits_objective_execution_and_softplus_branch_observations_replayed=False)
