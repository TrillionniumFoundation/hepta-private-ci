"""All scientific inputs and comparison tolerances precede the first entry."""
import math
from .profile import Profile

TOLERANCE = {"value": 3e-12, "gradient": 4e-8, "threshold": 3e-11,
             "support": 3e-11, "slsqp_value": 3e-8, "slsqp_gap": 8e-6,
             "slsqp_feasibility": 3e-10, "seam_derivative": 3e-5,
             "fd_step": 2e-6, "seam_step": 1e-6}
LIMITS = {"profiles": 6, "seam_cases": 3, "all_cases": 9,
          "candidate_solves": 6, "candidate_outer_per_solve": 256,
          "line_bisections_per_outer": 40, "candidate_evaluations_per_solve": 10753,
          "candidate_auxiliary_evaluations": 17, "oracle_evaluations_per_profile": 900,
          "threshold_brent_attempts": 24, "fd_coordinates": 120,
          "slsqp_attempts": 12, "slsqp_objective_attempts_each": 384,
          "slsqp_iterations_each": 100, "vertex_support_invocations": 18,
          "vertices_per_invocation": 629, "scientific_seconds": 480,
          "file_bytes": 16*1024*1024, "total_output_bytes": 96*1024*1024}
INTERIOR_POLICY = [[.06, .09, .11, .07], [.04, .03, .02, .01],
                   [.01, .04, .03, .02], [.02, .01, .04, .03], [.03, .02, .01, .04]]
SLSQP_STARTS = [[[0.0]*4 for _ in range(5)], INTERIOR_POLICY]


def fixed_profiles():
    alpha = (1/8, 1/4, 3/8, 5/8)
    denominator = -math.expm1(-alpha[0])
    g = -math.expm1(-alpha[0]/2)/denominator
    seam_price = 2*(1-g)*(alpha[0]/denominator)*math.exp(-alpha[0]/2)
    return [
        ("H0_mixed", Profile(alpha, (.125, .25, .5, .75), (3, 1, 2, 2, 1, 3, 2, 2))),
        ("H1_zero_price", Profile(alpha, (0, 0, 0, 0), (1, 2, 4, 1, 3, 1, 2, 2))),
        ("H2_all_stop", Profile(alpha, (3, 4, 5, 6), (1, 2, 1, 2, 3, 1, 4, 2))),
        ("H3_permuted", Profile((3/8, 1/8, 5/8, 1/4), (.75, .125, .5, .25),
                               (1, 4, 2, 1, 2, 1, 1, 4))),
        ("H4_near_curvature_edge", Profile((11/16, 1/4, 1/2, 3/16), (0, .125, .75, 3),
                                        (2, 1, 3, 2, 1, 4, 1, 2))),
        ("H5_seams", Profile(alpha, (seam_price, .5, 1.25, 0), (2, 2, 1, 3, 3, 1, 2, 2))),
    ]
