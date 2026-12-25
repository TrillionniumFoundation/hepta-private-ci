"""Bind exact projection checks to actual little-endian 196-word parameter bodies."""
from fractions import Fraction
import hashlib
import math
import struct

from exact_projection import Arithmetic, qualify

WORDS = 196
BODY_BYTES = WORDS * 8
MUTABLE = tuple(i for row in range(3) for i in (*range(48*row,48*(row+1)),192+row))
PROTECTED = tuple(i for i in range(WORDS) if i not in MUTABLE)


def body_values(raw):
    if type(raw) is not bytes or len(raw) != BODY_BYTES:
        raise ValueError('exact 196 little-endian F64 words required')
    values = struct.unpack('<196d', raw)
    if not all(math.isfinite(v) for v in values):
        raise ValueError('all 196 words must be finite')
    return values


def check_protected(parent, other):
    changed = [i for i in PROTECTED if parent[8*i:8*(i+1)] != other[8*i:8*(i+1)]]
    if changed:
        raise ValueError('protected Belief word changed: '+str(changed[0]))


def qualify_bodies(parent, reference, candidate, matrix, bounds, indices, multipliers, rho_squared):
    """Translate constraints exactly; never round theta differences to F64."""
    pv, rv, cv = (body_values(raw) for raw in (parent, reference, candidate))
    check_protected(parent, reference)
    check_protected(parent, candidate)
    if len(matrix) != len(bounds) or len(matrix) > 4096 or any(len(row) != 147 for row in matrix):
        raise ValueError('bounded 147-coordinate matrix shape')
    ar = Arithmetic()
    p = [ar.word(pv[i].hex()) for i in MUTABLE]
    r = [ar.word(rv[i].hex()) for i in MUTABLE]
    x = [ar.word(cv[i].hex()) for i in MUTABLE]
    rows = [[ar.parse(v) for v in row] for row in matrix]
    bs = [ar.parse(v) for v in bounds]
    if any(v > 0 for v in bs):
        raise ValueError('parent feasibility required in delta coordinates')
    rho = ar.parse(rho_squared)
    if rho < 0:
        raise ValueError('nonnegative squared edit radius')
    translated = [ar.add(b,ar.dot(row,p)) for row,b in zip(rows,bs)]
    absolute = dict(reference=[str(v) for v in r],
                    matrix=[[str(v) for v in row] for row in rows],
                    bounds=[str(v) for v in translated])
    proposal = dict(point=[cv[i].hex() for i in MUTABLE],
                    active_indices=indices, multipliers=multipliers)
    exact = qualify(absolute, proposal, ar)
    delta = [ar.add(v,-u) for v,u in zip(x,p)]
    direction = [ar.add(v,-u) for v,u in zip(r,p)]
    squared = ar.dot(delta,delta)
    reference_squared = ar.dot(direction,direction)
    delta_slacks = [ar.add(ar.dot(row,delta),-b) for row,b in zip(rows,bs)]
    absolute_slacks = [ar.add(ar.dot(row,x),-b) for row,b in zip(rows,translated)]
    if delta_slacks != absolute_slacks:
        raise AssertionError('exact affine translation identity')
    non_f64_delta = []
    for index,value in enumerate(delta):
        try:
            rounded = float(value)
            identical = math.isfinite(rounded) and Fraction.from_float(rounded) == value
        except OverflowError:
            identical = False
        if not identical:
            non_f64_delta.append(index)
    radius_ok = squared <= rho
    return dict(parameter_body_bytes=BODY_BYTES, mutable_words=len(MUTABLE),
                protected_words=len(PROTECTED), protected_words_byte_identical=True,
                parent_sha256=hashlib.sha256(parent).hexdigest(),
                reference_sha256=hashlib.sha256(reference).hexdigest(),
                candidate_sha256=hashlib.sha256(candidate).hexdigest(),
                exact_affine_translation=True, exact_linear_feasible=exact['exact_linear_feasible'],
                exact_delta_norm_squared=str(squared), exact_reference_delta_norm_squared=str(reference_squared),
                edit_radius_squared=str(rho), edit_radius_passed=radius_ok,
                nonrepresentable_delta_coordinates=non_f64_delta,
                exact_objective=exact['objective'], exact_dual_lower_bound=exact['dual_lower_bound'],
                exact_gap=exact['gap'], dual_nonnegative=exact['dual_nonnegative'],
                all_constraints_checked=exact['all_rows_checked'],
                minimum_delta_slack=str(min(delta_slacks,default=Fraction(0))),
                eligible_for_separate_actual_action_check=exact['exact_linear_feasible'] and radius_ok,
                absolute_origin_or_absolute_norm_not_used_for_radius=True,
                actual_dot48_and_bias_action_check_run=False, model_quality_claimed=False,
                exact_operations=ar.operations, maximum_fraction_bits=ar.maximum_bits)
