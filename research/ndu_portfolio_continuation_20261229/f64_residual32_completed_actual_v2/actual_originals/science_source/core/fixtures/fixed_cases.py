"""Predeclared synthetic word cases; factories must not run during source review."""
from dataclasses import dataclass, replace
from f64_moment_residual_v1 import CountAtomWords, ProfileWords, WordProblem

ZERO = 0x0000000000000000
NEGATIVE_ZERO = 0x8000000000000000
ONE = 0x3ff0000000000000
TWO = 0x4000000000000000
FOUR = 0x4010000000000000
EIGHT = 0x4020000000000000
HALF = 0x3fe0000000000000
QUARTER = 0x3fd0000000000000
NEG_ONE = 0xbff0000000000000
NEG_TWO = 0xc000000000000000
NEG_FOUR = 0xc010000000000000
NEG_HALF = 0xbfe0000000000000
NEG_QUARTER = 0xbfd0000000000000
NEG_EIGHTH = 0xbfc0000000000000
MIN_SCALE = 0x3e45798ee2308c3a
NEG_MIN_SCALE = 0xbe45798ee2308c3a
NEG_MIN_SUBNORMAL = 0x8000000000000001
NEG_THRESHOLD = 0xbe70000000000000
NEG_ABOVE_THRESHOLD = 0xbe70000000000001
POSITIVE_INFINITY = 0x7ff0000000000000
QUIET_NAN = 0x7ff8000000000001


@dataclass(frozen=True)
class FixedCase:
    name: str
    problem: object
    expected_error: str | None = None
    call_overrides: tuple = ()


def _profile(*, delta=ONE, rho=ONE, lam=ZERO, beta=ZERO,
             bound=ONE, reward_bound=ZERO):
    return ProfileWords(delta, rho, lam, beta, bound, reward_bound)


def _problem(profile=None, atoms=((1, ZERO),), reward=ZERO, point=ZERO):
    return WordProblem(_profile() if profile is None else profile,
                       tuple(CountAtomWords(c, w) for c, w in atoms), reward, point)


def positive_cases():
    return (
        FixedCase("P01_min_scales_zero_root",
                  _problem(_profile(delta=MIN_SCALE, bound=MIN_SCALE),
                           ((0, NEG_MIN_SCALE), (1, ZERO)))),
        FixedCase("P02_exact_linear_reward_root",
                  _problem(_profile(reward_bound=HALF), ((1, NEG_HALF),),
                           NEG_HALF, NEG_HALF)),
        FixedCase("P03_four_atoms_exact_error",
                  _problem(atoms=((1, NEG_ONE), (2, NEG_HALF), (3, NEG_QUARTER),
                                  (4, NEGATIVE_ZERO)), point=NEG_EIGHTH)),
        FixedCase("P04_subnormal_positive_error",
                  _problem(atoms=((1, NEG_MIN_SUBNORMAL), (1, ZERO)),
                           point=NEGATIVE_ZERO)),
        FixedCase("P05_rare_count_linear_root",
                  _problem(atoms=((1, NEG_ONE), (999999999, ZERO)))),
        FixedCase("P06_sqrt5_synthetic_nonzero_error",
                  _problem(_profile(beta=HALF), ((1, NEG_ONE), (1, ZERO)),
                           point=NEG_QUARTER)),
        FixedCase("P07_small_log_threshold",
                  _problem(_profile(lam=HALF, bound=TWO), point=NEG_THRESHOLD)),
        FixedCase("P08_large_log_first_word",
                  _problem(_profile(lam=HALF, bound=TWO), point=NEG_ABOVE_THRESHOLD)),
        FixedCase("P09_large_log_bound_endpoint",
                  _problem(_profile(lam=HALF, bound=FOUR), point=NEG_FOUR)),
        FixedCase("P10_joint_sqrt_log",
                  _problem(_profile(lam=HALF, beta=QUARTER, bound=FOUR),
                           ((1, NEG_TWO), (1, ZERO)), point=NEG_ONE)),
    )


def rejection_cases():
    base = _problem()
    return (
        FixedCase("R01_wrong_problem_type", True, "PROBLEM_TYPE"),
        FixedCase("R02_mutable_atoms", replace(base, atoms=list(base.atoms)), "ATOMS_SHAPE"),
        FixedCase("R03_empty_atoms", replace(base, atoms=()), "ATOMS_SHAPE"),
        FixedCase("R04_five_atoms", replace(base, atoms=base.atoms * 5), "ATOMS_SHAPE"),
        FixedCase("R05_boolean_count",
                  replace(base, atoms=(CountAtomWords(True, ZERO),)), "COUNT_WORD"),
        FixedCase("R06_u32_count_overflow",
                  replace(base, atoms=(CountAtomWords(1 << 32, ZERO),)), "COUNT_WORD"),
        FixedCase("R07_zero_total",
                  replace(base, atoms=(CountAtomWords(0, ZERO),)), "COUNT_TOTAL"),
        FixedCase("R08_total_above_cap",
                  replace(base, atoms=(CountAtomWords(1000000001, ZERO),)), "COUNT_TOTAL"),
        FixedCase("R09_boolean_word",
                  replace(base, profile=replace(base.profile, delta=True)), "F64_WORD"),
        FixedCase("R10_u64_word_overflow",
                  replace(base, profile=replace(base.profile, delta=1 << 64)), "F64_WORD"),
        FixedCase("R11_infinite_rho",
                  replace(base, profile=replace(base.profile, rho=POSITIVE_INFINITY)),
                  "F64_NONFINITE"),
        FixedCase("R12_nan_point", replace(base, candidate=QUIET_NAN), "F64_NONFINITE"),
        FixedCase("R13_negative_beta",
                  replace(base, profile=replace(base.profile, beta=NEG_ONE)),
                  "PROFILE_NONNEGATIVE"),
        FixedCase("R14_zero_delta",
                  replace(base, profile=replace(base.profile, delta=ZERO)), "DELTA_DOMAIN"),
        FixedCase("R15_bound_above_four",
                  replace(base, profile=replace(base.profile, bound=EIGHT)), "BOUND_DOMAIN"),
        FixedCase("R16_equal_rho_lambda",
                  replace(base, profile=replace(base.profile, lam=ONE)), "RHO_LAMBDA"),
        FixedCase("R17_beta_M_above_one",
                  replace(base, profile=replace(base.profile, beta=TWO)), "BETA_BOUND"),
        FixedCase("R18_capacity_equality",
                  replace(base, profile=replace(base.profile, reward_bound=ONE)),
                  "REAL_RANGE_CAPACITY"),
        FixedCase("R19_zero_count_outside_box",
                  replace(base, atoms=(CountAtomWords(0, ONE), CountAtomWords(1, ZERO))),
                  "CONTINUATION_DOMAIN"),
        FixedCase("R20_positive_point", replace(base, candidate=ONE), "CANDIDATE_DOMAIN"),
        FixedCase("R21_first_over_operation_limit", base, "OPERATION_LIMIT",
                  (("operation_limit", 1),)),
        FixedCase("R22_preexpired_deadline", base, "DEADLINE", (("deadline_ns", 0),)),
    )
