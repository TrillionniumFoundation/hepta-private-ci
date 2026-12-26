"""Saved-fit bridge to the frozen nonzero recursive objective.
Pure preparation and exact finite-law audit only: no fit, model, file or clock call.
The stable numerical fitter is a separate frozen dependency.
"""
from fractions import Fraction
from english_pair_math import HISTORIES, Q24, Q32, legal, nominal_budget
from english_pair_recursive import (OBJECTIVE, actor_controls, critic_targets,
                                    phi, recursive_catalogue, work_new)

CAPS = {"guards": 100000, "feature_words": 256000, "target_slots": 896,
        "score_words": 1280, "nodes": 320, "risk_atoms": 640,
        "rational_results": 20000, "evaluated_nodes": 640}
BITS = 8192


def meter():
    return {**{k: 0 for k in CAPS}, "phase": "admission",
            "max_bits": 0, "prefix": []}


def charge(w, key, n=1):
    if type(n) is not int or n < 0 or w[key] + n > CAPS[key]:
        raise ValueError("cap:" + key)
    w[key] += n

