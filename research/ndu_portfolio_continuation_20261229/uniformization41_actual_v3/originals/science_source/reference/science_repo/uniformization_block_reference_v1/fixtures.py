"""Pre-registered 9 positive and 23 rejection inputs; no candidate imports."""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class PositiveFixture:
    case_id: str
    generator: tuple
    direction: tuple
    rate: Fraction
    horizon: Fraction
    feasible_step: Fraction
    poisson_cutoff: int
    taylor_odd_degree: int
    reference_operations: int
    anchor: str

    def fields(self) -> dict:
        return {
            "generator": self.generator, "direction": self.direction,
            "rate": self.rate, "horizon": self.horizon,
            "feasible_step": self.feasible_step,
            "poisson_cutoff": self.poisson_cutoff,
            "taylor_odd_degree": self.taylor_odd_degree,
        }


@dataclass(frozen=True, slots=True)
class RejectionFixture:
    case_id: str
    mutation: str
    expected_code: str
    first_guard_scope: str
    reference_calls: int = 0


def positive_fixtures() -> tuple[PositiveFixture, ...]:
    f = Fraction
    z = f(0)
    q2 = ((f(-1), f(1)), (f(1, 2), f(-1, 2)))
    positive_d = ((f(-1, 2), f(1, 2)), (f(-1, 4), f(1, 4)))
    zero2 = ((z, z), (z, z))
    absorbing = ((f(-1), f(1)), (z, z))
    half_absorbing = ((f(-1, 2), f(1, 2)), (z, z))
    q3 = ((f(-1), f(1), z), (z, f(-1), f(1)), (z, z, z))
    d3 = ((f(-1, 2), z, f(1, 2)), (z, z, z), (z, z, z))
    q4 = (
        (f(-1), f(1, 3), f(1, 3), f(1, 3)),
        (f(1, 3), f(-1), f(1, 3), f(1, 3)),
        (f(1, 3), f(1, 3), f(-1), f(1, 3)),
        (f(1, 3), f(1, 3), f(1, 3), f(-1)),
    )
    d4 = (
        (f(1, 8), f(-1, 16), f(-1, 32), f(-1, 32)),
        (f(-1, 16), f(1, 8), f(-1, 32), f(-1, 32)),
        (f(-1, 32), f(-1, 32), f(1, 8), f(-1, 16)),
        (f(-1, 32), f(-1, 32), f(-1, 16), f(1, 8)),
    )
    negative_d = ((f(1, 2), f(-1, 2)), (f(-1, 4), f(1, 4)))
    rare = f(1, 1 << 63)
    rare_q = ((-rare, rare), (z, z))
    return (
        PositiveFixture("P01_h_zero", q2, positive_d, f(2), z, f(1),
                        16, 17, 10464, "H_ZERO_NONZERO_Q_D"),
        PositiveFixture("P02_q_zero_d_nonzero", zero2, absorbing, f(1), f(1),
                        f(1), 16, 17, 10464, "Q_ZERO_F_EQUALS_H_D"),
        PositiveFixture("P03_j_zero", absorbing, half_absorbing, f(2), f(1, 2),
                        f(1), 0, 17, 10464, "J_ZERO_NONZERO_TRUE_F"),
        PositiveFixture("P04_l_zero_x_four", absorbing, half_absorbing, f(2),
                        f(2), f(1), 16, 1, 10464, "L_ZERO_M_ONE"),
        PositiveFixture("P05_noncommuting_three", q3, d3, f(2), f(1, 2),
                        f(1), 16, 17, 32566, "QD_MINUS_DQ_NONZERO"),
        PositiveFixture("P06_full_four_j32_m31", q4, d4, f(1), f(4),
                        f(1), 32, 31, 74156, "DENSE_Z_EIGHT_FIXED_MAX"),
        PositiveFixture("P07_legal_negative_direction", q2, negative_d, f(1),
                        f(1), f(1), 16, 17, 10464, "D_EQUALS_MINUS_Q_OVER_TWO"),
        PositiveFixture("P08_rare_rate_2m63", rare_q, rare_q, f(1), f(1),
                        f(1), 16, 17, 10464, "RARE_NONZERO_P_AND_F"),
        PositiveFixture("P09_one_state_d_zero", ((z,),), ((z,),), f(1), f(1),
                        f(1), 16, 17, 1706, "ONE_STATE_NONZERO_H"),
    )


