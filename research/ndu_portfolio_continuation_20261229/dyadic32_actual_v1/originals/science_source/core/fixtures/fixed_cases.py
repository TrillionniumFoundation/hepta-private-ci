"""Eight fixed positive and sixteen rejection specifications; never run here."""

from dataclasses import replace
from fractions import Fraction

from dyadic_endpoint_v1.contract import Endpoint, EndpointRequest, SourceBinding


POSITIVE_IDS = (
    "P01_one_state_identity",
    "P02_stable_remainder_and_half_up_ties",
    "P03_zero_preservation_and_rare_support_loss",
    "P04_endpoint_birth_and_critic_motion",
    "P05_q61_r0_boundary",
    "P06_q1_r60_boundary",
    "P07_full_source_bit_width",
    "P08_full_shape_and_reversed_remainder_order",
)
NEGATIVE_SPECS = (
    ("R01_bool_spec", "SPEC_TYPE"),
    ("R02_bool_fraction", "FRACTION_TYPE"),
    ("R03_bool_q", "PROFILE_Q"),
    ("R04_qr_bit_budget", "PROFILE_BITS"),
    ("R05_parameter_step_mismatch", "STEP_MISMATCH"),
    ("R06_mutable_belief", "BELIEF_SHAPE"),
    ("R07_duplicate_outcome", "DUPLICATE_OUTCOME"),
    ("R08_kernel_shape", "KERNEL_SHAPE"),
    ("R09_negative_belief", "BELIEF_RANGE"),
    ("R10_belief_mass", "BELIEF_NORMALIZATION"),
    ("R11_kernel_mass", "KERNEL_NORMALIZATION"),
    ("R12_critic_box", "CRITIC_RANGE"),
    ("R13_source_bit_overflow", "INPUT_BITS_OR_DENOMINATOR"),
    ("R14_opaque_evidence_capacity", "UPSTREAM_EVIDENCE_CAP"),
    ("R15_preexpired_deadline", "DEADLINE"),
    ("R16_budget_before_second_check", "WORK_LIMIT"),
)


def _binding():
    a, b = bytes([1]) * 32, bytes([2]) * 32
    return SourceBinding("FIXED_SYNTHETIC_JOINT_LABELS", bytes([3]) * 32,
                         (a, b), (a, b), (a, b), (a, b), b"opaque-unverified-bounds-v1")


def _request(base, end, q=1, r=0, outcomes=("joint",)):
    return EndpointRequest(outcomes, base, end, q, r, Fraction(1, 1 << r), _binding())


def _one(critic=None):
    if critic is None:
        critic = Fraction(-2)
    return Endpoint((Fraction(1),), (((Fraction(1),),),), (((critic,),),))


def _simple():
    value = _one()
    return _request(value, value)


def positive_cases():
    identity = _simple()
    kernel2 = (((Fraction(1),), (Fraction(0),)),
               ((Fraction(0),), (Fraction(1),)))
    tied = Endpoint((Fraction(1, 4), Fraction(3, 4)), kernel2,
                    (((Fraction(-1, 4), Fraction(-1, 4)),
                      (Fraction(-1, 4), Fraction(-1, 4))),))
    rare_kernel = tuple(((Fraction(0), Fraction(1, 16)),
                         (Fraction(0), Fraction(15, 16))) for _ in range(2))
    rare_c = tuple(tuple(tuple(Fraction(-1) for _ in range(2))
                         for _ in range(2)) for _ in range(2))
    rare = Endpoint((Fraction(1, 16), Fraction(15, 16)), rare_kernel, rare_c)
    motion0 = Endpoint((Fraction(1), Fraction(0)), kernel2,
                       (((Fraction(-4), Fraction(-4)), (Fraction(-4), Fraction(-4))),))
    motion1 = Endpoint((Fraction(0), Fraction(1)), kernel2,
                       (((Fraction(0), Fraction(0)), (Fraction(0), Fraction(0))),))
    wide = _one(Fraction(-1, 1 << 524287))
    n = y = 4
    k0 = tuple(tuple(tuple(Fraction(1, 16) for _ in range(y))
                     for _ in range(n)) for _ in range(n))
    k1 = tuple(tuple(tuple(Fraction(j * y + k + 1, 136) for k in range(y))
                     for j in range(n)) for _ in range(n))
    c0 = tuple(tuple(tuple(Fraction(-(i + j + k + 1), 4) for j in range(n))
                     for i in range(n)) for k in range(y))
    c1 = tuple(tuple(tuple(Fraction(-(11 - i - j - k - 1), 4) for j in range(n))
                     for i in range(n)) for k in range(y))
    full0 = Endpoint(tuple(Fraction(i, 10) for i in range(1, 5)), k0, c0)
    full1 = Endpoint(tuple(Fraction(i, 10) for i in range(4, 0, -1)), k1, c1)
    values = (
        identity,
        _request(tied, tied),
        _request(rare, rare, outcomes=("left", "right")),
        _request(motion0, motion1, q=2, r=2),
        _request(_one(Fraction(-4)), _one(Fraction(0)), q=61, r=0),
        _request(_one(Fraction(-4)), _one(Fraction(0)), q=1, r=60),
        _request(wide, wide, q=32, r=16),
        _request(full0, full1, q=3, r=3, outcomes=("a", "b", "c", "d")),
    )
    return tuple(zip(POSITIVE_IDS, values))


def rejection_cases():
    s = _simple()
    bad = (
        True,
        replace(s, base=replace(s.base, belief=(True,))),
        replace(s, q=True),
        replace(s, q=61, r=1, parameter_step=Fraction(1, 2)),
        replace(s, parameter_step=Fraction(1, 2)),
        replace(s, base=replace(s.base, belief=[Fraction(1)])),
        replace(s, outcome_ids=("joint", "joint")),
        replace(s, base=replace(s.base, kernel=((Fraction(1),),))),
        replace(s, base=replace(s.base, belief=(Fraction(-1),))),
        replace(s, base=replace(s.base, belief=(Fraction(1, 2),))),
        replace(s, base=replace(s.base, kernel=(((Fraction(0),),),))),
        replace(s, base=_one(Fraction(-5))),
        replace(s, base=_one(Fraction(-1, 1 << 524288))),
        replace(s, binding=replace(s.binding, upstream_error_wire=bytes(1048577))),
        s,
        s,
    )
    rows = []
    for (name, code), value in zip(NEGATIVE_SPECS, bad):
        keywords = {}
        if name == "R15_preexpired_deadline":
            keywords["deadline_ns"] = 0
        if name == "R16_budget_before_second_check":
            keywords["operation_limit"] = 1
        rows.append((name, value, keywords, code))
    return tuple(rows)
