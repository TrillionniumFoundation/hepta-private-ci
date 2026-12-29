"""Independent saved-view functional route; no live GC capability is restored."""
from pathlib import Path

PROFILE = 'ndu.sampler.actual-saved-GC.three-fixed-routes.v2'
KEY = 'ndu-sampler-retained-gc-three-routes-29c21622-v2'
REMOTE = Path('/home/qian-qi/HeptaRuntimeTasks/' + KEY)
SOURCE = REMOTE / 'source_package'
OUTPUT = REMOTE / 'first_three_routes_v2'
SAMPLER_SHA = '2b7a2ca5079639d29be7957a6ba31e6e997449a9982332f612e7bef98c01f2ed'
POINT_SHA = '58b6b8de988f271dcb033c8bfeff6691a044492d196bde5658170118dcf19353'
POINT_JOB = '1a2bd0a8d65-49c7-97b0'
PACKET = 'd5b3e58e7e560371c82bfde44b0154e457820b210aa151cd6ec75db01fecce90'
PYTHON = '/home/qian-qi/HeptaRuntimeTasks/ndu-desktop-projection-29c21622-v4/shared_environment_v1/venv/bin/python'
KEYS = (('stop',),) + tuple(('paid', m, s) for m in range(4) for s in (-1, 1))
SHAPES = ((64, 257), (3072,), (16000,), (12288,))
STATE_SHAPES = {'boundary': (1, 8), 'active': (1, 8, 40), 'age': (1, 8, 8), 'escape': (1, 8)}
PHASE = 'fresh_f_row0'
# Big endian fixed caller words. These are deterministic cases, not entropy.
CASES = (
    ('stop_first', '00'*16, None, '00'*16, ('stop',), 33),
    ('V_minus_last', 'ff'*16, '00'*16, 'ff'*16, ('paid', 3, -1), 126),
    ('V_plus_mid', 'ff'*16, 'ff'*16, '80'+'00'*15, ('paid', 3, 1), None),
)
COUNTS = {'selected_original_graphs': 21, 'row_views': 1, 'log_laws': 4,
    'event_laws': 1, 'exp_intervals': 287, 'exp_points': 574,
    'log_intervals': 4, 'log_points': 8, 'ln2_series': 4,
    'categorical_draws': 8, 'fixed_word_bytes': 128, 'sampler_records': 608,
    'packet_admit_calls': 1, 'packet_internal_decode_calls': 4,
    'compose_calls': 3, 'serialize_calls': 12, 'output_decode_calls': 12,
    'visible_check_calls': 12, 'codec_recorder_calls': 44,
    'codec_request_return_captures': 88, 'typed_captures': 100, 'payloads': 12,
    'new_generator_calls': 0, 'new_native_calls': 0, 'new_target_calls': 0,
    'system_random_calls': 0, 'new_owner_updates': 0}
# Math.counts has the entire inherited vendor profile, including unused zeros.
# This explicit twelve-key schema is separate from the route/codec call ledger.
MATH_COUNTS = {'exp_intervals': 287, 'exp_points': 574,
    'log_intervals': 4, 'log_points': 8, 'ln2_series': 4,
    'cubic_intervals': 0, 'cubic_endpoint_steps': 0, 'endpoint_rows': 0,
    'endpoint_contexts': 0, 'endpoint_C0': 0, 'ce_cells': 0, 'terminal_nodes': 0}
SOURCE_EVIDENCE_CAP = 96 << 20
TYPED_CAP, JOURNAL_CAP, DATA_CAP, ZIP_CAP = 64 << 20, 24 << 20, 192 << 20, 208 << 20
ROOT_FLAGS = ('source_review_passed', 'original_point_and_selected_scope_admitted',
    'current_numpy_codec_environment_admitted', 'current_resources_admitted',
    'same_key_attempts_reconciled', 'three_fixed_functional_routes_authorized')
