"""Independent delivery/readback checks; never invoke a model or solver."""
from pathlib import Path, PurePosixPath
import gzip, hashlib, json, tarfile, zipfile
import numpy as np

ROOT = Path('/workspace/scratch/d01ae8c518bc')
OUT = ROOT / 'upper32-root-review-v1'
OUT.mkdir(exist_ok=False)

def need(ok, message):
    if not ok:
        raise RuntimeError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def verify_package(folder, archive, archive_sha, count):
    base = ROOT / folder
    manifest_raw = (base / 'PACKAGE_MANIFEST.json').read_bytes()
    manifest = json.loads(manifest_raw)
    expected = {x['path']: x for x in manifest['files']}
    need(len(expected) == len(manifest['files']) == count - 1, 'manifest size')
    expected['PACKAGE_MANIFEST.json'] = {'bytes': len(manifest_raw), 'sha256': sha(manifest_raw)}
    archive_path = ROOT / archive
    raw = archive_path.read_bytes()
    need(sha(raw) == archive_sha, 'archive identity')
    seen = set()
    with tarfile.open(archive_path, 'r:gz') as tar:
        for member in tar:
            p = PurePosixPath(member.name)
            need(not p.is_absolute() and '..' not in p.parts and p.parts[0] == folder, 'unsafe archive member')
            if member.isdir():
                continue
            need(member.isfile(), 'nonregular member')
            name = '/'.join(p.parts[1:])
            need(name in expected and name not in seen, 'unknown or repeated member')
            b = tar.extractfile(member).read()
            need(len(b) == expected[name]['bytes'] and sha(b) == expected[name]['sha256'], 'member digest')
            need(not (base / name).is_symlink() and (base / name).read_bytes() == b, 'disk differs')
            seen.add(name)
    need(seen == set(expected), 'incomplete archive')
    disk = {str(p.relative_to(base)) for p in base.rglob('*') if p.is_file()}
    need(disk == seen, 'unlisted files')
    return {'archive': archive, 'archive_bytes': len(raw), 'archive_sha256': archive_sha,
            'manifest_sha256': sha(manifest_raw), 'members': count, 'archive_matches_disk': True}

comparison = verify_package('upper32-d636-independent-review-v1',
    'UPPER32_D636_INDEPENDENT_REVIEW_20261221_V1.tar.gz',
    'b55d98dfc6cbe0d3e5525e9845cb71bb9ff6caee132dd267c51e294eb60d0741', 82)
residual = verify_package('upper32-residual-propagation-v1',
    'UPPER32_SAVED_RESIDUAL_PROPAGATION_20261221_V1.tar.gz',
    'e377f76d5bab65b58d5b52c62c06a66bc7f58d3050c0007b8357e5b3abc3b1de', 50)
original = Path('/workspace/scratch/da8d4b2df479/audit/reflected_comparison_v1/RESULTS.zip')
raw = original.read_bytes()
need(len(raw) == 21510946 and sha(raw) == '68004d36837b091dd4c0f6cf22163d8ba66438f7d8488cb4d6b1048f90b0725f', 'original raw identity')
C = ROOT / 'upper32-d636-independent-review-v1'
R = ROOT / 'upper32-residual-propagation-v1'
checks = json.loads((C / 'METADATA_CONSISTENCY_V2.json').read_bytes())
need(checks['passed'] and checks['check_count'] == len(checks['checks']) == 104 and checks['failed_count'] == 0 and all(c['passed'] for c in checks['checks']), 'metadata checks')
cross = json.loads((C / 'saved-original-local-v2/CROSS_ARM_IDENTITY.json').read_bytes())
need(cross['all_equal'] and len(cross['checks']) == 28, 'cross-arm scope')
frozen = json.loads((C / 'saved-original-local-v2/FROZEN134_CHECKPOINTS.json').read_bytes())
need(frozen['count'] == len(set(frozen['paths'])) == 462 and frozen['all_equal_to_original_on_frozen134'], 'frozen coordinate scope')
with zipfile.ZipFile(original) as z:
    need(len(z.namelist()) == 2076, 'original archive members')
    for entry in cross['checks']:
        b = z.read('bp_search/' + entry['path'])
        need(b == z.read('plain_bp/' + entry['path']) and sha(b) == entry['sha256'] and len(b) == entry['bytes'], 'cross-arm original bytes')
    for entry in json.loads((R / 'SOURCE_IDENTITIES.json').read_bytes()):
        b = (R / entry['local']).read_bytes()
        need(sha(b) == entry['sha256'] and len(b) == entry['bytes'], 'residual source identity')
        if 'archive_member' in entry:
            need(z.read(entry['archive_member']) == b, 'actual source vs archive')
        else:
            need(Path(entry['original_path']).read_bytes() == b, 'math source changed')

