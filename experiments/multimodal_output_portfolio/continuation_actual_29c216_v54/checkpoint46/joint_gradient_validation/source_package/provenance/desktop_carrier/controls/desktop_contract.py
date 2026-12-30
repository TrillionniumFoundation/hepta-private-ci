"""One fixed desktop namespace; no runtime discovery or scientific retry."""
from pathlib import Path

PROFILE = 'ndu.nonzero-beta-implicit.desktop.v1'
KEY = 'ndu-nonzero-beta-implicit-desktop-29c21622-v1'
HOST = 'desktop'
ROOT = Path('/home/qian-qi/HeptaRuntimeTasks') / KEY
SOURCE = ROOT / 'source_package'
INPUTS = ROOT / 'inputs'
OUTPUTS = {'producer': ROOT / 'first_producer_v1', 'saved': ROOT / 'first_saved_v1'}
PARENT_MF = '7afe3f2ea1ef4c14ec57c34a0d151e988e07d57e2a620c0c3d824fa87abdac49'
PARENT_KEY = 'ndu-nonzero-beta-implicit-value-colab-29c21622-v1'
HISTORY_PINS = {
    'execute': {'bytes': 18270, 'sha256': '90cb62e9d32231126588462e4cce30342d705d2ce23a195b8555446b44e0f4f0'},
    'inspect': {'bytes': 18528, 'sha256': 'd43696cb5ab6512ec492a97ddf763376b0168678f47d64eb59c27c8aaa2aa460'},
}
SPEC_PIN = {'bytes': 1483, 'sha256': '8cc7f43fff6572c6cc5850b0fbb23c0b619143fdb3e2bebc8f2c1e181a0d6d0d'}
EXACT_MATH = {
    'math_source/iv_model.py': ('source/iv_model.py', 1917, '8f0c76d58cfe30d0df99c175152b7da821d71f5435a32268a2b1023b2f630fc6'),
    'math_source/iv_producer.py': ('source/iv_producer.py', 8416, 'aa7787963a93ed9e315d6090742d4b68d5c807211bd228c25ed9f1e416e2bc56'),
    'math_source/ivr_atoms.py': ('saved/ivr_atoms.py', 9745, 'a68f9518739b68e832807426bf4bbe9076ce7fbc597fa43835857cb3f4540e53'),
    'math_source/ivr_negative.py': ('saved/ivr_negative.py', 3729, '205087df4a6477a4f2669e4e0b2479f66ea21a0cf43ccf5eade7b4fb1685ca24'),
    'math_source/ivr_main.py': ('saved/ivr_main.py', 7807, 'dde66accc2e2ad06de7f3ab4c8b33c9ce1d8701b5f0c1579b59a8b98701e2941'),
}
MATH_NAMES = ('INITIAL_ROOTS.json', 'EXP_TERMS.json', 'INVERSE_TRANSCRIPTS.jsonl',
              'VALUE_ENDPOINTS.json', 'PROOF_CHECKS.json', 'RESULT.json')
MATH_CAPS = dict(zip(MATH_NAMES, (16 << 10, 128 << 10, 512 << 10,
                                64 << 10, 32 << 10, 32 << 10)))
ARCHIVE_CAPS = {'producer': 7 << 18, 'saved': 4 << 20}
SOURCE_CAP = 384 << 10
SOURCE_FILES_CAP = 96
SOURCE_FILE_CAP = 128 << 10
NORMAL_CAP = 64 << 10
INPUT_CAP = 16 << 10
REVIEW_CAP = 16 << 10
HISTORY_CAP = 64 << 10
LOG_CAP = 64 << 10
ACTUAL_CAPS = {'normal': 64 << 10, 'start': 64 << 10, 'status': 64 << 10,
               'logs': 128 << 10, 'report': 64 << 10, 'receipt': 16 << 10,
               'root_admission': 32 << 10}
RESOURCE_SPEC = {
    'per_phase_work_seconds': 120, 'close_seconds': 60, 'absolute_seconds': 180,
    'cpu_soft_hard_seconds': [90, 120], 'address_space_bytes': 256 << 20,
    'regular_file_bytes': 4 << 20, 'open_files': 64, 'core_bytes': 0,
    'one_affinity_CPU': True, 'minimum_nice': 15,
    'H_timeout_seconds': 210, 'H_memory_max_bytes': 512 << 20,
    'H_cpu_quota_percent': 100,
    'producer_archive_bytes': 7 << 18, 'saved_archive_bytes': 4 << 20,
    'source_total_bytes': SOURCE_CAP, 'source_files': SOURCE_FILES_CAP,
    'scientific_retries': 0, 'new_grid_or_Euler_steps': 0,
}
ROOT_FLAGS = (
    'complete_new_source_reviewed', 'five_original_math_modules_byte_equal',
    'desktop_resource_profile_approved', 'old_colab_unknown_not_replayed',
    'old_sixteen_HOLD_records_preserved',
)


def normal(role, source_manifest, stdin):
    return {'host': HOST, 'executable': '/usr/bin/python3',
        'args': ['-I', '-S', '-B', '-u', str(SOURCE / 'HOST_RUN.py'), '--role', role,
                 '--source-manifest', source_manifest],
        'cwd': str(ROOT), 'stdin': stdin, 'timeout_seconds': 210,
        'cpu_quota_percent': 100, 'memory_max_bytes': 512 << 20, 'nice': 15,
        'idempotency_key': KEY + '-' + role + '-once-v1'}


def actual_paths():
    return {
        'archive': OUTPUTS['producer'] / 'ORIGINALS.zip',
        'report': OUTPUTS['producer'] / 'ARCHIVE_REPORT.json',
        'receipt': OUTPUTS['producer'] / 'RECEIPT.json',
        'normal': INPUTS / 'PRODUCER_NORMAL.original.json',
        'start': INPUTS / 'PRODUCER_START.original.json',
        'status': INPUTS / 'PRODUCER_STATUS.original.json',
        'logs': INPUTS / 'PRODUCER_LOGS.original.json',
        'root_admission': INPUTS / 'ROOT_PRODUCER_COLLECTION_ADMISSION.json',
    }
