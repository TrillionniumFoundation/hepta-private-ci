"""Paper anchors declared before any candidate; no old entry is imported."""
from fractions import Fraction

CLOSED = "CLOSED_SEGMENT_POSITIVE"
ZERO = "IDENTICALLY_ZERO"
INTERIOR = "INTERIOR_ONLY"
BIRTH = "BIRTH_AT_LEFT"
DEATH = "DEATH_AT_RIGHT"

# a, c, s, basic, improved, exponent, support, exact minimum.
ANCHORS = {
 "F_P01": ((4,), (4,), (8,), (4,), (8,), 3, (CLOSED,), ((1, 1),)),
 "F_P02": ((4, 12), (4, 12), (8, 24), (4, 12), (8, 24), 5,
           (CLOSED, CLOSED), ((1, 4), (3, 4))),
 "F_P03": ((4, 0), (4, 0), (0, 8), (4, 0), (4, 0), 3,
           (CLOSED, INTERIOR), ((1, 2), (0, 1))),
 "F_P04": ((0, 16), (0, 16), (16, 16), (0, 16), (0, 16), 5,
           (INTERIOR, CLOSED), ((0, 1), (3, 4))),
 "F_P05": ((0, 16), (16, 0), (16, 16), (0, 0), (0, 0), 5,
           (BIRTH, DEATH), ((0, 1), (0, 1))),
 "F_P06": ((4, 12, 0), (4, 12, 0), (8, 24, 0), (4, 12, 0), (8, 24, 0), 5,
           (CLOSED, CLOSED, ZERO), ((1, 4), (3, 4), (0, 1))),
 "F_P07": ((1 << 122,), (1 << 122,), (1 << 123,), (1 << 122,), (1 << 123,), 123,
           (CLOSED,), ((1, 1),)),
 "F_P08": ((1, 63), (1, 63), (2, 126), (1, 63), (2, 126), 7,
           (CLOSED, CLOSED), ((1, 64), (63, 64))),
 "F_P09": ((64,) * 4, (64,) * 4, (128,) * 4, (64,) * 4, (128,) * 4, 9,
           (CLOSED,) * 4, ((1, 4),) * 4),
 "F_P10": ((16, 48), (48, 16), (64, 64), (16, 16), (32, 32), 7,
           (CLOSED, CLOSED), ((1, 4), (1, 4))),
}

def check_anchor(case_id, reference, budget):
    case_id = {"A_P01": "F_P02", "A_P02": "F_P09"}.get(case_id, case_id)
    anchor = ANCHORS[case_id]
    names = ("a", "c", "s", "basic", "improved", "denominator_exponent", "kinds")
    for name, expected in zip(names, anchor[:7]):
        budget.require(reference[name] == expected, "frozen hand anchor: " + name)
    budget.require(reference["minima"] == tuple(Fraction(n, d) for n, d in anchor[7]),
                   "hand minimum over the entire affine segment")
