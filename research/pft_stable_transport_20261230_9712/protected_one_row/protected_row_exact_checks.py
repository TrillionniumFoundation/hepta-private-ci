"""Pure-Fraction synthetic checks; no model, private inputs, or protocol edits."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import struct


def dot(a, b):
    return sum((F(x)*F(y) for x, y in zip(a, b, strict=True)), F(0))


def mv(a, v):
    return [dot(row, v) for row in a]


def transpose(a):
    return [list(row) for row in zip(*a, strict=True)]


def mm(a, b):
    return [[dot(row, col) for col in transpose(b)] for row in a]


def rank(a):
    rows = [[F(x) for x in row] for row in a]; pivot = 0
    for column in range(len(rows[0])):
        selected = next((i for i in range(pivot, len(rows)) if rows[i][column]), None)
        if selected is None:
            continue
        rows[pivot], rows[selected] = rows[selected], rows[pivot]
        scale = rows[pivot][column]; rows[pivot] = [x/scale for x in rows[pivot]]
        for i in range(len(rows)):
            if i != pivot:
                scale = rows[i][column]
                rows[i] = [x-scale*y for x, y in zip(rows[i], rows[pivot], strict=True)]
        pivot += 1
        if pivot == len(rows):
            break
    return pivot


def main():
    checks = []

    def check(name, passed):
        if not passed:
            raise AssertionError(name)
        checks.append({'name': name, 'passed': True})

    p = [[1, 1, 0, 0]]
    h = [[1, 0, 1, 0], [0, 0, 0, 1]]
    pi = [[F(1, 2), F(-1, 2), 0, 0], [F(-1, 2), F(1, 2), 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
    check('projector_symmetric_and_idempotent', transpose(pi) == pi and mm(pi, pi) == pi)
    check('projection_preserves_protected_preactivations', mm(p, pi) == [[0, 0, 0, 0]])
    gram = mm(mm(h, pi), transpose(h))
    check('positive_edit_gramian', gram == [[F(3, 2), 0], [0, 1]])
    gram_inverse = [[F(2, 3), 0], [0, 1]]
    check('independent_gram_inverse_product', mm(gram, gram_inverse) == [[1, 0], [0, 1]])
    target = [2, -3]
    delta = mv(mm(mm(pi, transpose(h)), gram_inverse), target)
    check('exact_edit_interpolation', mv(h, delta) == target)
    check('exact_protected_points', mv(p, delta) == [0])
    check('minimum_norm_formula', dot(delta, delta) == dot(target, mv(gram_inverse, target)) == F(35, 3))
    null = [1, -1, -1, 0]
    check('joint_nullspace_direction', mv(p, null) == [0] and mv(h, null) == [0, 0])
    alternative = [x+y for x, y in zip(delta, null, strict=True)]
    check('minimum_norm_orthogonal_decomposition', dot(alternative, alternative) == dot(delta, delta)+dot(null, null))
    check('stacked_rank_identity', rank(p+h) == rank(p)+rank(mm(h, pi)) == 3)
    bad_h = [[1, 1, 0, 0], [0, 0, 0, 1]]
    bad_k = mm(bad_h, pi)
    check('full_edit_rank_alone_is_insufficient', rank(bad_h) == 2 and rank(bad_k) == 1)
    check('dimension_count_alone_is_insufficient', 2 <= 4-rank(p) and rank(bad_k) < 2)
    augmented = [row+[value] for row, value in zip(bad_k, [F(1), F(0)], strict=True)]
    check('inconsistent_target_detected_exactly', rank(augmented) > rank(bad_k))
    check('particular_rank_deficient_target_feasible', mv(bad_h, [0, 0, 0, 3]) == [0, 3])
    second = [[0, 0, 1, 0]]
    first_gram, second_gram = mm(transpose(p), p), mm(transpose(second), second)
    aggregate = [[F(1, 3)*x+F(7, 5)*y for x, y in zip(row, other, strict=True)]
                 for row, other in zip(first_gram, second_gram, strict=True)]
    check('distributed_gramian_rank_matches_protected_stack', rank(aggregate) == rank(p+second) == 2)
    for v in [[1, -1, 0, 2], [1, 0, 1, 0], [0, 0, 0, 1]]:
        check('distributed_energy_identity_'+str(len(checks)), dot(v, mv(aggregate, v)) == F(1, 3)*dot(mv(p, v), mv(p, v))+F(7, 5)*dot(mv(second, v), mv(second, v)))
    stored = {}
    for label, fmt, expected in [('float32', 'f', F(1, 1 << 25)), ('float16', 'e', F(-1, 4096))]:
        rounded = F.from_float(struct.unpack('<'+fmt, struct.pack('<'+fmt, 1/3))[0])
        residual = 3*rounded-1
        check(label+'_rounding_breaks_exact_protection', residual == expected and residual != 0)
        stored[label] = {'protected_preactivation_residual': str(residual)}
    check('original_fraction_protection_is_exact', 3*F(1, 3)-1 == 0)
    result = {'schema': 'hepta.protected_row.synthetic_exact_checks.v1', 'passed': True,
              'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'check_count': len(checks), 'checks': checks, 'storage_negative_controls': stored,
              'minimum_norm_squared': str(dot(delta, delta)),
              'real_private_inputs_read': False, 'model_forwards': 0,
              'frozen_candidate_protocol_modified': False,
              'scope': 'Exact low-dimensional synthetic linear constraints and rounding examples, not real protected-point or unseen-quality evidence.'}
    output = Path(__file__).with_name('protected_row_exact_results.json')
    output.write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
