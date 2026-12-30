"""Fixed two-process desktop validation; no cloud identity or hidden discovery."""
from pathlib import Path

PROFILE = 'ndu.joint-gradient.whole-validation.desktop.v1'
KEY = 'ndu-joint-gradient-validation-29c21622-v1'
HOST = 'desktop'
ROOT = Path('/home/qian-qi/HeptaRuntimeTasks') / KEY
SOURCE = ROOT / 'source_package'
INPUTS = ROOT / 'inputs'
OUTPUTS = {'producer': ROOT / 'first_producer_v1', 'saved': ROOT / 'first_saved_v1'}
PARENT_MF = '8cd860734a7916d6ecab40a86a6be08f38075dde56ad225e04f1011471b11486'
PARENT_ZIP = {'bytes': 89902, 'sha256': '4cf21af1dce9f6d24724811d8080b3168101b7596ccc7992a439bbec4432a5ff'}
SPEC_PIN = {'bytes': 3575, 'sha256': '0ff0bf24230353beb6de5102bfc5a31499cd37842fa649f05638e6ed0f44e867'}
LOCAL_PIN = {'bytes': 1938, 'sha256': '51153ad47b7056b2fe312fb3d381a6eab097226ca48050055fc9104f432cbe06'}
EXACT_MATH = {
    'math_source/jg_interval.py': ('source/jg_interval.py', 2493, 'cb4757139f5a42005e7b73d7723fbb1512c4a41e797ba6ab0de863123fa2ed5d'),
    'math_source/jg_reverse.py': ('source/jg_reverse.py', 14373, 'eb8669410a975ed0a1f64a1e0c8d64ac549f1a73043ed3d6e097fb90f9c27d59'),
    'math_source/jg_directional.py': ('source/jg_directional.py', 11394, '172f80214432cc57a61ed61f0f90c189e2e0661f0d671a18bf531026a20fbe84'),
    'math_source/jg_local_interfaces.py': ('source/jg_local_interfaces.py', 4006, '2eede2ed295ece6ef4d9fc65a906ca4b84fdbea685a72f6237dba2da98c6837b'),
}
PRODUCER_IMPORTS = ('jg_directional', 'jg_interval', 'jg_local_interfaces', 'jg_reverse', 'jv_producer')
SAVED_IMPORTS = ('jvr_forward', 'jvr_jvp', 'jvr_local', 'jvr_main', 'jvr_model',
                 'jvr_negative', 'jvr_reverse_fd', 'jvr_words')
MATH_NAMES = ('REFERENCE_RESULT.json', 'CALL_OBSERVER.json', 'JVP_ROOT_WITNESSES.jsonl',
              'JVP_00.json', 'JVP_01.json', 'JVP_02.json', 'JVP_03.json',
              'LOCAL_INTERFACES.json', 'NEGATIVE_MUTATIONS.json', 'RESULT.json')
MATH_CAPS = dict(zip(MATH_NAMES, (32 << 20, 64 << 10, 1 << 20, 1 << 20, 1 << 20, 1 << 20,
                                1 << 20, 128 << 10, 1 << 20, 64 << 10)))
MATH_TOTAL_CAP = 40 << 20
ARCHIVE_CAPS = {'producer': 48 << 20, 'saved': 64 << 20}
SOURCE_CAP = 1 << 20
SOURCE_FILES_CAP = 96
SOURCE_FILE_CAP = 256 << 10
NORMAL_CAP = 64 << 10
INPUT_CAP = 16 << 10
REVIEW_CAP = 16 << 10
LOG_CAP = 64 << 10
CHECKS_CAP = 8 << 20
ACTUAL_CAPS = {'normal': 64 << 10, 'start': 64 << 10, 'status': 64 << 10,
               'logs': 128 << 10, 'report': 64 << 10, 'receipt': 16 << 10,
               'root_admission': 32 << 10}
RESOURCE_SPEC = {
    'per_phase_work_seconds': 120, 'close_seconds': 60, 'absolute_seconds': 180,
    'cpu_soft_hard_seconds': [90, 120], 'address_space_bytes': 512 << 20,
    'regular_file_bytes': 64 << 20, 'open_files': 64, 'core_bytes': 0,
    'one_affinity_CPU': True, 'minimum_nice': 15,
    'H_timeout_seconds': 210, 'H_memory_max_bytes': 1 << 30, 'H_cpu_quota_percent': 100,
    'producer_archive_bytes': 48 << 20, 'saved_archive_bytes': 64 << 20,
    'source_total_bytes': SOURCE_CAP, 'source_files': SOURCE_FILES_CAP,
    'total_output_reservation_bytes': 192 << 20, 'whole_saved_check_records': 12000,
    'scientific_retries': 0, 'original_graph_forward_passes': 17,
    'original_graph_reverse_passes': 1, 'original_raw_moment_JVP_passes': 4,
    'new_model_or_native_calls': 0, 'saved_reader_root_searches': 0,
}
ROOT_FLAGS = ('complete_new_source_reviewed', 'four_parent_math_modules_byte_equal',
              'whole_saved_no_producer_import_reviewed', 'finite_call_and_byte_budgets_reviewed',
              'desktop_resource_profile_approved', 'fixed_mu_and_model_scope_preserved')


def normal(role, source_manifest, stdin):
    return {'host': HOST, 'executable': '/usr/bin/python3',
        'args': ['-I', '-S', '-B', '-u', str(SOURCE / 'HOST_RUN.py'), '--role', role,
                 '--source-manifest', source_manifest],
        'cwd': str(ROOT), 'stdin': stdin, 'timeout_seconds': 210,
        'cpu_quota_percent': 100, 'memory_max_bytes': 1 << 30, 'nice': 15,
        'idempotency_key': KEY + '-' + role + '-once-v1'}


def actual_paths():
    return {'archive': OUTPUTS['producer'] / 'ORIGINALS.zip',
        'report': OUTPUTS['producer'] / 'ARCHIVE_REPORT.json',
        'receipt': OUTPUTS['producer'] / 'RECEIPT.json',
        'normal': INPUTS / 'PRODUCER_NORMAL.original.json',
        'start': INPUTS / 'PRODUCER_START.original.json',
        'status': INPUTS / 'PRODUCER_STATUS.original.json',
        'logs': INPUTS / 'PRODUCER_LOGS.original.json',
        'root_admission': INPUTS / 'ROOT_PRODUCER_COLLECTION_ADMISSION.json'}
