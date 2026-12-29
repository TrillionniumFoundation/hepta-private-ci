"""One fixed saved endpoint and one new exact-digital mathematical evaluation."""
from pathlib import Path

PROFILE = 'ndu.samepoint58.strict-literal-Q192.v1'
INPUT_SCHEMA = PROFILE + '.input'
REMOTE = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-samepoint58-strict-literal-29c21622-v1')
SOURCE = REMOTE / 'source_package'
OUTPUT = REMOTE / 'first_literal_value_v1'
KEY = 'ndu-samepoint58-strict-literal-29c21622-v1-first'
PYTHON = '/home/qian-qi/HeptaRuntimeTasks/ndu-desktop-projection-29c21622-v4/shared_environment_v1/venv/bin/python'
KERNEL_SHA = 'f3148b9cc90bdf1369cf4383bfbe1637d0dd7cea56e53c495b7b59420562e773'
POINT_SHA = '58b6b8de988f271dcb033c8bfeff6691a044492d196bde5658170118dcf19353'
POINT_JOB = '1a2bd0a8d65-49c7-97b0'
LITERAL_COUNTS = {'exp_intervals': 260, 'exp_points': 520,
    'log_intervals': 96, 'log_points': 192, 'ln2_series': 1,
    'cubic_intervals': 8, 'cubic_endpoint_steps': 3104,
    'endpoint_rows': 2, 'endpoint_contexts': 6, 'endpoint_C0': 8,
    'ce_cells': 48, 'terminal_nodes': 18}


def request(source_sha, binding_sha):
    return {'host': 'desktop', 'executable': PYTHON,
        'args': ['-I', '-B', '-u', str(SOURCE / 'ENTRY.py'),
                 '--source-sha', source_sha, '--binding', str(REMOTE / 'BINDING.json'),
                 '--binding-sha', binding_sha, '--output', str(OUTPUT)],
        'cwd': str(REMOTE), 'idempotency_key': KEY, 'timeout_seconds': 780,
        'memory_max_bytes': 2 << 30, 'cpu_quota_percent': 100, 'nice': 15}
