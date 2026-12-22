"""Check original package bytes and consistency of stored exact rational records.

This does not refit coefficients, regenerate targets, or evaluate a native model.
It does not independently recompute every residual from the input arrays.
"""
from fractions import Fraction
from pathlib import Path, PurePosixPath
import hashlib
import json
import re
import tarfile
import time

START = time.perf_counter()
ROOT = Path('/workspace/scratch/d01ae8c518bc')
ARCHIVE = ROOT / 'P15_RECOVERY_REPRODUCTION_20261221_V2.tar.xz'
LOCAL = ROOT / 'p15-saved-collocation-recovery-v2'
OUT = Path('/tmp/hepta-p15-root-review-d01ae8c518bc-v1')
OUT.mkdir(exist_ok=False)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def rational(value):
    return Fraction(int(value['numerator']), int(value['denominator']))


raw = ARCHIVE.read_bytes()
assert len(raw) == 8196812
assert sha(raw) == '9c80a942bebaa2db90f369227496d3fdc168cc67cf2a7fbd7c6123ce70a741cc'
with tarfile.open(ARCHIVE, 'r:xz') as tar:
    entries = tar.getmembers()
    assert len(entries) == 112 and all(x.isfile() for x in entries)
    package = 'p15-recovery-reproduction-v2/'
    manifest_raw = tar.extractfile(package + 'PACKAGE_MANIFEST.json').read()
    assert sha(manifest_raw) == '54e54ef8a3078d52446cbe9cd2ea969f53964955e463608244f49ffca83216af'
    manifest = json.loads(manifest_raw)
    items = {x['path']: x for x in manifest['files']}
    assert len(items) == len(manifest['files']) == manifest['content_file_count'] == 111
    seen = set()
    local_matches = 0
    for member in entries:
        q = PurePosixPath(member.name)
        assert not q.is_absolute() and '..' not in q.parts and member.name.startswith(package)
        name = member.name[len(package):]
        assert name not in seen
        seen.add(name)
        data = tar.extractfile(member).read()
        if name == 'PACKAGE_MANIFEST.json':
            assert data == manifest_raw
        else:
            pin = items[name]
            assert len(data) == pin['bytes'] and sha(data) == pin['sha256'], name
            path = LOCAL / name
            assert not path.is_symlink() and path.read_bytes() == data, name
            local_matches += 1
    assert seen == set(items) | {'PACKAGE_MANIFEST.json'}
    report_raw = tar.extractfile(package + 'source/execution-v2/REPORT.json').read()
    assert sha(report_raw) == 'b2d05bc84a4ae8792a67988a06327d116148087b2a4790c1671acb94a23eaa13'
    report = json.loads(report_raw)
    readback = json.loads(tar.extractfile(package + 'READBACK_RUN2_RESULT.json').read())
    links = []
    for target in re.findall(r'\]\(([^)]+)\)', tar.extractfile(package + 'README.md').read().decode()):
        if '://' not in target and not target.startswith('#'):
            assert target.split('#', 1)[0] in seen, target
            links.append(target)
assert report['technical_execution_success'] is True
assert [x['cell_id'] for x in report['cells_in_protocol_order']] == [4, 5, 6, 7]
checks = 0
summaries = []
for cell in report['cells_in_protocol_order']:
    exact = cell['exact']
    old_lower = rational(exact['old_sse_lower'])
    alias_lower = rational(exact['alias_sse_lower'])
    assert old_lower > 0 and alias_lower > 0
    assert alias_lower == rational(cell['alias_sse_lower'])
    checks += 3
    records = {x['name']: x for x in exact['records']}
    assert len(records) == 4
    for entry in records.values():
        assert entry['success'] is True
        coef = [rational(x) for x in entry['coefficients_exact']]
        assert len(coef) == entry['coefficient_count']
        sse = rational(entry['sse'])
        mse = rational(entry['mse'])
        assert sse >= 0 and sse == mse * 2560
        assert rational(entry['objective']) == mse + rational(entry['old_penalty']) + rational(entry['new_penalty'])
        assert rational(entry['new_penalty']) == sum(x*x for x in coef[8:])
        assert rational(entry['gamma_l1']) == sum(abs(x) for x in coef[8:])
        floor = rational(entry['gain_floor_exact'])
        legal = coef[6] >= floor and coef[7] >= floor
        strict = sse < old_lower
        assert legal == entry['gain_feasible_exact']
        assert strict == entry['strictly_below_old_unconstrained_sse_lower']
        assert (legal and strict) == entry['gain_feasible_and_strictly_below_old_sse_lower']
        checks += 10
    old = records['selected_base_ridge']
    new = records['selected_augmented_ridge']
    projection = records['new_unconstrained_projection']
    gain = rational(old['objective']) - rational(new['objective'])
    assert gain > 0 and gain == rational(exact['selected_ridge_comparison']['old_minus_new_objective'])
    assert rational(new['mse']) < rational(old['mse'])
    assert projection['strictly_below_old_unconstrained_sse_lower'] and not projection['gain_feasible_exact']
    assert old['gain_feasible_exact'] and new['gain_feasible_exact']
    assert not new['strictly_below_old_unconstrained_sse_lower']
    checks += 6
    summaries.append({'cell': cell['cell_id'], 'unconstrained_capacity_strict_gain': True,
                      'unconstrained_candidate_gain_legal': False, 'ridge_same_objective_strict_gain': True,
                      'legal_ridge_strictly_beats_old_unconstrained_floor': False,
                      'alias_floor_strictly_positive': True, 'stored_records': len(records)})
assert readback['science_executions'] == 2 and not readback['run1_arrays_retained']
assert not readback['run1_vs_run2_array_equality_claim'] and readback['fresh_validation_datasets'] == 0
assert readback['run1_terminal']['child_exit_code'] == readback['run2_terminal']['child_exit_code'] == 0
result = {'schema': 'hepta.p15.root-package-and-fraction-review.v1', 'status': 'passed',
          'archive_sha256': sha(raw), 'manifest_sha256': sha(manifest_raw),
          'archive_members': 112, 'original_local_content_matches': local_matches,
          'stored_rational_record_checks': checks, 'report_sha256': sha(report_raw),
          'cell_summaries': summaries, 'readme_relative_links': links,
          'scope': 'Original artifact integrity and stored rational arithmetic/claim consistency only.',
          'residual_stream_recomputation': False, 'scientific_reruns': 0, 'native_forward': 0,
          'first_run_missing_arrays_preserved_as_missing': True,
          'script_sha256': sha(Path(__file__).read_bytes()), 'wall_seconds': time.perf_counter()-START}
(OUT / 'ROOT_P15_PACKAGE_AND_FRACTIONS_REVIEW.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))
