"""Fixed two-context, complete positive-support keep/omit comparison.

The existing outer authenticates model/data/law/score bytes and numerical Epoch.
All tickets here are deterministic coverage inputs, not claims of random draws.
"""
import hashlib
import struct
import time
import torch
from single_path_support import CAPS, ORDER, Q32, Q52, need, new_work
from single_path_generate import generate, ROUTE_MAC, ROUTE_TICKETS
from single_law_graph import leaf_specs, forced_tickets, mass_for, MASS_DENOMINATOR
from shared_ti_catalog import original_mean
from shared_ti_score import source_scores
from at_q52_control import counts_for_refined_token
from at_profile_control import MODES, PROFILES, REMOVED, ADMISSION_SLOTS, DECISION_SLOTS

CONTEXTS = ((0, 1059), (1, 205))
MAX_CALLS = 1107
EXPECTED_RETURNED = 1102
EXPECTED_MAC = 13392288
EXPORT_CAP = 130000
CHECK_CAP = 1000000
ROOT_COUNTS = (0, Q32, 0)


def new_record():
    return dict(schema="hepta.fixed-at-profile.study.v1", started=False, completed=False,
        passed=False, first_error=None, mismatch_count=0, mismatch_prefix=[],
        calls_started=0, calls_returned=0, expected_rejections=0, calls=[], active_call=None,
        network_reserved={k: 0 for k in CAPS}, network_attempted={k: 0 for k in CAPS},
        network_returned={k: 0 for k in CAPS}, qualification=None, groups=[], boundaries=[], defaults=[],
        negative_cases=[], exports_reserved=0, exports_returned=0,
        checks_reserved=0, hash_bytes=0, initial_input_pins=[], final_input_pins=[],
        mass_rows_reserved=0, mass_factors_reserved=0, ticket_rows_reserved=0,
        ticket_prefix_steps_reserved=0, original_admission_blocks_reserved=0,
        original_admission_record_units_reserved=0,
        full_tree_calls=0, training_updates=0, reverse_calls=0, random_draws=0,
        new_exp_calls=0, conditional_ticket_uniformity=None, physical_cost=None,
        loading_and_residency_cost=None, decoder_cost=None,
        expected=dict(calls=MAX_CALLS, returned=EXPECTED_RETURNED, rejected=5,
