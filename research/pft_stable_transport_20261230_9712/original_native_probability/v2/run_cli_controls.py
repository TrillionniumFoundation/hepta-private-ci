"""Bounded synthetic qualification harness, including lazy imports and nested children."""
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
q = json.load(sys.stdin)
entry = Path(q['entry']); out = Path(q['out_dir']); out.mkdir(parents=True, exist_ok=False)
raw = entry.read_bytes(); assert hashlib.sha256(raw).hexdigest() == q['entry_sha256']
for name in ['OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS']: assert os.environ.get(name) == '1'
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
for kind, ceiling in [(resource.RLIMIT_AS, 536870912), (resource.RLIMIT_CPU, 30), (resource.RLIMIT_FSIZE, 16777216)]:
    old = resource.getrlimit(kind); bound = ceiling if old[1] == resource.RLIM_INFINITY else min(old[1], ceiling)
    resource.setrlimit(kind, (bound, bound))
import io
sys.stdin = io.TextIOWrapper(io.BytesIO(json.dumps({'out_dir': str(out)}).encode()), encoding='utf-8')
started = time.perf_counter(); before = resource.getrusage(resource.RUSAGE_SELF); children_before = resource.getrusage(resource.RUSAGE_CHILDREN); code = 1
try:
    exec(compile(raw, str(entry), 'exec'), {'__name__': '__main__', '__file__': str(entry)})
except SystemExit as exit_signal:
    code = exit_signal.code
finally:
    after = resource.getrusage(resource.RUSAGE_SELF); children_after = resource.getrusage(resource.RUSAGE_CHILDREN)
    result = {'schema': 'hepta.native_probability.cli_outer.v2', 'returncode': code,
              'entry_sha256': q['entry_sha256'], 'scientific_imports_after_limits': True,
              'affinity_cpu_count': len(os.sched_getaffinity(0)), 'address_space_limit_bytes': list(resource.getrlimit(resource.RLIMIT_AS)),
              'wall_seconds': time.perf_counter() - started,
              'self_cpu_user_seconds': after.ru_utime - before.ru_utime,
              'self_cpu_system_seconds': after.ru_stime - before.ru_stime,
              'children_cpu_user_seconds': children_after.ru_utime - children_before.ru_utime,
              'children_cpu_system_seconds': children_after.ru_stime - children_before.ru_stime,
              'self_peak_rss_kib': after.ru_maxrss, 'children_peak_rss_kib': children_after.ru_maxrss,
              'monetary_cost': None, 'scientific_forwards': 0, 'actual_data_audit_executions': 0}
    (out / 'CLI_OUTER_RECEIPT.json').write_text(json.dumps(result, sort_keys=True, indent=2) + '\n')
    print(json.dumps(result))
raise SystemExit(code)
