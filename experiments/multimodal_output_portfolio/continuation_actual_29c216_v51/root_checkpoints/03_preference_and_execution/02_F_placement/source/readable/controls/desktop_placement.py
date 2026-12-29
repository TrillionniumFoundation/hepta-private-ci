"""Explicit one-CPU selection from root metadata, never an exclusive lease."""
import os
from pathlib import Path
import time

from desktop_io import canonical, external, need, parse, pin, SHA


def shape(value):
    need(type(value) is dict and set(value) == {'cpu_id', 'observation'},
         'Explicit actual CPU selection and complete observation reference')
    need(type(value['cpu_id']) is int and 0 <= value['cpu_id'] < 4096,
         'Root-selected logical CPU integer, not a row default')
    row = value['observation']
    need(type(row) is dict and set(row) == {'path', 'bytes', 'sha256'}
         and type(row['bytes']) is int and 0 < row['bytes'] <= 1 << 20
         and type(row['sha256']) is str and SHA.fullmatch(row['sha256']),
         'Genuine finite saved placement observation')
    p = Path(row['path'])
    need(p.is_absolute() and str(p) == row['path'] and '..' not in p.parts,
         'Exact original observation path')
    return value


def select(value, source_sha, allowed, check):
    shape(value)
    raw = external(value['observation'], 1 << 20, check)
    observed = parse(raw)
    need(observed['schema'] == 'ndu.encoder.cpu-placement-observation.v2'
         and observed['source_manifest_sha256'] == source_sha
         and observed['passed'] is True and observed['model_calls'] == 0,
         'Actual source-bound read-only placement observation')
    cpu = value['cpu_id']
    need(cpu in allowed and cpu in observed['allowed_affinity']
         and str(cpu) in observed['cpu_deltas']
         and observed['cpu_deltas'][str(cpu)]['valid_nonnegative_counter_delta'] is True,
         'Chosen CPU is allowed and has a valid actual sampling-window delta')
    os.sched_setaffinity(0, {cpu})
    need(sorted(os.sched_getaffinity(0)) == [cpu], 'Actual one-CPU affinity before source/model work')
    return {'schema': 'ndu.encoder.actual-placement.v2', 'selected_cpu': cpu,
        'observation_original': raw.decode('utf-8'), 'observation_identity': pin(raw),
        'sampled_cpu_delta': observed['cpu_deltas'][str(cpu)],
        'observation_age_seconds': time.time() - observed['sample_end_wall_unix_ns'] / 1e9,
        'actual_allowed_before': list(allowed), 'actual_affinity': [cpu],
        'exclusive_or_still_idle_claimed': False,
        'observation_normal_independently_admitted_here': False}
