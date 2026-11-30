"""One read-only current interpreter observation; no checkpoint computation."""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time

START, CPU = time.monotonic(), time.process_time()
resource.setrlimit(resource.RLIMIT_CPU, (10, 12))
resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
signal.alarm(15)
if not sys.dont_write_bytecode or sys.byteorder != 'little':
    raise RuntimeError('explicit -B and little endian required')
if 0 not in os.sched_getaffinity(0):
    raise RuntimeError('frozen original CPU0 unavailable')
os.sched_setaffinity(0, {0})
for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[name] = '1'


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def write(root, name, obj):
    raw = (json.dumps(obj, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
    with (root / name).open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    if (root / name).read_bytes() != raw:
        raise IOError('whole observation readback')
    return pin(raw)


workspace, out = map(Path, sys.argv[1:])
out.mkdir(exist_ok=False)
source = workspace / 'neuron_audit/fixed_b_ndu_ray_actual/reference/fresh_io.py'
reader = workspace / 'root/archived_originals/original_all170/numerical/mxcsr.so'
old = workspace / 'neuron_audit/fixed_b_ndu_ray_actual_20261130_v1/fit_53/owner/science/NUMERIC_BEFORE.json'
source_pin = dict(bytes=2117, sha256='96520388e7712c8a8e52626e4493147f24f0f6e3f0bbc8c930728ba56151c759')
old_pin = dict(bytes=1365, sha256='85e80756738d2f5ec3e1fb61934d2c9a9954192c0ebf80bb1c2e57ba675dfd66')
reader_pin = dict(bytes=15024, sha256='1d1a3b0b1f702e2959483055e4a91ec4c52a401a2a59ceebb00a9d5afce364ec')
if pin(source.read_bytes()) != source_pin or pin(old.read_bytes()) != old_pin or pin(reader.read_bytes()) != reader_pin:
    raise ValueError('original complete source/reader/observation bytes')
spec = importlib.util.spec_from_file_location('original_observation', source)
module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
capsule = module.runtime_record(reader, reader_pin['sha256'])
import numpy as np
import zlib
configuration = io.StringIO()
with contextlib.redirect_stdout(configuration):
    np.__config__.show()
maps = {}
for line in Path('/proc/self/maps').read_text().splitlines():
    parts = line.split(None, 5)
    if len(parts) == 6 and parts[5].startswith('/'):
        path = Path(parts[5])
        if not path.is_file():
            raise ValueError('unavailable file-backed map')
        maps[str(path)] = pin(path.read_bytes())
old_capsule = json.loads(old.read_bytes())['capsule']
normal = lambda c: {k: v for k, v in c.items() if k != 'mxcsr_hex'}
same = normal(capsule) == normal(old_capsule)
details = dict(schema='hepta-primary-readonly-numeric-observation-v1', capsule=capsule,
    original_source=source_pin, original_reader=reader_pin, original_observation=old_pin,
    numpy_extension=pin(Path(np._core._multiarray_umath.__file__).read_bytes()),
    python_executable=pin(Path(sys.executable).resolve().read_bytes()),
    numpy_configuration=configuration.getvalue(), file_backed_maps=maps,
    zlib=dict(spec_origin=zlib.__spec__.origin, builtin=zlib.__name__ in sys.builtin_module_names,
              file=None if getattr(zlib, '__file__', None) is None else str(Path(zlib.__file__).resolve()),
              compile_version=zlib.ZLIB_VERSION, runtime_version=zlib.ZLIB_RUNTIME_VERSION),
    original_numeric_fields_equal_except_sticky=same, model_calls=0, hidden_calls=0,
    readout_calls=0, DP_calls=0, solver_calls=0, compression_calls=0, entropy_calls=0,
    provider_qualified=False, source_call_path_trace=False,
    cost=dict(process_cpu_seconds=time.process_time()-CPU, wall_seconds=time.monotonic()-START,
              scope='Current process observation from before imports; final record/fsync/exit tail excluded'))
raw_pin = write(out, 'CURRENT_CAPSULE.private.json', details)
safe = dict(schema='hepta-primary-readonly-numeric-summary-v1', original_observation=old_pin,
    original_numeric_fields_equal_except_sticky=same, capsule=capsule,
    numpy_extension=details['numpy_extension'], python_executable=details['python_executable'],
    numpy_configuration=pin(configuration.getvalue().encode()),
    mapped_files=[dict(basename=Path(n).name, **p) for n, p in sorted(maps.items())],
    original_source=source_pin, original_reader=reader_pin, private_record=raw_pin,
    cost=details['cost'], model_calls=0, hidden_calls=0, readout_calls=0, DP_calls=0,
    solver_calls=0, compression_calls=0, entropy_calls=0, provider_qualified=False)
summary_pin = write(out, 'CURRENT_CAPSULE.safe.json', safe)
fd = os.open(out, os.O_RDONLY | os.O_DIRECTORY)
try:
    os.fsync(fd)
finally:
    os.close(fd)
print(json.dumps(dict(status='COMPLETE', same_original_numeric_except_sticky=same,
    capsule=capsule, private_record=raw_pin, safe_record=summary_pin, cost=details['cost']), sort_keys=True))
