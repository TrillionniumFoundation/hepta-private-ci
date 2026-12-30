"""Read current inherited limits only; no parser, old replay, or setrlimit calls."""
import json
import os
from pathlib import Path
import resource
import sys
import time

KNOWN_HISTORICAL_REPLAY_PREPARATION = True
names = ['RLIMIT_AS', 'RLIMIT_CPU', 'RLIMIT_NOFILE', 'RLIMIT_CORE', 'RLIMIT_FSIZE']
limits = {name: list(resource.getrlimit(getattr(resource, name))) for name in names}
group = next(line[3:] for line in Path('/proc/self/cgroup').read_text().splitlines()
             if line.startswith('0::'))
cgroup_root = Path('/sys/fs/cgroup') / group.lstrip('/')
record = {
    'schema': 'hepta.native-parser.current-inherited-limits-readonly.v1',
    'at_unix_ns': time.time_ns(), 'known_historical_replay_preparation': True,
    'original_failed_process_limits_reconstructed': False,
    'current_fresh_process_snapshot_only': True,
    'getrlimit_pairs_soft_hard': limits, 'RLIM_INFINITY_value': resource.RLIM_INFINITY,
    'proc_self_limits': Path('/proc/self/limits').read_text(),
    'cgroup': {name: (cgroup_root / name).read_text().strip()
               for name in ['memory.max', 'memory.peak', 'memory.events', 'cpu.max']},
    'nice': os.getpriority(os.PRIO_PROCESS, 0),
    'CPU_affinity_count_before_harness': len(os.sched_getaffinity(0)),
    'python': sys.version, 'setrlimit_calls': 0, 'parser_calls': 0,
    'runtime_started': False, 'native_patch_calls': 0, 'HIA_ABI_calls': 0,
    'restore_calls': 0, 'model_calls': 0, 'files_written_by_this_script': 0
}
print(json.dumps(record, sort_keys=True, separators=(',', ':')))
