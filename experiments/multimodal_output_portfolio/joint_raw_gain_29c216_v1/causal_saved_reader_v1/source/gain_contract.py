"""Independent source-only MM4 raw-flow qualification; no clock-rate claim."""
PROFILE = 'ndu.mm4.joint-raw-gain.flow-qualification.v1'
KEY = 'ndu-joint-raw-gain-first-29c21622-v1'
PAIRED_SOURCE = 'aed075ee31475f603c4fad3d3669e054fc97183d0a8dca43ef5ba4021ab2dbbe'
SHAPES = ((64, 257), (3072,), (16000,), (12288,))
STATE_SHAPES = ((1, 8), (1, 8, 40), (1, 8, 8), (1, 8))
STATE_NAMES = ('boundary', 'active', 'age', 'escape')
SELECTED_COUNTS = (4, 768, 8000, 6144)
RAW_WIDTHS = (376, 768, 8000, 6144)
GENERATOR_NAMES = ('T_weight', 'T_bias', 'I_weight', 'I_bias',
                   'A_weight', 'A_bias', 'V_weight', 'V_bias')
GAIN_CENTER = (1.0/8.0, 3.0/16.0, 1.0/4.0, 7.0/16.0)
DURATION = 1.0
STEP = 2.0 ** -15
DIRECTION_SCALE = 2.0 ** -6
FD_ATOL = 2.0 ** -18
FD_RTOL = 2.0 ** -8
GROUPS = ('generator', 'gain', 'physical', 'raw')
CASES = ('center', 'zero_gain') + tuple(g + suffix for g in GROUPS for suffix in ('_minus', '_plus'))
ROWS = 2
MATH_WALL, CLOSE_WALL, TOTAL_WALL = 480, 60, 540
CPU = (500, 540)
ADDRESS_SPACE = 3 << 30
EVIDENCE_CAP = 240 << 20
ARCHIVE_CAP = 288 << 20
SOURCE_CAP = 16 << 20
FILE_CAP = 32 << 20
META_CAP = 16 << 20
RUN_META_CAP = 8 << 20
ARCHIVE_REPORT_CAP = 7 << 20
RECEIPT_CAP = 1 << 20
RAW_CAP = 232 << 20
STENCIL_NODE_CAP = 32 << 20
SKELETON_NODE_CAP = 16 << 20
SELECTED_NPY_CAP = 14 << 20
BASELINE_VM_CAP = 1 << 30
MAX_ENTRIES = 2048
MAX_FILES = 24000
FREE_DISK = 1 << 30
LOG_CAP = 1 << 20
WORK_KEYS = ('candidate_blocks', 'text_selected_slots', 'numeric_selected_coordinates',
             'candidate_multiply', 'candidate_add', 'candidate_tanh',
             'gain_multiply', 'gain_exp', 'gain_expm1', 'flow_multiply', 'flow_add',
             'flow_tanh', 'candidate_vjp', 'readout_vjp')


def work(**items):
    if set(items) - set(WORK_KEYS) or any(type(v) is not int or v < 0 for v in items.values()):
        raise ValueError('Explicit nonnegative whole-operator work vector')
    return {name: items.get(name, 0) for name in WORK_KEYS}


def forward_work():
    # Every actual old candidate, including its unused candidate tanh, is paid.
    return work(candidate_blocks=4, text_selected_slots=4,
        numeric_selected_coordinates=14912,
        candidate_multiply=1598*4+19*14912,
        candidate_add=1598*4+20*14912, candidate_tanh=14912,
        gain_multiply=4, gain_exp=4, gain_expm1=4,
        flow_multiply=15288, flow_add=2*15288, flow_tanh=14912)


def reverse_work():
    return work(candidate_vjp=4, readout_vjp=1)


def reserve(remaining, charge):
    if type(remaining) is not dict or set(remaining) != set(WORK_KEYS):
        raise ValueError('Complete real remaining work budget')
    before = work(**remaining); charge = work(**charge)
    if any(before[k] < charge[k] for k in WORK_KEYS):
        raise ValueError('Insufficient whole-candidate budget before any candidate')
    return {k: before[k] - charge[k] for k in WORK_KEYS}


def resource_contract():
    return {'wall_seconds': {'math': MATH_WALL, 'close': CLOSE_WALL, 'absolute_total': TOTAL_WALL},
        'cpu_soft_hard': list(CPU), 'address_space_bytes': ADDRESS_SPACE,
        'complete_evidence_bytes': EVIDENCE_CAP+META_CAP, 'typed_evidence_subcap':EVIDENCE_CAP,
        'control_metadata_subcap':META_CAP, 'archive_bytes': ARCHIVE_CAP,
        'control_partition': {'inside_run':RUN_META_CAP,'archive_report':ARCHIVE_REPORT_CAP,'receipt':RECEIPT_CAP},
        'unique_raw_blob_bytes': RAW_CAP, 'free_disk_before_entry': FREE_DISK,
        'unique_stencil_node_bytes':STENCIL_NODE_CAP,'unique_skeleton_node_bytes':SKELETON_NODE_CAP,
        'selected_original_NPY_member_bytes':SELECTED_NPY_CAP,'pre_input_virtual_memory_bytes':BASELINE_VM_CAP,
        'max_log_bytes_per_stream': LOG_CAP,
        'all_caps_are_limits_not_measured_consumption': True,
        'cloud_public600_or_private96_artifact_admitted': False, 'no_automatic_retry': True}


def qualification_matrix():
    return {'cases': CASES, 'rows': ROWS, 'joint_forwards': 20,
        'primitive_candidate_blocks': 80, 'warmup_candidate_blocks': 10,
        'warmup_ticks': 32, 'center_vjp': 2, 'candidate_vjp': 8,
        'physical_endpoint_new_compositions': 4, 'warmup_compositions': 4,
        'fresh_encoder_calls': 0, 'native_calls': 0, 'new_target_reads': 0,
        'authorized_public_observation_decodes': 8,
        'hard_serializer_calls': 0, 'hard_quality_scores': 0,
        'step': STEP, 'atol': FD_ATOL, 'rtol': FD_RTOL,
        'candidate_cost_is_independent_of_gain': True}
