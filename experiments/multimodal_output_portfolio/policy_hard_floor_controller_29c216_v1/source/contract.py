"""New execution/retention contract. Original mathematical protocol is unchanged."""
PROFILE = 'ndu.portable-hard-floor.saved-word.v1'
KEY = 'ndu-portable-hard-floor-29c21622-v1-first'
ARMS = ('coarse', 'raw_aware')
PARAMETERS = 115
TRAIN_ROWS = 48
VALIDATION_ROWS = 48
ITERATIONS = 16
TRIALS = 2
ARMIJO = 0.25
MAX_STEP = 1.0 / 16.0
REFERENCE_LJ = 90.0
REFERENCE_LH = 50.0
VALIDATION_PATTERNS = (1, 2, 4, 7, 8, 11, 13, 14)
VALIDATION_COUNTS = ((2,2,0,0),(2,0,2,0),(2,0,0,2),
                     (0,2,2,0),(0,2,0,2),(0,0,2,2))
FIXED_SCHEDULE = (0,)
MATH_SECONDS = 2400
CLOSING_SECONDS = 600
TOTAL_SECONDS = 3000
CPU_LIMIT = (2600, 3000)
ADDRESS_SPACE = 768 * 1024**2
DISK_MINIMUM = 768 * 1024**2
RECORDS_CAP = 256 * 1024**2
INDEX_CAP = 4 * 1024**2
EVIDENCE_CAP = 272 * 1024**2
ARCHIVE_CAP = 276 * 1024**2
ARTIFACT_CAP = 280 * 1024**2
META_CAP = 1024**2
SOURCE_CAP = 4 * 1024**2
MEMBER_CAP = 128
SNAPSHOT_CAP = 128
SNAPSHOT_BYTES = 256 * 1024
# Every request/return has its own complete header+original-word frame bound.
# Counts are maxima, not promised measurements. A legitimate HOLD uses fewer.
CALL_CAPS = {
 'public.training_row': (48, 2048, 8192),
 'public.validation_row': (48, 2048, 8192),
 'actor.row_forward': (5184, 2048, 10240),
 'actor.row_reverse': (1536, 1024, 12288),
 'actor.hard_path_metrics': (5184, 1024, 12288),
 'actor.hard_policy_gradient': (1536, 2048, 12288),
 'actor.ndu_context': (108, 16384, 8192),
 'actor.hard_context': (108, 16384, 8192),
 'batch.commit': (108, 16384, 32768),
 'control.strict_common_direction': (32, 4096, 16384),
 'control.candidate_gate': (64, 4096, 8192),
 'qualification.initial_FD': (8, 2048, 8192),
 'baseline.preentry_stop': (48, 2048, 8192),
 'baseline.fixed_schedule': (48, 2048, 8192),
 'baseline.context': (2, 16384, 8192),
}
MAX_CALLS = 14062
MAX_FRAMES = 2 * MAX_CALLS + SNAPSHOT_CAP
INHERITED = {
 'model.py': 'c697121791b6094275f9d13f70520231335bd01c03d0304448128867e91edac6',
 'protocol.py': '65139ae1e02a301fe5f8da76ec60bb6213f90f7ca969fb047db78406a02983c5',
 'records.py': '3929394b81dcab8797a2bfae32acb670976e230d120fa59c0b126587fa955b0a',
 'action_portfolio_solver.py': 'a16b6bfa2ed67e5ad7f1ac817e13dc142d06a470c6c113122659dab95226bbbf',
}

def declaration():
    return {'profile': PROFILE, 'key': KEY, 'arms': ARMS,
            'parameters': PARAMETERS, 'iterations': ITERATIONS, 'trials': TRIALS,
            'direction': 'sum of individually normalized NDU and hard gradients, common scaling',
            'second_step': 'min(first/2, .75*gdot/(90*d2), hdot/(50*d2)); h=0 uses first/2',
            'Hessian_constants_scope': 'reachable fixed-terminal exact-real reference only; not F64 bounds',
            'metric_guarantee': 'saved binary64 comparisons only, not real/IEEE interval proof',
            'training_rows': TRAIN_ROWS, 'validation_rows': VALIDATION_ROWS,
            'validation_patterns': VALIDATION_PATTERNS, 'validation_counts': VALIDATION_COUNTS,
            'validation_input_bits_already_seen': True,
            'some_validation_successor_raw_already_seen': True,
            'validation_never_selects_owner': True,
            'fixed_schedule': FIXED_SCHEDULE, 'new_DP_calls': 0,
            'no_network_native_external_model_private_target': True,
            'caps': CALL_CAPS, 'max_calls': MAX_CALLS, 'max_frames': MAX_FRAMES,
            'resources': {'math_seconds': MATH_SECONDS, 'closing_seconds': CLOSING_SECONDS,
                          'total_seconds': TOTAL_SECONDS, 'cpu': CPU_LIMIT,
                          'address_space': ADDRESS_SPACE, 'disk_minimum': DISK_MINIMUM,
                          'records': RECORDS_CAP, 'index': INDEX_CAP,
                          'evidence': EVIDENCE_CAP, 'archive': ARCHIVE_CAP,
                          'artifacts': ARTIFACT_CAP},
            'not_compatible_with_old_540s_31MiB_profile': True,
            'automatic_retry': False, 'automatic_deployment': False}
