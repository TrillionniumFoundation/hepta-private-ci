"""Construct source only; never imports or executes candidate modules."""
import difflib
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OLD = Path('/home/agent/ndu-r395-joint-moment-state')


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


old = (OLD / 'RUN_OWNER.py').read_bytes()
assert pin(old) == dict(bytes=13316, sha256='87fc9d50e4cd00981d3c3e41c1bfc97893553b389339ae4df977c1ec8a2299fd')
launcher = (OLD / 'RUN_ONCE.py').read_bytes()
assert pin(launcher) == dict(bytes=9148, sha256='2ac12c51f5945517c0d90d2caee56679738daf588392df8e6362b22a4c123777')
base_module = (OLD / 'joint_moment_state.py').read_bytes()
assert pin(base_module) == dict(bytes=11423, sha256='1287a5be501790bb2409adc2c90a96637917ff242bdcc7b8eb0910a7c60141db')
new = old.decode()
replacements = [
    ('one new joint-moment eight-law qualification', 'one new sequential joint-moment qualification'),
    ('MODULES = ("joint_moment_state", "qualify_joint_moments")',
     'MODULES = ("joint_moment_state", "sequential_calibration", "qualify_sequential_calibration")'),
    ('ndu-joint-moments-fixed8-282018-r395-local-v1', 'ndu-sequential-moments-282018-r397-local-v1'),
    ('JOINT_MOMENTS_FIXED8_CONDITIONAL_MATH_ONLY', 'SEQUENTIAL_MOMENTS_DECLARED_FINITE_LAWS_ONLY'),
    ('module_objects["qualify_joint_moments"].qualify(report)',
     'module_objects["qualify_sequential_calibration"].qualify(report)'),
    ('if (len(report["rows"]), report["calls_entered"], report["calls_returned"],\n'
     '                report["expected_refusals"], report["direct_references"],\n'
     '                report["exact_risk_references"], len(report["error_bounds"]),\n'
     '                len(report["profiles"])) != (8, 53, 38, 15, 27, 7, 3, 3):',
     'if (len(report["calls"]), report["calls_entered"], report["calls_returned"],\n'
     '                report["expected_refusals"], len(report["finite_paths"]["rows"]),\n'
     '                len(report["delay"]["comparisons"])) != (154, 154, 142, 12, 128, 6):'),
    ('("h_calls", "model_calls", "provider_calls")',
     '("h_calls", "model_calls", "provider_calls", "hia_calls", "old_fixed8_panel_calls")'),
    ('hepta.joint-moments.fixed8.local-actual.v1', 'hepta.sequential-moments.fixed.local-actual.v1'),
    ('imports_entered == imports_returned == 2', 'imports_entered == imports_returned == 3'),
    ('JOINT_MOMENTS_DIRECT_REFERENCE_AND_CONDITIONAL_CALIBRATION_ONLY',
     'SEQUENTIAL_CALIBRATION_EXACT_ARITHMETIC_AND_DECLARED_LAWS_ONLY'),
    ('"direct_references": report.get("direct_references"),\n'
     '                  "exact_risk_references": report.get("exact_risk_references")',
     '"finite_horizon": report.get("finite_paths", {}).get("horizon"),\n'
     '                  "real_encoder_calibrated": False'),
]
for before, after in replacements:
    assert new.count(before) == 1, before
    new = new.replace(before, after, 1)
files = {'RUN_OWNER.py': new.encode(), 'RUN_ONCE.py': launcher,
         'joint_moment_state.py': base_module,
         'OWNER_ONLY.diff': ''.join(difflib.unified_diff(old.decode().splitlines(True),
              new.splitlines(True), fromfile='R395/RUN_OWNER.py', tofile='R397/RUN_OWNER.py')).encode()}
for name, raw in files.items():
    with (ROOT / name).open('xb') as stream:
        stream.write(raw)
identity = {name: pin(raw) for name, raw in files.items()}
identity['candidate_imports_or_runs'] = 0
with (ROOT / 'OWNER_SOURCE_IDENTITY.json').open('x') as stream:
    json.dump(identity, stream, sort_keys=True, indent=2)
    stream.write('\n')
print(json.dumps(identity, sort_keys=True))
