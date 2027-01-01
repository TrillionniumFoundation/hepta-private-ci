"""Read-only byte identities for a paper and its three source originals.

This script does not import or evaluate any reviewed source, formula or fixture.
"""

from hashlib import sha1, sha256
import json
from pathlib import Path


ROOT = Path('/workspace/scratch/ca8ebade3ce1/root_followup_artifacts_v1/portfolio_semantics_and_ctmc_theory_v1')
OUT = Path('/workspace/scratch/ca8ebade3ce1/natural_persistent/portfolio_semantics_and_ctmc_theory_review_v1')
FREEZE_SHA = '2c5a01febe9f1eb663fa6ebfea9c577d34b62ce9d92be872a790448fecb9b716'
checks = []


def check(label, condition):
    checks.append({'check': label, 'passed': bool(condition)})


def identity(path):
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw),
            'sha256': sha256(raw).hexdigest(),
            'git_blob_sha1': sha1(b'blob ' + str(len(raw)).encode('ascii') + b'\0' + raw).hexdigest(),
            'lines': len(raw.splitlines())}


freeze_path = ROOT / 'SOURCE_FREEZE_V1.json'
freeze_raw = freeze_path.read_bytes()
freeze = json.loads(freeze_raw)
check('freeze.sha256', sha256(freeze_raw).hexdigest() == FREEZE_SHA)
check('freeze.bytes', len(freeze_raw) == 1545)
check('freeze.schema', freeze['schema'] == 'hepta.portfolio-semantics-finite-ctmc.source-freeze.v1')
rows = freeze['payload']
check('payload.count', len(rows) == freeze['payload_files'] == 5)
check('payload.unique_paths', len({r['path'] for r in rows}) == 5)
check('payload.bytes_sum', sum(r['bytes'] for r in rows) == freeze['payload_bytes'] == 34515)
check('scientific_executions.source_declaration', freeze['scientific_executions'] == 0)
check('source.not_executed.declaration', freeze['existing_basis_executed'] is False)
paths = [freeze_path]
for row in rows:
    relative = Path(row['path'])
    check(row['path'] + '.relative_path', not relative.is_absolute() and '..' not in relative.parts)
    paths.append(ROOT / relative)
before = [identity(path) for path in paths]
by_name = {Path(r['path']).relative_to(ROOT).as_posix(): r for r in before}
for row in rows:
    actual = by_name[row['path']]
    for key in ('bytes', 'sha256', 'git_blob_sha1', 'lines'):
        check(row['path'] + '.' + key, actual[key] == row[key])
basis = json.loads((ROOT / 'SOURCE_BASIS_V1.json').read_bytes())
check('basis.schema', basis['schema'] == 'hepta.portfolio-semantics-finite-ctmc.source-basis.v1')
check('basis.source_count', len(basis['source_originals']) == 3)
for row in [basis['manuscript']] + basis['source_originals']:
    actual = by_name[row['path']]
    for key in ('bytes', 'sha256', 'git_blob_sha1', 'lines'):
        check('basis.' + row['path'] + '.' + key, actual[key] == row[key])
for row in basis['source_originals']:
    check('basis.' + row['path'] + '.repo', row['repository'] == 'TrillionniumFoundation/hepta-private-ci')
    if row['path'].endswith('.rs'):
        check('basis.' + row['path'] + '.commit', row['commit'] == '211871715fb0bbdc6c7e8f7cbd8928fa11aa7894')
after = [identity(path) for path in paths]
for first, last in zip(before, after):
    check(Path(first['path']).relative_to(ROOT).as_posix() + '.unchanged', first == last)
report = {
    'schema': 'hepta.independent-paper-byte-review.v1',
    'status': 'PASS_METADATA_ONLY' if all(r['passed'] for r in checks) else 'FAIL_METADATA_ONLY',
    'source_root': str(ROOT),
    'before': before, 'after': after, 'checks': checks,
    'counts': {'checks': len(checks), 'passed': sum(r['passed'] for r in checks),
               'failed': sum(not r['passed'] for r in checks), 'files': len(paths)},
    'scope': {'candidate_imports': 0, 'ast_parses': 0, 'scientific_executions': 0,
              'formula_evaluations': 0, 'fixture_calls': 0, 'network_calls': 0,
              'git_commands': 0, 'git_refs_changed': 0},
    'literature_scope': 'Reference metadata read from the pinned basis. No PDF newly retrieved or independently reread in this task.',
    'related_native_count_freeze': 'The related freeze pin is an unexpanded historical reference, not an additional file independently checked here.'
}
target = OUT / 'SOURCE_IDENTITY_REVIEW_V1.json'
encoded = (json.dumps(report, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
with target.open('xb') as stream:
    stream.write(encoded)
print(json.dumps({'path': str(target), 'bytes': len(encoded), 'sha256': sha256(encoded).hexdigest(),
                  'counts': report['counts'], 'status': report['status']}, ensure_ascii=False))
raise SystemExit(0 if report['status'] == 'PASS_METADATA_ONLY' else 1)