report = json.loads((R / 'execution-v1/REPORT.json').read_bytes())
need(report['complete'] and report['passed_consistency'] and report['error_count'] == 0 and report['failed_check_count'] == 0, 'residual complete')
need(json.loads((R / 'execution-v1/ERRORS.json').read_bytes()) == [], 'retained errors')
with gzip.open(R / 'execution-v1/CHECKS.jsonl.gz', 'rt') as f:
    consistency = [json.loads(line) for line in f]
need(len(consistency) == report['check_count'] == 5662 and all(x['passed'] for x in consistency), 'all residual recorded checks')
with gzip.open(R / 'execution-v1/EXAMPLES.jsonl.gz', 'rt') as f:
    rows = [json.loads(line) for line in f]
candidates = json.loads((R / 'execution-v1/CANDIDATES.json').read_bytes())
need(len(rows) == len({(r['round'], r['candidate'], r['position']) for r in rows}) == 6144, 'full example identity')
need(len(candidates) == len({(r['round'], r['candidate']) for r in candidates}) == 192, 'full candidate identity')
need(sum(r['actual_mean_saved_CE_change'] < -1e-10 for r in candidates) == 96, 'actual CE improvements')
need(sum(r['native_acceptable'] for r in candidates) == 93 and sum(r['native_selected'] for r in candidates) == 24, 'native full gates')
need(sum(r['actual_signed_CE_sufficient'] for r in candidates) == 4, 'signed sufficient gates')
for variant in report['trajectory_schema']['variants']:
    need(sum(r['variants'][variant]['CE_sufficient'] for r in candidates) == 0, 'candidate bound result')
    need(sum(r['variants'][variant]['gap'] > 1e-10 for r in rows) == 0, 'example bound result')
need(all(r['variants']['column_max_state_cap']['bound_inf'] == 2.0 for r in rows), 'all capped bounds')
error = np.array([r['actual_error_inf'] for r in rows])
need(float(np.median(error)) == report['summary']['actual']['feature_error_inf']['median'], 'error median')
need(float(error.max()) == report['summary']['actual']['feature_error_inf']['max'], 'error maximum')
trajectory_count = 0
for n in range(24):
    with np.load(R / 'execution-v1/trajectories' / ('round_%02d.npz' % n), allow_pickle=False) as z:
        need(z['residual'].shape == (8, 32, 80, 4), 'residual axes')
        need(z['bounds'].shape == (8, 3, 32, 81, 4, 2), 'bound axes')
        need(z['feature_bounds'].shape == (8, 3, 32, 8), 'feature axes')
        need(np.array_equal(z['candidate_ids'], np.arange(8)), 'candidate coverage')
        need(np.all(np.isfinite(z['residual'])) and np.all(np.isfinite(z['bounds'])), 'finite trajectories')
        need(np.all(z['bounds'][:, :, :, 0] == 0), 'shared initial error')
        for c in range(8):
            chosen = [r for r in rows if r['round'] == n and r['candidate'] == c]
            chosen.sort(key=lambda r: r['position'])
            need(np.array_equal(z['actual_feature_error'][c], np.array([r['actual_free_feature_error'] for r in chosen])), 'actual error table matches saved array')
        trajectory_count += 1
result = {'schema': 'hepta.upper32.root-package-review.v1', 'comparison_package': comparison,
 'residual_package': residual, 'original_zip_sha256': sha(raw), 'original_zip_bytes': len(raw),
 'direct_original_cross_arm_pairs_checked': 28, 'frozen_coordinate_check_receipt_entries': 462,
 'metadata_recorded_checks': 104, 'residual_recorded_checks': 5662,
 'complete_candidates': 192, 'complete_examples': 6144, 'complete_trajectory_files': trajectory_count,
 'residual_report_sha256': sha((R / 'execution-v1/REPORT.json').read_bytes()),
 'actual_CE_improving_candidates': 96, 'native_full_gate_candidates': 93, 'actual_signed_sufficient_candidates': 4,
 'propagated_sufficient_candidates': [0, 0, 0], 'all_capped_feature_infinity_bounds': 2,
 'new_model_calls': 0, 'new_propagation_recurrence_runs': 0, 'new_training_or_solver_calls': 0,
 'limitations': ['Binary64 diagnostic, no interval enclosure', 'No intermediate free/forced population saved',
                 'Original 462-array frozen check reviewed but not re-executed here', 'No new model or original algebra replay'],
 'checker_sha256': sha(Path(__file__).read_bytes())}
(OUT / 'ROOT_UPPER32_PACKAGE_CHECK.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))
print(json.dumps({'report_sha256': sha((OUT / 'ROOT_UPPER32_PACKAGE_CHECK.json').read_bytes())}))
