"""One nonzero recursive saved-fit successor. All I/O is caller-owned.
One new fixed teacher, one200-update critic, actual quantized fit-table audit.
No encoder/task/P replay, calibration/test or production adoption.
"""
import json
import struct
from fractions import Fraction
from english_pair_math import (ACTIONS, HISTORIES, Q24, Q32, canonical, controls,
                               legal, need, nominal_budget, pin)
from english_pair_reference import critic_fit, key
from english_pair_fit import critic_projections, critic_scores
from english_recursive_saved_bridge import prepare_fit_problem, audited_actor
from english_pair_recursive import OBJECTIVE
from english_critic_conditioned import fit_matrix
from english_critic_certificates import quantization_certificate, teacher_rounding_certificate

FIXED_RECORDS = (
    "FIT_ACQUISITION.json", "FIT_P_STATES.json", "FIT_TEACHER_LEARNED_P.json",
    "FIT_TEACHER_P0.json", "PREFERENCE_Q32.json", "TASK_HEAD_left.json",
    "TASK_HEAD_right.json", "TRAINED_BUNDLE.json", "TRAIN_CRITIC.json", "CRITIC_Q24.json",
    "DATA_MANIFEST.json", "FIT_TASK_SCORES.json")
PACKETS = tuple("ENCODE_" + str(i).zfill(4) + "_PACKET.json" for i in range(256))
NAMES = FIXED_RECORDS + ("fit.owner_inputs.jsonl", "fit.outcomes.jsonl") + PACKETS


