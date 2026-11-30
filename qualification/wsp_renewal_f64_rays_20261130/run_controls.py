"""Only manufactured fixtures; records original API calls made by these controls."""
import hashlib
import json
from pathlib import Path
import sys
import time
import unittest

ROOT = Path(__file__).resolve().parent
REFERENCE = Path(sys.argv[1]).resolve()
OUTPUT = Path(sys.argv[2]).resolve()
EXPECTED = {
    'value_graph.py': 'a668aacd64cd11b5642387f8eab26e647187329079f32e8fabede5b7dd86b118',
    'data_contract.py': 'd88e9439ca93eb2aa0c222ea8ecbb33b4599d548c9e4bffa5076614ba06994a5',
    'exact_dag_certificate.py': 'defdc3ecd39c47121f5b258005bbe462ba1400b7b7dd94b9ea2c15dd3ff59458',
}
started = time.monotonic()
for name, digest in EXPECTED.items():
    if hashlib.sha256((REFERENCE / name).read_bytes()).hexdigest() != digest:
        raise ValueError('original source changed: ' + name)
sys.path.insert(0, str(REFERENCE))
import numpy as np
if np.__version__ != '2.3.5':
    raise ValueError('fixed NumPy2.3.5 control profile')
import test_ray_search
import value_graph

suite = unittest.defaultTestLoader.loadTestsFromModule(test_ray_search)
result = unittest.TextTestRunner(verbosity=2).run(suite)
record = dict(schema='hepta-frozen-rays-manufactured-control-v1', completed=result.wasSuccessful(),
    tests=result.testsRun, errors=len(result.errors), failures=len(result.failures),
    original_model_calls=0, original_graphs_read=0, new_scientific_worlds=0,
    original_input_files_read=0, provider_calls=0, neural_training_calls=0,
    synthetic_original_API_work=dict(value_graph.WORK),
    cpu_process_seconds=time.process_time(), wall_after_stdlib_seconds=time.monotonic()-started,
    original_source_sha256=EXPECTED,
    component_source={p.name: dict(bytes=len(p.read_bytes()),sha256=hashlib.sha256(p.read_bytes()).hexdigest())
        for p in sorted(ROOT.glob('*.py'))})
with (OUTPUT/'CONTROL_RESULT.json').open('x') as f:
    json.dump(record,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')
raise SystemExit(0 if result.wasSuccessful() else 1)