def rejection_fixtures() -> tuple[RejectionFixture, ...]:
    r = RejectionFixture
    return (
        r("R01_path_type", "raw_dict", "PATH_TYPE", "admit nominal path"),
        r("R02_five_states", "five_state_generator", "STATE_DIMENSION", "N <= 4"),
        r("R03_mutable_generator", "list_generator", "GENERATOR_TUPLE",
          "generator outer tuple"),
        r("R04_direction_row_shape", "short_direction_row", "MATRIX_COLUMNS",
          "direction row width"),
        r("R05_scalar_bool", "bool_horizon", "FRACTION_TYPE",
          "horizon exact Fraction admission"),
        r("R06_input_65_bits", "wide_horizon", "INPUT_BITS_OR_DENOMINATOR",
          "bits before gcd"),
        r("R07_zero_rate", "zero_rate", "POSITIVE_FIXED_RATE", "rate > 0"),
        r("R08_negative_horizon", "negative_horizon",
          "NONNEGATIVE_FIXED_HORIZON", "h >= 0"),
        r("R09_zero_step", "zero_step", "FEASIBLE_STEP_RANGE", "tau > 0"),
        r("R10_step_above_one", "large_step", "FEASIBLE_STEP_RANGE", "tau <= 1"),
        r("R11_bool_j", "bool_j", "POISSON_CUTOFF", "exact int before J range"),
        r("R12_j_above_cap", "large_j", "POISSON_CUTOFF", "J <= 32"),
        r("R13_even_degree", "even_m", "ODD_TAYLOR_DEGREE", "odd m"),
        r("R14_degree_above_cap", "large_m", "ODD_TAYLOR_DEGREE", "m <= 31"),
        r("R15_mean_above_four", "large_horizon", "POISSON_MEAN_CAP",
          "nu*h <= 4 before generator rows"),
        r("R16_generator_row_sum", "bad_q_sum", "GENERATOR_ROW_SUM",
          "base Q row sum"),
        r("R17_direction_row_sum", "bad_d_sum", "DIRECTION_ROW_SUM",
          "D row sum after Q row sum"),
        r("R18_negative_offdiagonal", "negative_q_offdiagonal",
          "GENERATOR_OFFDIAGONAL", "Q offdiagonal before endpoint sign"),
        r("R19_negative_endpoint", "negative_endpoint", "ENDPOINT_OFFDIAGONAL",
          "Q+tau*D offdiagonal"),
        r("R20_base_exit_above_rate", "small_rate",
          "GENERATOR_EXIT_ABOVE_FIXED_RATE", "base exit before endpoint exit"),
        r("R21_endpoint_exit_above_rate", "large_endpoint_exit",
          "ENDPOINT_EXIT_ABOVE_FIXED_RATE", "endpoint exit"),
        r("R22_operation_budget", "one_operation", "WORK_LIMIT",
          "second attempted Work step before numerical series"),
        r("R23_preexpired_deadline", "deadline_zero", "DEADLINE",
          "first attempted Work step; preexpired only"),
    )


def rejection_recipe(spec: RejectionFixture,
                     base: PositiveFixture) -> dict:
    """The future runner constructs its own nominal FiniteGeneratorPath."""
    if type(spec) is not RejectionFixture or type(base) is not PositiveFixture:
        raise TypeError("exact fixture classes required")
    if base.case_id != "P07_legal_negative_direction":
        raise ValueError("the rejection base is fixed")
    if spec not in rejection_fixtures():
        raise ValueError("unregistered rejection")
    fields = base.fields()
    f = Fraction
    recipe = {"construct_path": True, "fields": fields, "raw_payload": None,
              "operation_limit": 65536, "deadline_mode": "FRESH_FIVE_SECONDS"}
    mutation = spec.mutation
    if mutation == "raw_dict":
        recipe["construct_path"], recipe["raw_payload"] = False, {}
    elif mutation == "five_state_generator":
        zero5 = tuple((f(0),) * 5 for _ in range(5))
        fields["generator"], fields["direction"] = zero5, zero5
    elif mutation == "list_generator":
        fields["generator"] = list(base.generator)
    elif mutation == "short_direction_row":
        fields["direction"] = ((f(1, 2),), base.direction[1])
    elif mutation == "bool_horizon":
        fields["horizon"] = False
    elif mutation == "wide_horizon":
        fields["horizon"] = f(1, 1 << 64)
    elif mutation == "zero_rate":
        fields["rate"] = f(0)
    elif mutation == "negative_horizon":
        fields["horizon"] = f(-1)
    elif mutation == "zero_step":
        fields["feasible_step"] = f(0)
    elif mutation == "large_step":
        fields["feasible_step"] = f(2)
    elif mutation == "bool_j":
        fields["poisson_cutoff"] = False
    elif mutation == "large_j":
        fields["poisson_cutoff"] = 33
    elif mutation == "even_m":
        fields["taylor_odd_degree"] = 2
    elif mutation == "large_m":
        fields["taylor_odd_degree"] = 33
    elif mutation == "large_horizon":
        fields["horizon"] = f(5)
    elif mutation == "bad_q_sum":
        fields["generator"] = ((f(-2), f(1)), base.generator[1])
    elif mutation == "bad_d_sum":
        fields["direction"] = ((f(1, 4), f(-1, 2)), base.direction[1])
    elif mutation == "negative_q_offdiagonal":
        fields["generator"] = ((f(1), f(-1)), base.generator[1])
    elif mutation == "negative_endpoint":
        fields["direction"] = ((f(2), f(-2)), base.direction[1])
    elif mutation == "small_rate":
        fields["rate"] = f(1, 2)
    elif mutation == "large_endpoint_exit":
        fields["direction"] = ((f(-1, 2), f(1, 2)), base.direction[1])
    elif mutation == "one_operation":
        recipe["operation_limit"] = 1
    elif mutation == "deadline_zero":
        recipe["deadline_mode"] = "ABSOLUTE_ZERO"
    else:
        raise ValueError("unregistered mutation")
    return recipe
