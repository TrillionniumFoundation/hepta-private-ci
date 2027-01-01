"""SOURCE_ONLY fixed negative-H qualification inputs; this file does not run H."""
from fractions import Fraction
from strict_h import HProfile, SOURCE_TARGET, PROFILE_TARGET

PARENT_IMAGE_FEE = Fraction(84796587, 1048576)
PARENT_SPEECH_FEE = Fraction(730767433, 524288)


def frozen_cases():
    source = HProfile.fixed(SOURCE_TARGET)
    source.validate()
    parent = PARENT_IMAGE_FEE + PARENT_SPEECH_FEE
    width_piece = source.slope_low / (16 * (1 << 128))
    rows = []
    def add(ident, low, high, target, bits, expected, scope):
        rows.append(dict(case_id=ident, rhs=(low, high), target=target,
                         output_bits=bits, expected=expected, scope=scope))
    add("N00", Fraction(0), Fraction(0), SOURCE_TARGET, 80,
        "ENCLOSED_EXACT_ZERO_NO_H", "exact root and zero-work branch")
    add("N01", -Fraction(1,64), -Fraction(1,64), SOURCE_TARGET, 80,
        "ENCLOSED", "near-zero old-domain overlap")
    add("N02", Fraction(-1), Fraction(-1), SOURCE_TARGET, 80,
        "ENCLOSED", "interior old-domain overlap")
    add("N03", -4*source.slope_low, -4*source.slope_low, SOURCE_TARGET, 80,
        "ENCLOSED", "root strictly greater than -4")
    add("N04", -4*source.a, -4*source.a, SOURCE_TARGET, 80,
        "ENCLOSED", "root strictly less than -4")
    add("N05", Fraction(-8), Fraction(-8), SOURCE_TARGET, 80,
        "ENCLOSED", "moderate negative extension")
    add("N06", Fraction(-32), Fraction(-32), SOURCE_TARGET, 80,
        "ENCLOSED", "negative range-reduction extension")
    add("N07", -PARENT_IMAGE_FEE, -PARENT_IMAGE_FEE, SOURCE_TARGET, 80,
        "ENCLOSED", "unscaled original T0 complete fee; no target evaluation")
    add("N08", -PARENT_SPEECH_FEE, -PARENT_SPEECH_FEE, SOURCE_TARGET, 80,
        "ENCLOSED", "unscaled original T1 complete fee; no target evaluation")
    add("N09", -parent, -parent, SOURCE_TARGET, 128,
        "ENCLOSED_ANALYTIC_TAIL", "original two assigned invoice shares counted once")
    add("N10", -parent-width_piece, -parent+width_piece, SOURCE_TARGET, 128,
        "ENCLOSED_ANALYTIC_TAIL", "nonzero admissible RHS width")
    add("N11", Fraction(-(1<<20)), Fraction(-(1<<20)), SOURCE_TARGET, 128,
        "ENCLOSED_ANALYTIC_TAIL", "closed lower guard boundary")
    add("N12", -parent, -parent, PROFILE_TARGET, 128,
        "ENCLOSED_ANALYTIC_TAIL", "explicit second original target, never substituted")
    add("N13", Fraction(1,64), Fraction(1,64), SOURCE_TARGET, 80,
        "REJECT", "positive RHS is outside this new numerical API")
    add("N14", Fraction(-1), Fraction(-2), SOURCE_TARGET, 80,
        "REJECT", "reversed interval")
    add("N15", -1-source.slope_low/(1<<80), Fraction(-1), SOURCE_TARGET, 80,
        "REJECT", "RHS width exceeds m*tolerance/4")
    add("N16", Fraction(-(1<<20)-1), Fraction(-(1<<20)-1), SOURCE_TARGET, 80,
        "REJECT", "outside explicitly bounded negative domain")
    add("N17", Fraction(-1), Fraction(-1), SOURCE_TARGET, 15,
        "REJECT", "output precision outside original finite menu")
    add("N18", Fraction(-1), Fraction(-1), "UNDECLARED_TARGET", 80,
        "REJECT", "no target coercion or default")
    add("N19", Fraction(-1,1<<2048), Fraction(-1,1<<2048), SOURCE_TARGET, 80,
        "REJECT", "2049-bit external denominator is rejected")
    add("N20", Fraction(-1), Fraction(-1), SOURCE_TARGET, 80,
        "REJECT_NONFRESH_JOURNAL", "caller-owned evidence cannot be silently overwritten")
    return tuple(rows)
