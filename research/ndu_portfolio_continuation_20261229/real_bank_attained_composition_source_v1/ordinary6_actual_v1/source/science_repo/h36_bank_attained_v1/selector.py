"""Four bounded signed-Gram minimizations, without enumerating a grid."""
from fractions import Fraction
from math import gcd

from h36_weight_terminal_v1.common import bounded_int, ceildiv, need
from h36_weight_terminal_v1.binding import admit_weights
from h36_weight_terminal_v1.terminals import terminal_masks
from .types import Q, SELECTOR, THEORY, MaskChoice, Selection, _issue
from h36_weight_terminal_v1.common import T

MAX_SELECTOR_BYTES = 65536


def _quadratic(mask, grams, denominators, lower, upper, pending):
    di, ds = denominators
    matrix = []
    pending["matrix_prefix"] = matrix
    for i in range(2):
        row = []
        matrix.append(row)
        for j in range(2):
            value = ((3*ds*grams[0][i][j]) if mask & 1 else 0)
            value += ((4*di*grams[1][i][j]) if mask & 2 else 0)
            row.append(bounded_int(value, 1024, "SIGNED_MASK_GRAM"))
    need(matrix[0][1] == matrix[1][0], "SYMMETRIC_ORIGINAL_GRAM")
    a = bounded_int(matrix[0][0]-2*matrix[0][1]+matrix[1][1],
                    1024, "QUADRATIC_A")
    b = bounded_int(matrix[0][1]-matrix[1][1], 1024, "QUADRATIC_B")
    c = bounded_int(matrix[1][1], 1024, "QUADRATIC_C")
    den = bounded_int(10*di*ds*Q*Q, 1024, "QUADRATIC_COMMON_DENOMINATOR")
    need(a >= 0 and den > 0, "ORIGINAL_CONVEX_QUADRATIC")
    pending.update(coefficients=[a, b, c], value_denominator=den,
                   continuous_grid_numerator=None, continuous_grid_floor=None,
                   candidates=[])
    if a == 0:
        need(b == 0, "FLAT_PSD_QUADRATIC_HAS_ZERO_LINEAR_TERM")
        candidates = (Q//2,)
    else:
        numerator = bounded_int(-b*Q, 1024, "GRID_STATIONARY_NUMERATOR")
        floor = numerator//a
        first = min(upper, max(lower, floor))
        second = min(first+1, upper)
        candidates = (first,) if first == second else (first, second)
        pending.update(continuous_grid_numerator=numerator, continuous_grid_floor=floor)
    best = None
    for k in candidates:
        need(type(k) is int and lower <= k <= upper, "ADMITTED_GRID_CANDIDATE")
        row = dict(k=k, terms=[], partial=0, value=None)
        pending["candidates"].append(row)
        for term in (a*k*k, 2*b*k*Q, c*Q*Q):
            bounded_int(term, 1024, "SIGNED_QUADRATIC_TERM")
            row["terms"].append(term)
            row["partial"] = bounded_int(row["partial"]+term, 1024,
                                         "SIGNED_QUADRATIC_PARTIAL")
        value = row["partial"]
        need(0 <= value <= den, "ORIGINAL_NORMALIZED_MASK_LOSS")
        row["value"] = value
        if best is None or value < best[1]:
            best = (k, value)
    pending["selected_k"], pending["selected_value"] = best
    pending["tie_rule"] = "smaller candidate k; flat case uses Q/2"
    return best[0], best[1], den


def _equal_ratio(left_n, left_d, right_n, right_d):
    for x in (left_n, left_d, right_n, right_d):
        bounded_int(x, 1024, "RATIO_BEFORE_GCD")
    need(left_n >= 0 and right_n >= 0 and left_d > 0 and right_d > 0,
         "POSITIVE_RATIO_DENOMINATORS")
    ga, gb = gcd(left_n, left_d), gcd(right_n, right_d)
    need((left_n//ga, left_d//ga) == (right_n//gb, right_d//gb),
         "ORIGINAL_TERMINAL_EQUALS_SELECTED_QUADRATIC")


def choose_masks(session, m):
    family = session.family
    partial = dict(rows=[], admissible_grid=None, provisional=None, returned=False)
    m.p["selector"] = partial

    def admit():
        need(len(family.members) == 2 and family.binding.paid == (True, True),
             "TWO_PAID_COMPONENTS_REQUIRED")
        epsilon = family.binding.epsilon
        need(type(epsilon) is Fraction and 0 <= epsilon <= Fraction(1, 2),
             "ORIGINAL_EPSILON_INTERVAL")
        bounded_int(epsilon.numerator, 512, "EPSILON_NUMERATOR")
        bounded_int(epsilon.denominator, 512, "EPSILON_DENOMINATOR")
        product = bounded_int(Q*epsilon.numerator, 1024, "EPSILON_GRID_PRODUCT")
        lower = ceildiv(product, epsilon.denominator)
        upper = Q-lower
        need(0 <= lower <= Q//2 <= upper <= Q, "NONEMPTY_EXACT_GRID")
        need(type(family.grams) is tuple and len(family.grams) == 2
             and type(family.denominators) is tuple and len(family.denominators) == 2,
             "ORIGINAL_TWO_MODAL_GRAMS")
        for gram, denominator in zip(family.grams, family.denominators):
            bounded_int(denominator, 313, "ORIGINAL_GRAM_DENOMINATOR")
            need(denominator > 0 and type(gram) is tuple and len(gram) == 2,
                 "ORIGINAL_GRAM_SHAPE")
            for row in gram:
                need(type(row) is tuple and len(row) == 2, "ORIGINAL_GRAM_ROW")
                for value in row:
                    bounded_int(value, 313, "ORIGINAL_GRAM_INTEGER")
                    need(abs(value) <= denominator, "ORIGINAL_GRAM_ENTRY_BOUND")
        partial["admissible_grid"] = (lower, upper)
        return lower, upper
    lower, upper = m.step("point_binding", 4096, admit)
    choices, masks = [], []
    for mask in range(4):
        row = dict(mask=mask, weights=None, integer_weights=None,
                   common_denominator=None, original_all_masks=None, ratio_checked=False)
        partial["rows"].append(row)
        k, numerator, denominator = m.step("quadratic", 2048, lambda:
            _quadratic(mask, family.grams, family.denominators, lower, upper, row))
        weights = (Fraction(k, Q), Fraction(Q-k, Q))
        integers, common = m.step("weights", 512, lambda:
            admit_weights(family.binding, weights, m))
        row.update(weights=[[w.numerator, w.denominator] for w in weights],
                   integer_weights=integers, common_denominator=common)
        originals = terminal_masks(family, integers, common, m)
        row["original_all_masks"] = originals
        chosen = originals[mask]
        def verify():
            _equal_ratio(chosen[0], chosen[1]*T, numerator, denominator)
            row["ratio_checked"] = True
        m.step("mask", 512, verify)
        choices.append(MaskChoice(mask, k, weights, integers, common, originals))
        masks.append(chosen)

    def document():
        return dict(schema="hepta.h36-bank-attained-mask-selection.v1",
            session_digest=session.digest, family_digest=family.digest,
            binding_digest=family.binding.digest, theory=THEORY, q=Q,
            epsilon=[family.binding.epsilon.numerator, family.binding.epsilon.denominator],
            admissible_grid=partial["admissible_grid"], rows=partial["rows"],
            original_signed_grams=family.grams, original_denominators=family.denominators,
            method="at most two adjacent exact candidates per mask; no grid enumeration",
            domain="two acquired outputs, fixed conditional deterministic graph",
            evidence_kind=family.binding.evidence_kind,
            source_authenticity=None, actual_owner_admission=None,
            execution_permission="DENY_ALL")
    raw, key = family.journal.build_record(SELECTOR, document, MAX_SELECTOR_BYTES, m)
    out = _issue(Selection, session=session, choices=tuple(choices), masks=tuple(masks),
                 raw=raw, digest=key)
    partial["provisional"], partial["returned"] = out, True
    return out
