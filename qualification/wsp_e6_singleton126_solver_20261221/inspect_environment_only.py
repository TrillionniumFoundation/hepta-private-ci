"""Dependency/settings inventory only: no solver construction, model or input matrices."""
import hashlib
import json
import os
import platform
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
old = json.loads((root.parent/'e6_shared_solver/PROTOCOL_FROZEN.json').read_text())
for item in old['dependency_pins'].values():
    raw = Path(item['path']).read_bytes()
    if len(raw) != item['bytes'] or hashlib.sha256(raw).hexdigest() != item['sha256']:
        raise ValueError('previously qualified wheel/vendor identity changed')
sys.path.insert(0, old['vendor'])
import numpy
import scipy
import clarabel
settings_dict = dict(old['solver_settings'], time_limit=120.0)
settings = clarabel.DefaultSettings()
for key, value in settings_dict.items():
    setattr(settings, key, value)
result = dict(python=sys.version, python_executable=sys.executable, platform=platform.platform(),
              numpy=numpy.__version__, scipy=scipy.__version__, clarabel=clarabel.__version__,
              settings=settings_dict, settings_repr=str(settings),
              dependency_pins=old['dependency_pins'], vendor=old['vendor'],
              solver_constructions=0, solver_calls=0, actual_parameter_or_H_reads=0,
              model_or_head_calls=0, scientific_input_decode_calls=0)
path = root/'ENVIRONMENT_AND_SETTINGS_METADATA.json'
with path.open('x') as f:
    json.dump(result, f, sort_keys=True, indent=2)
    f.write('\n')
    f.flush()
    os.fsync(f.fileno())
print(json.dumps({k: result[k] for k in ['numpy', 'scipy', 'clarabel', 'solver_calls', 'model_or_head_calls']}))
