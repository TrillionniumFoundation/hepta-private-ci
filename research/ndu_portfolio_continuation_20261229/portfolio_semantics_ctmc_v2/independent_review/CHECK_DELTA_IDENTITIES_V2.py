"""Metadata/diff only: no theorem, candidate or source module is evaluated."""
from pathlib import Path
from hashlib import sha256
import difflib
import json

W = Path('/workspace/scratch/ca8ebade3ce1')
V1 = W / 'root_followup_artifacts_v1/portfolio_semantics_and_ctmc_theory_v1'
V2 = W / 'root_followup_artifacts_v1/portfolio_semantics_and_ctmc_theory_v2'
OLD_REVIEW = W / 'natural_persistent/portfolio_semantics_and_ctmc_theory_review_v1'
OUT = W / 'natural_persistent/portfolio_semantics_and_ctmc_theory_review_v2'
checks = []

def check(name, condition):
    checks.append({'check': name, 'passed': bool(condition)})

def identity(path):
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'lines': len(raw.splitlines()),
            'sha256': sha256(raw).hexdigest()}

freeze_path = V2 / 'SOURCE_FREEZE_V2.json'
freeze = json.loads(freeze_path.read_bytes())
check('freeze.pin', identity(freeze_path)['sha256'] == '1a967622eb282dd0db867474fdb5f5e74c870e4e721f6070ba7338ca9dfa4931')
check('freeze.bytes', identity(freeze_path)['bytes'] == 3732)
check('freeze.count', len(freeze['payload']) == freeze['payload_files'] == 18)
paths = [freeze_path] + [V2 / row['path'] for row in freeze['payload']]
history = []
for row in freeze['payload']:
    rel = row['path']
    if rel.startswith('history_v1/source/'):
        origin = V1 / rel.removeprefix('history_v1/source/')
        history.append((V2 / rel, origin))
    elif rel.startswith('history_v1/independent_review/'):
        origin = OLD_REVIEW / rel.removeprefix('history_v1/independent_review/')
        history.append((V2 / rel, origin))
paths += [b for _, b in history]
paths += [V1 / name for name in ('basis/joint_feedback_model.py', 'basis/moment_ndu.rs', 'basis/moment_ndu_range_v2.rs')]
paths = sorted(set(paths))
before = [identity(path) for path in paths]
for row in freeze['payload']:
    rel = Path(row['path'])
    check(row['path'] + '.path', not rel.is_absolute() and '..' not in rel.parts)
    actual = identity(V2 / rel)
    for key in ('bytes', 'lines', 'sha256'):
        check(row['path'] + '.' + key, actual[key] == row[key])
check('history.count', len(history) == 11)
for retained, origin in history:
    check(retained.relative_to(V2).as_posix() + '.original_exact', retained.read_bytes() == origin.read_bytes())
for name in ('joint_feedback_model.py', 'moment_ndu.rs', 'moment_ndu_range_v2.rs'):
    check('basis.' + name + '.unchanged', (V1 / 'basis' / name).read_bytes() == (V2 / 'basis' / name).read_bytes())
old_name = 'PORTFOLIO_SEMANTICS_AND_FINITE_CTMC_V1_ZH.md'
new_name = 'PORTFOLIO_SEMANTICS_AND_FINITE_CTMC_V2_ZH.md'
generated = ''.join(difflib.unified_diff(
    (V1 / old_name).read_text().splitlines(keepends=True),
    (V2 / new_name).read_text().splitlines(keepends=True),
    fromfile='V1/' + old_name, tofile='V2/' + new_name)).encode()
patch = (V2 / 'REVISION_V2.patch').read_bytes()
check('patch.exact_reconstruction', generated == patch)
revision = json.loads((V2 / 'REVISION_V2.json').read_bytes())
for key, path in (('old_paper', V1 / old_name), ('new_paper', V2 / new_name), ('patch', V2 / 'REVISION_V2.patch')):
    actual = identity(path)
    for field in ('bytes', 'lines', 'sha256'):
        check('revision.' + key + '.' + field, revision[key][field] == actual[field])
after = [identity(path) for path in paths]
for first, last in zip(before, after):
    check(first['path'] + '.before_after', first == last)
report = {'schema': 'hepta.ctmc-delta-byte-review.v2',
          'status': 'PASS_METADATA_ONLY' if all(c['passed'] for c in checks) else 'FAIL_METADATA_ONLY',
          'before': before, 'after': after, 'checks': checks,
          'counts': {'files': len(paths), 'checks': len(checks),
                     'passed': sum(c['passed'] for c in checks),
                     'failed': sum(not c['passed'] for c in checks)},
          'scope': {'candidate_imports': 0, 'ast': 0, 'formula_evaluations': 0,
                    'scientific_executions': 0, 'network': 0, 'git': 0,
                    'new_metadata_and_text_diff_only': True}}
data = (json.dumps(report, ensure_ascii=False, indent=2) + '\n').encode()
with (OUT / 'DELTA_IDENTITY_REVIEW_V2.json').open('xb') as stream:
    stream.write(data)
print(json.dumps({'status': report['status'], 'counts': report['counts'],
                  'bytes': len(data), 'sha256': sha256(data).hexdigest()}))
raise SystemExit(0 if report['status'] == 'PASS_METADATA_ONLY' else 1)
