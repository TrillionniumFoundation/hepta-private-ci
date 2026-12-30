"""Small arithmetic-only, two-invocation desktop profile. No model runtime."""
from pathlib import Path

PROFILE = 'ndu.dynamic-share.saved-arithmetic.desktop.v1'
KEY = 'ndu-dynamic-share-gradient-arithmetic-29c21622-v1'
ROOT = Path('/home/qian-qi/HeptaRuntimeTasks') / KEY
SOURCE = ROOT / 'source_package'
INPUTS = ROOT / 'inputs'
OUTPUTS = {role: ROOT / ('first_' + role + '_v1') for role in ('producer', 'saved')}
SOURCE_SCHEMA = 'ndu.dynamic-share.gradient.source-manifest.v1'
MATH_PROFILE = 'ndu.dynamic-share.real-conditional-gradient.v1'
MATH_PARENT = '217adea49c0e4a16f896bcb8791b58695735ba8385982d85d0069579dedd10b1'
FILE_CAP = 32 << 20
ARCHIVE_CAP = 96 << 20
TOTAL_CAP = 92 << 20
SOURCE_CAP = 2 << 20
SOURCE_FILE_CAP = 256 << 10
SOURCE_FILES = 128
LOG_CAP = 64 << 10
ROOT_FLAGS = ('complete_source_reviewed', 'whole_arithmetic_reader_reviewed',
              'input_bytes_and_scope_reviewed', 'finite_resource_profile_approved')
RESOURCES = {'work_seconds': 120, 'close_seconds': 60, 'absolute_seconds': 180,
    'cpu_soft_hard_seconds': [90, 120], 'address_space_bytes': 1 << 30,
    'file_size_bytes': 128 << 20, 'open_files': 64, 'core_bytes': 0,
    'one_affinity_cpu': True, 'minimum_nice': 15,
    'H_timeout_seconds': 210, 'H_memory_max_bytes': 1536 << 20,
    'H_cpu_quota_percent': 100, 'archive_bytes': ARCHIVE_CAP,
    'all_uncompressed_output_bytes': TOTAL_CAP, 'regular_output_files': 64,
    'source_files': SOURCE_FILES, 'source_bytes': SOURCE_CAP,
    'model_native_codec_calls': 0, 'scientific_retries': 0}


def normal(role, manifest, stdin):
    return {'host': 'desktop', 'executable': '/usr/bin/python3',
        'args': ['-I', '-S', '-B', '-u', str(SOURCE / 'HOST_RUN.py'),
                 '--role', role, '--source-manifest', manifest],
        'cwd': str(ROOT), 'stdin': stdin, 'timeout_seconds': 210,
        'cpu_quota_percent': 100, 'memory_max_bytes': 1536 << 20, 'nice': 15,
        'idempotency_key': KEY + '-' + role + '-once-v1'}
