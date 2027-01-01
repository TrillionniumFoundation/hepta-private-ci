"""Construct a source-only grid owner from exact previously reviewed owner bytes."""
import difflib
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OLD = Path('/home/agent/ndu-r397-moment-calibration')


def pin(data):
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


original = (OLD / 'RUN_OWNER.py').read_bytes()
assert pin(original) == dict(bytes=13328, sha256='a38a9d6a235154da6a95bd319984d99dbeb1c917ebde5282e7b75e0158da4b6b')
text = original.decode()
replacements = [
    ('one new sequential joint-moment qualification', 'one new fixed-grid confidence qualification'),
    ('RESULT_CAP = 2 << 20', 'RESULT_CAP = 8 << 20'),
    ('("joint_moment_state", "sequential_calibration", "qualify_sequential_calibration")',
     '("joint_moment_state", "grid_confidence", "qualify_grid_confidence")'),
    ('ndu-sequential-moments-282018-r397-local-v1', 'ndu-grid-confidence-282018-r398-local-v1'),
    ('SEQUENTIAL_MOMENTS_DECLARED_FINITE_LAWS_ONLY', 'GRID_CONFIDENCE_DECLARED_FINITE_LAWS_ONLY'),
    ('module_objects["qualify_sequential_calibration"].qualify(report)',
     'module_objects["qualify_grid_confidence"].qualify(report, buffers["reference/R397_RESULT.original.json"])'),
    ('len(report["delay"]["comparisons"])) != (154, 154, 142, 12, 128, 6)',
     'len(report["direct_bound_comparisons"])) != (149, 149, 137, 12, 128, 2)'),
    ('"old_fixed8_panel_calls"', '"old_qualification_replays"'),
    ('hepta.sequential-moments.fixed.local-actual.v1', 'hepta.grid-confidence.fixed.local-actual.v1'),
    ('SEQUENTIAL_CALIBRATION_EXACT_ARITHMETIC_AND_DECLARED_LAWS_ONLY',
     'GRID_CONFIDENCE_EXACT_ARITHMETIC_AND_SAVED_BASELINE_ONLY')]
for old, new in replacements:
    assert text.count(old) == 1, old
    text = text.replace(old, new)
owner = text.encode()
launcher = (OLD / 'RUN_ONCE.py').read_bytes()
base = (OLD / 'joint_moment_state.py').read_bytes()
reference = Path('/home/agent/ndu-sequential-moments-282018-r397-v1/actual_v1/RESULT.json').read_bytes()
assert pin(launcher) == dict(bytes=9148, sha256='2ac12c51f5945517c0d90d2caee56679738daf588392df8e6362b22a4c123777')
assert pin(base) == dict(bytes=11423, sha256='1287a5be501790bb2409adc2c90a96637917ff242bdcc7b8eb0910a7c60141db')
assert pin(reference) == dict(bytes=354464, sha256='7216d6da80902f62bc10317cc3adcab78ba59495917bf556e126c8b2fbcdb696')
for name, data in (('RUN_OWNER.py', owner), ('RUN_ONCE.py', launcher),
                   ('joint_moment_state.py', base), ('R397_RESULT.original.json', reference)):
    with (ROOT / name).open('xb') as stream:
        stream.write(data)
delta = ''.join(difflib.unified_diff(original.decode().splitlines(True), text.splitlines(True),
                                   fromfile='R397_FROZEN_OWNER', tofile='R398_GRID_OWNER'))
with (ROOT / 'OWNER_ONLY.diff').open('x') as stream:
    stream.write(delta)
record = dict(status='SOURCE_ONLY_CONSTRUCTION', original_owner=pin(original),
              new_owner=pin(owner), launcher_unchanged=pin(launcher), algebra_unchanged=pin(base),
              frozen_baseline=pin(reference), candidate_imports=0, candidate_calls=0,
              old_candidate_replays=0)
with (ROOT / 'OWNER_SOURCE_BUILD.json').open('x') as stream:
    json.dump(record, stream, sort_keys=True, indent=2)
    stream.write('\n')
print(json.dumps(record, sort_keys=True))
