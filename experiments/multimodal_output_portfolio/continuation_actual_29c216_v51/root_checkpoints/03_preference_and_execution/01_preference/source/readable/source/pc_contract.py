"""Fixed two new saved-word preference cuts; no numerical work at import."""
KEY = 'ndu-state-preference-two-cut-29c21622-v1'
ROOT = '/home/qian-qi/HeptaRuntimeTasks/' + KEY
SOURCE = ROOT + '/source_package'
OUTPUT = ROOT + '/first_two_cuts_v1'
PROFILE = 'ndu.state-preference.two-saved-cuts.v1'
METHOD_SHA = '47ea4e53404f6c8d3a827801eda56377bcf675fe928999fe63b04e68a2785aa9'
KERNEL_SHA = 'f3148b9cc90bdf1369cf4383bfbe1637d0dd7cea56e53c495b7b59420562e773'
HISTORY_SOURCE = 'f02829671e469950e297eacb14a3b633a6dc381ec0951fa13f0913e30cc7e877'
BASELINE = {'bytes': 12530, 'sha256': 'b3c8001c7a548eb4360294384cc88f3747ab8ad943b3c10965cd6facd71d86a0'}
TRIAL = {'bytes': 12511, 'sha256': '03789da4495c570ea67c4b0c1db5e1b33a8ba4c65b0e2e6cfc73e4292e4831d7'}
CUTS = ('trial_controls_baseline_hard_baseline_preference',
        'trial_controls_trial_hard_baseline_preference')
CORNERS = ('baseline', 'trial_control_baseline_hard', 'trial_actual')
COLUMNS = ('J_raw', 'H_T', 'H_I', 'H_A', 'H_V')
EXPECTED = {'exp_intervals': 260, 'exp_points': 520, 'log_intervals': 96,
    'log_points': 192, 'ln2_series': 1, 'cubic_intervals': 8,
    'cubic_endpoint_steps': 3104, 'endpoint_rows': 2, 'endpoint_contexts': 6,
    'endpoint_C0': 8, 'ce_cells': 48, 'terminal_nodes': 18}
PER_WORK, WORK, CLOSE, TOTAL = 600, 1200, 240, 1440
PER_CPU, CPU_SOFT, CPU_HARD = 480, 960, 1200
AS_BYTES, NORMAL_MEMORY, NORMAL_WALL = 1536 << 20, 2 << 30, 1500
MAX_RECORDS, RECORD_CAP, RECORD_TOTAL = 300, 2 << 20, 320 << 20
META_TOTAL, SOURCE_CAP, ARCHIVE_CAP = 16 << 20, 4 << 20, 660 << 20
FREE_BYTES, MAX_RUN_FILES = 1600 << 20, 800
FLAGS = ('independent_source_and_method_review_completed',
         'fixed_literal_origins_and_original_fees_reviewed',
         'all_three_historical_corner_normals_and_full_archives_reviewed',
         'new_counterfactual_preference_assignment_explicitly_authorized',
         'old_acceptance_and_native_history_remain_unchanged')

def normal(source_sha, binding_path, binding_sha, review_path, review_sha):
    return {'host': 'desktop', 'executable': '/usr/bin/python3',
        'args': ['-I', '-B', '-S', '-u', SOURCE + '/ENTRY.py',
                 '--source-sha', source_sha, '--binding', binding_path,
                 '--binding-sha', binding_sha, '--review', review_path,
                 '--review-sha', review_sha, '--output', OUTPUT],
        'cwd': ROOT, 'idempotency_key': KEY + '-first',
        'timeout_seconds': NORMAL_WALL, 'cpu_quota_percent': 100,
        'memory_max_bytes': NORMAL_MEMORY, 'nice': 15}
