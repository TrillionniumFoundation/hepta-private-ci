"""Fixed, new interval-evaluation profile. No work is performed at import."""
SCHEMA = 'ndu.portable-strict-word-values.v1'
KEY = 'ndu-portable-strict-word-values-29c21622-v1r1'
Q = 192
EXP_TERMS = 128
EXP_SQUARINGS = 6
LOG_TERMS = 128
ROOT_STEPS = 192
INTEGER_BITS = 4096
ENDPOINT_BITS = 384
MAX_OPS = 24000000
MATH_SECONDS = 480
CLOSE_SECONDS = 60
TOTAL_SECONDS = 540
CPU_LIMIT = (500, 540)
AS_LIMIT = 512 * 1024**2
FREE_DISK = 512 * 1024**2
SOURCE_CAP = 2 * 1024**2
SELECTED_CAP = 6 * 1024**2
ROW_CAP = 640 * 1024
TERMINAL_CAP = 160 * 1024
CONTEXT_CAP = 512 * 1024
RECORDS_CAP = 80 * 1024**2
EVIDENCE_CAP = 96 * 1024**2
ARCHIVE_CAP = 112 * 1024**2
SMALL_CAP = 1024**2
MAX_RECORDS = 400
EXPECTED = {'rows': 96, 'terminal_tables': 48, 'nodes': 2016,
            'decisions': 480, 'cubic_intervals': 1920,
            'cubic_endpoint_steps': 737280, 'exp_intervals': 8400,
            'exp_points': 16800, 'log_intervals': 1160,
            'log_points': 2320, 'ln2_series': 1, 'contexts': 4}
PHASES = ('initial', 'after_fixed_step_16')
ARM = 'raw_aware'

def declaration():
    return {'schema': SCHEMA, 'key': KEY, 'arm': ARM, 'phases': PHASES,
            'split': 'original 48 even-parity training contexts',
            'word_real_cubic_coefficient': 'RN-even-binary64(1 + rho_word)',
            'hard_reference': 'saved hard-net binary64 words; exact Fraction sources separate',
            'precision_bits': Q, 'exp_terms': EXP_TERMS,
            'exp_squarings': EXP_SQUARINGS, 'log_terms': LOG_TERMS,
            'root_endpoint_steps': ROOT_STEPS, 'integer_bit_cap': INTEGER_BITS,
            'endpoint_bit_cap': ENDPOINT_BITS, 'interval_operation_cap': MAX_OPS,
            'expected_success_counts': EXPECTED,
            'resources': {'math_wall': MATH_SECONDS, 'closing_wall': CLOSE_SECONDS,
                          'total_wall': TOTAL_SECONDS, 'cpu': CPU_LIMIT,
                          'address_space': AS_LIMIT, 'free_disk_required': FREE_DISK,
                          'records': RECORDS_CAP, 'evidence': EVIDENCE_CAP,
                          'archive': ARCHIVE_CAP},
            'durability': 'complete terminal-table, row, context and admission calls; internal primitive returns retained in the same bounded call trace',
            'new_interval_numerical_evaluation': True,
            'model_training_or_FD': False, 'automatic_retry_or_adoption': False,
            'host_selection_and_launch_are_external': True}
