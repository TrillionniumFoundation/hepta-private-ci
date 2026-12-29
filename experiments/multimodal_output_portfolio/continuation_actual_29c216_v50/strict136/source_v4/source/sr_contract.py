"""A new saved-record audit; no numerical evaluator or candidate imports."""
from pathlib import Path

PROFILE = 'ndu.samepoint58.Q192.saved-record-audit.v4'
INPUT_SCHEMA = PROFILE + '.input'
KEY = 'ndu-samepoint58-Q192-saved-record-29c21622-v4'
REMOTE = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-samepoint58-Q192-readback-29c21622-v4')
PRODUCER = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-samepoint58-strict-literal-29c21622-v1')
PRODUCER_OUTPUT = PRODUCER / 'first_literal_value_v1'
PRODUCER_SHA = '82bccdbe57ee705f7b1445b051bfa39d090215bb1b68770f86f4baa9b23b9124'
PRODUCER_ZIP_SHA = 'de679e1d27183a09e917124c4cfc022b765b38d9c8bb6a8ae82b450dd9f73fb4'
KERNEL_SHA = 'f3148b9cc90bdf1369cf4383bfbe1637d0dd7cea56e53c495b7b59420562e773'
JOB = '1a2be4db3a1-49c7-c68e'
POINT_JOB = '1a2bd0a8d65-49c7-97b0'
POINT_SHA = '58b6b8de988f271dcb033c8bfeff6691a044492d196bde5658170118dcf19353'
POINT_ARCHIVE_SHA = 'b4fc078cf17a2722508d60fbb348aa6ef3edba90497e5fa2eb47ba436b262bda'
ARCHIVE_PIN = {'bytes': 20106016, 'sha256': '79789c8ece07ae2b8cdcade044e0051fbf58643e094993861c1d3c0945304b2d'}
ARCHIVE_MEMBERS = 1024
PYTHON = '/home/qian-qi/HeptaRuntimeTasks/ndu-desktop-projection-29c21622-v4/shared_environment_v1/venv/bin/python'
Q = 192
COLUMNS = ('J_raw', 'J_normalized', 'H_T', 'H_I', 'H_A', 'H_V')
NODE_KEYS = ('stop',) + tuple('paid:%d:%s' % (m, s) for m in range(4) for s in ('-', '+'))
COUNTS = {'exp_intervals': 260, 'exp_points': 520, 'log_intervals': 96,
          'log_points': 192, 'ln2_series': 1, 'cubic_intervals': 8,
          'cubic_endpoint_steps': 3104, 'endpoint_rows': 2, 'endpoint_contexts': 6,
          'endpoint_C0': 8, 'ce_cells': 48, 'terminal_nodes': 18}
WORK, CLOSE, TOTAL, NORMAL = 600, 120, 720, 780
CPU = (240, 300)
AS_CAP = 1536 << 20
FILE_CAP, COPY_CAP, CHECK_CAP, ZIP_CAP = 32 << 20, 48 << 20, 16 << 20, 64 << 20
READ_CAP, MEMBER_CAP, EXPANDED_CAP = 1 << 30, 16 << 20, 32 << 20


def normal_request(source_sha, input_sha):
    return {'host': 'desktop', 'executable': PYTHON,
            'args': ['-I', '-B', '-u', str(REMOTE / 'source_package/ENTRY.py'),
                     '--source-sha', source_sha, '--input', str(REMOTE / 'INPUT.json'),
                     '--input-sha', input_sha, '--output', str(REMOTE / 'first_saved_v4')],
            'cwd': str(REMOTE), 'idempotency_key': KEY, 'timeout_seconds': NORMAL,
            'cpu_quota_percent': 100, 'memory_max_bytes': 2 << 30, 'nice': 15,
            'env': {'OMP_NUM_THREADS': '1', 'OPENBLAS_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1'}}
