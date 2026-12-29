"""Fixed new menu; old80 and one-hot qualification are not consumed here."""
from dataclasses import replace
import math
from .profile import Profile

TOLERANCE = {"value": 3e-12, "gradient": 4e-8, "threshold": 3e-11,
             "support": 3e-11, "slsqp_value": 3e-8, "slsqp_gap": 8e-6,
             "slsqp_feasibility": 3e-10, "fd_step": 2e-6,
             "initial_step": 2**-10, "initial_envelope_fd": 3e-4,
             "seam_step": 1e-6, "seam_derivative": 3e-5}
LIMITS = {"profiles": 4, "initial_coordinate_cases": 4, "water_cases": 3,
          "threshold_boundary_cases": 1, "all_cases": 12,
          "candidate_solves": 12, "candidate_outer_per_solve": 256,
          "line_bisections_per_outer": 40, "water_bisections_per_row": 48,
          "candidate_evaluations_per_solve": 10753, "candidate_auxiliary_evaluations": 11,
          "oracle_evaluations_per_profile": 900, "initial_oracle_evaluations_each": 2,
          "auxiliary_oracle_evaluations": 7, "threshold_brent_attempts": 68,
          "fd_coordinates": 80, "initial_fixed_policy_fd_coordinates": 4,
          "initial_optimized_fd_coordinates": 4, "slsqp_attempts": 8,
          "slsqp_objective_attempts_each": 384, "slsqp_iterations_each": 100,
          "vertex_support_invocations": 20, "vertices_per_invocation": 629,
          "scientific_seconds": 480, "file_bytes": 16*1024*1024,
          "total_output_bytes": 96*1024*1024}
INTERIOR_POLICY = [[.0625, .09375, .125, .0625], [.03125, .03125, .015625, .015625],
                   [.015625, .03125, .03125, .015625], [.015625, .015625, .03125, .03125],
                   [.03125, .015625, .015625, .03125]]
SLSQP_STARTS = [[[0.0]*4 for _ in range(5)], INTERIOR_POLICY]


def fixed_profiles():
    alpha, length, initial = (1/4, 1/4, 3/8, 1/4), (1.5, 1.75, 1.5, 2.0), (.125, .25, .125, .375)
    td = ((.25, .125, .5, .25), (.5, .25, .125, .375),
          (.375, .5, .25, .125), (.125, .375, .5, .25))
    tl = ((.75, .5, .625, .875), (.5, .875, .625, .75),
          (.625, .75, .875, .5), (.875, .625, .5, .75))
    zero = ((0.0,)*4,)*4
    return [
        ("M0_asymmetric_initial", Profile(alpha, length, initial, (.125, .25, .125, .375),
                                          (3, 1, 2, 2, 1, 3, 2, 2), td, tl)),
        ("M1_four_targets_binding", Profile(alpha, length, initial, (0.0,)*4,
                                           (1, 2, 4, 1, 3, 1, 2, 2), ((.75,)*4,)*4, ((1.0,)*4,)*4)),
        ("M2_overshoot_stop", Profile(alpha, length, initial, (.125, .25, .5, .75),
                                      (1, 2, 1, 2, 3, 1, 4, 2), zero, zero)),
        ("M3_distinct_D_L", Profile((.5, .25, .25, .5), (1.0, 1.5, 2.0, 1.25),
                                    (0.0, .25, .5, .125), (.125, .25, .5, .75),
                                    (1, 4, 2, 1, 2, 1, 1, 4),
                                    tuple(tuple(float(i == j) for i in range(4)) for j in range(4)),
                                    ((0.0, .5, .75, .25), (.75, 0.0, .5, .875),
                                     (.25, .875, 0.0, .5), (.5, .25, .75, 0.0)))),
    ]


def initial_variant(profile, coordinate, direction):
    initial = list(profile.initial)
    initial[coordinate] += direction*TOLERANCE["initial_step"]
    return replace(profile, initial=tuple(initial))


def unbound_fixture(profile):
    # This fixed analytic fixture is declared before execution, not fitted to a result.
    target = tuple(-math.expm1(-a*(z+1/16))/-math.expm1(-a*length)
                   for a, length, z in zip(profile.alpha, profile.length, profile.initial))
    return replace(profile, price=(0.0,)*4, deadline_targets=(target,)*4, late_targets=(target,)*4)
