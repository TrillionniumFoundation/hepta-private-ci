"""Frozen handwritten functionality inputs; constructed only on explicit call."""
from dataclasses import replace
from fractions import Fraction as F

from semantic_exponential_profile import Field

CASE_NAMES = (
    "exact_semantic_feedback", "time_and_shared_gradient", "accepted_saved_candidate",
    "merit_and_retention_rejections", "zero_weight_noop", "profile_and_budget_refusals",
    "strict_storage_roundtrip_and_refusals",
)


def frozen_inputs():
    parent = Field(H=((F(-1), F(1)),), beta=(F(0), F(0)),
                   B=((F(3, 4), F(1, 4)), (F(1, 4), F(3, 4))),
                   T=F(1), sigma=F(1), nu=F(1), delta=F(1, 8), p=10)
    candidate = replace(parent, beta=(F(-1, 256), F(1, 256)),
                        B=((F(763, 1024), F(261, 1024)),
                           (F(255, 1024), F(769, 1024))))
    adverse = replace(parent, beta=(F(1, 256), F(-1, 256)))
    unequal = replace(parent, B=((F(3, 4), F(1, 4)), (F(1, 2), F(1, 2))))
    return {
        "parent": parent, "candidate": candidate, "adverse": adverse, "unequal": unequal,
        "xs": ((F(0),), (F(0),)), "labels": (0, 1), "weights": (F(1), F(9)),
        "box": (F(1),), "c": F(1, 2), "minimum_retention": F(49, 100),
        "minimum_gain": F(1, 1000), "expected_W": F(10),
        "expected_g_beta": (F(1, 5), F(-1, 5)),
        "expected_g_B": ((F(-1, 10), F(-9, 10)), (F(-1, 10), F(-9, 10))),
        "expected_raw_counts": ((F(3, 4), F(9, 4)), (F(1, 4), F(27, 4))),
        "expected_L_star": F(129, 2),
        "expected_change_squared": F(21, 262144),
        "expected_gain_lower": F(19223, 5242880), "expected_omega": F(1, 64),
        "scientific_fixture_kind": "handwritten functionality; no model-quality data",
    }
