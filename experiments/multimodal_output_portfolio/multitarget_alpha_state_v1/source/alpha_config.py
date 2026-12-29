"""New public deterministic qualification inputs; no old profile-menu replay."""
from dataclasses import replace
from multitarget_control.profile import Profile

LIMITS = {"scientific_seconds": 480, "all_cases": 15, "candidate_solves": 17,
          "direct_full": 2, "oracle_values": 53, "vertex_support_calls": 19,
          "augmentation_attempts": 28, "expected_augmentation_successes": 22,
          "expected_rejections": 6, "file_bytes": 16*1024*1024,
          "total_output_bytes": 96*1024*1024, "source_files": 15,
          "successful_output_files": 37, "slsqp_calls": 0, "model_forward_backward": 0}
TOLERANCE = {"value": 3e-11, "full_gradient": 5e-10, "gap_join": 5e-10,
             "fixed_partial_absolute": 5e-7, "fixed_partial_relative": 5e-7,
             "envelope_partial_absolute": 3e-4, "envelope_partial_relative": 5e-4}
FIXED_H = 2**-12
ENVELOPE_H = 2**-9
FIXED_POLICY = ((1/16, 1/8, 3/32, 1/32),
                (1/8, 1/16, 3/32, 1/32), (1/32, 1/8, 1/16, 3/32),
                (3/32, 1/32, 1/8, 1/16), (1/16, 3/32, 1/32, 1/8))
ENDPOINT_POLICY = ((1.0, 0.0, 0.0, 0.0),)+(4*((0.0, 0.0, 0.0, 0.0),))
SEEDS = (0.0, -.75, 2.0)
REJECTION_NAMES = ("profile_binding", "atom_order", "root_residual", "late_slope",
                   "state_binding", "initial_gradient_join")


def base_profile():
    return Profile(alpha=(.25, .3125, .375, .21875), length=(1.5,)*4,
                   initial=(.125, .25, .375, .1875), price=(.125, .1875, .25, .3125),
                   event_weights=(1, 2, 3, 4, 4, 3, 2, 1),
                   deadline_targets=((.75, .25, .125, .5), (.125, .875, .375, .25),
                                     (.375, .125, .75, .625), (.5, .375, .25, .875)),
                   late_targets=((.875, .375, .25, .5), (.25, .75, .5, .125),
                                 (.5, .25, .875, .375), (.375, .5, .125, .75)),
                   dt=.5, discount=.5, utility_curvature=.125, risk_weight=.25)


def endpoint_profile():
    return replace(base_profile(), alpha=(.375, .3125, .375, .21875),
                   length=(1.0, 1.5, 1.5, 1.5), initial=(0.0, 0.0, .125, .25))


def perturb(profile, field, coordinate, delta):
    values = list(getattr(profile, field))
    values[coordinate] += delta
    return replace(profile, **{field: tuple(values)})


def output_names():
    return (["INTENT.json", "PROFILES.json", "SETUP.json", "ORACLE_LOG.json", "RESULT.json"]
            + ["SOLVE_%02d.json" % i for i in range(17)]
            + ["CASE_%02d.json" % i for i in range(15)])
