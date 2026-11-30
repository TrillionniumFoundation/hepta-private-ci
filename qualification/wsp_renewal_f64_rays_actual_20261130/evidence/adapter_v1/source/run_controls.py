"""Only the four new manufactured adapter controls; no old-suite rerun."""
import hashlib
import json
from pathlib import Path
import sys
import time
import unittest

ROOT=Path(__file__).resolve().parent
output=Path(sys.argv[1]);started=time.monotonic()
expected={'data_contract.py':'d88e9439ca93eb2aa0c222ea8ecbb33b4599d548c9e4bffa5076614ba06994a5',
    'value_graph.py':'a668aacd64cd11b5642387f8eab26e647187329079f32e8fabede5b7dd86b118',
    'exact_dag_certificate.py':'defdc3ecd39c47121f5b258005bbe462ba1400b7b7dd94b9ea2c15dd3ff59458'}
for n,s in expected.items():
    if hashlib.sha256((ROOT/'reference'/n).read_bytes()).hexdigest()!=s:raise ValueError('original source identity')
sys.path.insert(0,str(ROOT/'reference'))
import numpy as np
if np.__version__!='2.3.5':raise ValueError('fixed manufactured NumPy profile')
import test_actual
import value_graph
suite=unittest.defaultTestLoader.loadTestsFromModule(test_actual)
result=unittest.TextTestRunner(verbosity=2).run(suite)
record=dict(schema='hepta-four-ray-actual-adapter-manufactured-controls-v1',completed=result.wasSuccessful(),
    tests=result.testsRun,errors=len(result.errors),failures=len(result.failures),
    synthetic_original_API_work=dict(value_graph.WORK),original_models_read=0,original_graphs_read=0,
    original_model_calls=0,new_scientific_worlds=0,neural_training_calls=0,provider_calls=0,
    source_files={p.relative_to(ROOT).as_posix():dict(bytes=len(p.read_bytes()),sha256=hashlib.sha256(p.read_bytes()).hexdigest())
        for p in sorted(list(ROOT.glob('*.py'))+list((ROOT/'reference').glob('*.py')))},
    cpu_process_seconds=time.process_time(),wall_after_stdlib_seconds=time.monotonic()-started)
with (output/'CONTROL_RESULT.json').open('x') as f:json.dump(record,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')
raise SystemExit(0 if result.wasSuccessful() else 1)
