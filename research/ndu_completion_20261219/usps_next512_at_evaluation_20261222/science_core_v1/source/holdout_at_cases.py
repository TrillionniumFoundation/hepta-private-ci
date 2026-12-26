"""Sixteen fixed boundary cases; synthetic dictionaries are not neural outputs."""
import copy
from single_path_support import CAPS, need
from single_law_graph import MASS_DENOMINATOR
from holdout_at_nodes import observed_fixed
from holdout_at_reward import anchor_choice, ARMS
from at_profile_control import counts_for_refined_token, PROFILES, REMOVED
from holdout_at_budget import new_book, begin_context, validate_resume, OUTPUT_NAMESPACE
from holdout_at_study import group_boundary
from holdout_at_restore import restore_complete_prefix
from holdout_at_storage import pack_audit, write_verified
from canonical_reward_math import PROFILE, ratio_record, interval_record
from canonical_reward_compare import compare_contexts, new_compare_work

