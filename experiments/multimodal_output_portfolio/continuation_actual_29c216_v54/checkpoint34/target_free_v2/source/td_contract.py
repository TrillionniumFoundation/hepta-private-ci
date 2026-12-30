"""A new, unexecuted saved-value diagnostic. No producer module is imported."""
from fractions import Fraction as F

PROFILE = 'ndu.joint.target-free.saved-diagnostics.fixed-mu.v2'
KEY = 'ndu-joint-target-free-saved-diagnostics-29c21622-v2'
ROOT = '/data/HeptaRuntimeTasks/' + KEY
SOURCE_ROOT = ROOT + '/source_package'
OUTPUT = ROOT + '/first_diagnostic_v2'
PARENT_ROOT = '/data/HeptaRuntimeTasks/ndu-encoder-joint-initial-shared-W-29c21622-v1/source_package'
PARENT_MANIFEST = 'f4cb89f7522f49060332c1ef4b922f842409444d7af86f7917549a2a9476a3ca'
PARENT_ZIP = {'bytes':4977410,'sha256':'7030b4852ad4fbd5f9283049c88a2c527c46e00f04f7205f6da9b476a22ae85b'}
CP31_THEORY = '2c273b4289b8dbfd1c2d993ff5126e9f02b7b51c2bd932ad526fd036f4bb50de'
ACTIONS = ('stop','flow','reset')
ENDPOINTS = ('current','trial0','trial1')
P, CASH, ALPHA = F(1,2000), F(1,16), F(5,4)
FLOW_H, FLOW_BETA = F(1,4), F(1,2)
INITIAL_H, INITIAL_BETA = F(1,2), F(1,4)
BOX = (F(-1,16),F(1))
BITS, INTEGER_BITS = 96, 16384
MAX_NODES_PER_ROW, MAX_ROWS, MAX_FLOW_PER_ROW = 62, 6, 14
MAX_POINTS = 1024
MAX_BASE_POINTS, MAX_EXTENSION_POINTS, MAX_STRUCTURAL_POINTS = 864, 28, 892
MAX_POLICY_NODES, MAX_POLICY_MARGINS = 744, 1488
MAX_POLICY_LINKS, MAX_POLICY_COMPARISONS = 732, 4096
MAX_EXTENSION_ARITHMETIC, MAX_ADDITIONAL_ARITHMETIC = 741, 2229
MAX_ACCOUNTED_OPERATIONS = 2000000
MAX_OBSERVATION_BYTES, MAX_ALL_OBSERVATION_BYTES = 4 << 20, 1 << 30
MAX_PREDICTION_BYTES = 16 << 20
VISIBLE = ('feature15_mask','feature15_accounts_mask','current_state_accounts_history_mask')
WORK, CLOSE, TOTAL, NORMAL = 14400,1800,16200,16500
ADDRESS_SPACE, NORMAL_MEMORY = 6 << 30, 8 << 30
ROOT_FLAGS = (
    'new_source_and_all_parent_saved_modules_reviewed',
    'actual_producer_normal_and_complete_original_paths_reviewed',
    'full_legal_action_graph_not_selected_policy_only_reviewed',
    'target_exclusion_and_observation_class_reviewed',
    'new_finite_interval_arithmetic_and_draft_scope_authorized',
    'fixed_mu_and_shared_ABC_posthoc_scope_reviewed',
    'selected_policy_optimality_table_scope_reviewed',
    'current_resources_and_create_only_key_reconciled',
)


def need(condition, message):
    if not condition:
        raise ValueError(message)


def resources():
    return {'work_wall':WORK,'closing_wall':CLOSE,'absolute_total_wall':TOTAL,
        'normal_wall':NORMAL,'cpu_soft_hard':[15300,16200],
        'address_space':ADDRESS_SPACE,'normal_memory':NORMAL_MEMORY,
        'single_cpu':True,'nice':15,'minimum_free_disk':7 << 30,
        'archive_cap':35 << 30,'member_cap':128 << 20,'output_cap':3 << 30,
        'max_new_risk_points':MAX_POINTS,'max_accounted_enclosure_operations':MAX_ACCOUNTED_OPERATIONS,
        'max_structural_risk_points':MAX_STRUCTURAL_POINTS,
        'max_policy_status_nodes':MAX_POLICY_NODES,'max_policy_status_margin_differences':MAX_POLICY_MARGINS,
        'max_policy_status_selected_child_links':MAX_POLICY_LINKS,
        'max_policy_status_rational_order_comparisons':MAX_POLICY_COMPARISONS,
        'max_additional_accounted_arithmetic_operations':MAX_ADDITIONAL_ARITHMETIC,
        'max_observation_bytes':MAX_ALL_OBSERVATION_BYTES,
        'model_native_codec_target_calls':0,'actual_usage':None,
        'capacity_or_time_sufficiency_proved':False,'automatic_retry':False}
