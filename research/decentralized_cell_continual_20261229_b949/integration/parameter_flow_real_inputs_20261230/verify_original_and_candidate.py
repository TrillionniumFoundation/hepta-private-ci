"""Bounded regression only: no fitting, optimization or new training data."""
from pathlib import Path
import ast
import hashlib
import importlib.util
import json
import platform
import warnings
import numpy as np
import scipy

ROOT = Path(__file__).resolve().parent
REL = 'tools/hcsn/parameter_flow_20261230/model.py'


def load(name, mode):
    spec = importlib.util.spec_from_file_location(name, ROOT / mode / REL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


old_tree = ast.parse((ROOT / 'original' / REL).read_bytes())
new_tree = ast.parse((ROOT / 'candidate' / REL).read_bytes())
messages = {'Real channels, state and step required', 'Real step required',
            'Real parameters and inputs required', 'Real target required'}
removed = []
for node in ast.walk(new_tree):
    if isinstance(node, ast.FunctionDef):
        body = []
        for statement in node.body:
            if (isinstance(statement, ast.If) and isinstance(statement.body[0], ast.Raise)
                    and isinstance(statement.body[0].exc, ast.Call)
                    and statement.body[0].exc.args
                    and isinstance(statement.body[0].exc.args[0], ast.Constant)
                    and statement.body[0].exc.args[0].value in messages):
                removed.append(node.name)
            else:
                body.append(statement)
        node.body = body
assert sorted(removed) == ['__init__', 'forward', 'loss', 'renewal_step']
assert ast.dump(old_tree, include_attributes=False) == ast.dump(new_tree, include_attributes=False)

old, new = load('input_regression_original', 'original'), load('input_regression_candidate', 'candidate')
before, after = old.ParameterFlow(), new.ParameterFlow()
theta = np.tile(old.HX.BASE, (2, 1))
inputs = np.array([-.2, .1])
target = np.full((2, 3), .4)
a, b = before.loss(theta, inputs, target, gradient=True), after.loss(theta, inputs, target, gradient=True)
fields = ['outputs', 'state', 'margins', 'boundaries', 'assets', 'prediction',
          'gradient', 'input_gradient', 'initial_gradient', 'loss']
for name in fields:
    assert np.array_equal(a[name], b[name]), name
original_controls = []
for label, operation, expected in [
    ('complex_theta', lambda: before.forward(theta.astype(complex) + .1j, inputs)['outputs'], a['outputs']),
    ('complex_input', lambda: before.forward(theta, inputs.astype(complex) + .1j)['outputs'], a['outputs']),
    ('complex_target', lambda: before.loss(theta, inputs, target.astype(complex) + .1j)['loss'], a['loss']),
    ('complex_channels', lambda: old.renewal_step(np.array([.2, .3, .4]) + .1j, [.3, .8], .2, False)[0],
     old.renewal_step([.2, .3, .4], [.3, .8], .2, False)[0]),
    ('complex_state', lambda: old.renewal_step([.2, .3, .4], np.array([.3, .8]) + .1j, .2, False)[0],
     old.renewal_step([.2, .3, .4], [.3, .8], .2, False)[0]),
]:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        value = operation()
    assert np.array_equal(value, expected), label
    assert any(isinstance(item.message, np.exceptions.ComplexWarning) for item in caught), label
    original_controls.append({'name': label, 'accepted_after_discarding_imaginary_part': True,
                              'warnings': [str(item.message) for item in caught]})
result = {'schema': 'hepta.parameter-flow.real-input-regression.v1',
          'base_commit': 'b33629dd4317cc12ca359cb4fa611385dc905b7d',
          'python': platform.python_version(), 'numpy': np.__version__, 'scipy': scipy.__version__,
          'original_ast_preserved_except_four_new_domain_guards': True,
          'actual_original_controls': original_controls,
          'valid_real_fields_exactly_equal': fields,
          'original_real_results': {name: np.asarray(a[name]).tolist() for name in fields},
          'new_training_or_optimization_steps': 0}
raw = (json.dumps(result, indent=2) + '\n').encode()
with (ROOT / 'ORIGINAL_AND_REAL_PARITY.json').open('xb') as output:
    output.write(raw)
print(json.dumps({'original_fail_open_controls': len(original_controls),
                  'valid_real_fields_bitwise_equal': len(fields), 'new_training_steps': 0,
                  'result_bytes': len(raw), 'result_sha256': hashlib.sha256(raw).hexdigest()}))
