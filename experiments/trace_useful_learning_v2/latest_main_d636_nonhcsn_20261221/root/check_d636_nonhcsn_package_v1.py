from pathlib import Path, PurePosixPath
from fractions import Fraction
import ast, collections, hashlib, json, tarfile

ROOT = Path('/private/tmp/hepta-d636-nonhcsn-research-audit-d01ae8c518bc-v1')
P = ROOT / 'd636-nonhcsn-source-audit-v1'
OUT = Path('/private/tmp/hepta-d636-nonhcsn-root-check-d01ae8c518bc-v1')
OUT.mkdir(exist_ok=False)

def need(ok, message):
    if not ok:
        raise RuntimeError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def read(name):
    return json.loads((P / name).read_bytes())

manifest_raw = (P / 'MANIFEST.json').read_bytes()
need(sha(manifest_raw) == 'f5a6b0b051b2016cc7908fc9d9f369d702d614778d575e5731ab5b5d73c7a355', 'manifest changed')
manifest = json.loads(manifest_raw)
entries = {x['path']: x for x in manifest['records']}
need(len(entries) == len(manifest['records']) == 276, 'member count')
entries['MANIFEST.json'] = {'bytes': len(manifest_raw), 'sha256': sha(manifest_raw)}
archive = ROOT / 'D636_NON_HCSN_SOURCE_AUDIT_20261221.tar.gz'
archive_raw = archive.read_bytes()
need(len(archive_raw) == 1302196 and sha(archive_raw) == 'e2f871138258c5c52248f15ea97897ed16e34ab06825ccf9d38c8e30dcc3b8d2', 'archive identity')
seen = set()
with tarfile.open(archive, 'r:gz') as tar:
    for member in tar:
        p = PurePosixPath(member.name)
        need(not p.is_absolute() and '..' not in p.parts and p.parts[0] == P.name, 'unsafe member')
        if member.isdir():
            continue
        need(member.isfile(), 'nonregular member')
        name = '/'.join(p.parts[1:])
        need(name in entries and name not in seen, 'unlisted/repeated member')
        raw = tar.extractfile(member).read()
        need(len(raw) == entries[name]['bytes'] and sha(raw) == entries[name]['sha256'], 'member identity')
        need(not (P / name).is_symlink() and (P / name).read_bytes() == raw, 'disk identity')
        seen.add(name)
need(seen == set(entries), 'archive incomplete')
need({str(f.relative_to(P)) for f in P.rglob('*') if f.is_file()} == seen, 'unlisted disk files')
tree = read('research_d636.json')
need(tree['sha'] == 'aeec7fd06c19bf3d1ba8f0978c0a37374f85486b' and tree['truncated'] is False and len(tree['tree']) == 3013, 'fixed tree identity')
index = {'research/' + x['path']: x for x in tree['tree']}
scope = read('NON_HCSN_SCOPE.json')
delta = read('research_delta.json')
need(len(delta) == 359 and len(scope['entries']) == 341, 'delta scope')
need(sum(x['before'] is None for x in delta) == 356, 'added scope')
need(sum(x['change_kind'] == 'added' for x in scope['entries']) == 340, 'nonHCSN added scope')
for item in scope['entries']:
    need(item['after'] == index[item['path']], 'scope differs from complete tree')
    need('hcsn' not in item['path'].split('/')[1].lower(), 'excluded HCSN leakage')
verified = read('VERIFIED_ALL_SOURCES.json')
need(len(verified['files']) == 216 and len({x['blob'] for x in verified['files']}) == 211, 'retrieval scope')
for item in verified['files']:
    raw = (P / 'source' / item['path']).read_bytes()
    need(len(raw) == item['bytes'] and sha(raw) == item['sha256'], 'source bytes')
    blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
    need(blob == item['blob'], 'source Git identity')
    if not item['path'].startswith('prior/'):
        need(index[item['path']]['sha'] == blob and index[item['path']]['size'] == len(raw), 'source vs fixed tree')
need(sum(x['bytes'] for x in verified['files']) == 1750698, 'source bytes total')
prefix = 'source/research/wsp_fixed_c_terminal_305_controller_20261221_0b80/rog_audit_migration_v6/final_results/data/'
rows = [json.loads(x) for x in (P / (prefix + 'ROOT_CLASSIFICATION_305.jsonl')).read_text().splitlines()]
bad = [json.loads(x) for x in (P / (prefix + 'OWN_FAMILY_IMPOSSIBILITY_66.jsonl')).read_text().splitlines()]
summary = read(prefix + 'RESULT_SUMMARY.json')
need([x['index'] for x in rows] == list(range(305)) and len({x['case_id'] for x in rows}) == 305, '305 complete axis')
need(sum(x['eta_count'] for x in rows) == 1044 and sum(x['root_gate'] for x in rows) == 232, 'fixedC counts')
need(sum(x['laws']['learned']['root_gate'] for x in rows) == 239, 'own pass count')
need(sum(x['laws']['independent']['root_gate'] for x in rows) == 235, 'independent pass count')
need(sum(bool(x['laws']['independent']['risk_bad']) for x in rows) == 12, 'tail failures')
need(len(bad) == 66, 'own failure count')
for x in bad:
    need(Fraction(x['exact_own_optimum']) - max(Fraction(x['own_e6_mean']), Fraction(x['own_r3_mean'])) == Fraction(x['margin_to_stronger_own_baseline']) < 0, 'saved margin identity')
need(summary['counts'] == read('CURRENT_AUDIT_CHECKS.json')['fixed_c']['counts'], 'summary agreement')
coverage = read('READ_COVERAGE.json')
need(len(set(coverage['full_text_blobs'])) == 41 and len(coverage['field_level_reads']) == 9, 'semantic coverage')
test_source = (P / 'source/research/wsp_root_aware_three_arm_20261221_0b80/root_aware_edit/test_evaluation_vector_shape.py').read_bytes()
test_tree = ast.parse(test_source)
test_names = [n.name for n in ast.walk(test_tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith('test_')]
need(len(test_names) == 14, 'new test source count')
jobs = Path('/Users/qianqi/.local/state/hepta-runtime-mac-worker/jobs')
authority = []
for job in ['1a29c8e156d-d253-87e6', '1a29c93ddab-d253-888e']:
    raw = (jobs / job / 'exit.json').read_bytes()
    status = json.loads(raw)
    need(status['exit_code'] == 0 and not status.get('timed_out') and not status.get('cancelled'), 'audit/seal authority')
    authority.append({'job': job, 'exit_sha256': sha(raw), 'exit_code': 0})
report = {'schema': 'hepta.d636.nonhcsn.root-package-check.v1', 'archive_sha256': sha(archive_raw),
 'manifest_sha256': sha(manifest_raw), 'archive_members': len(seen), 'archive_matches_disk': True,
 'fixed_commit': 'd636347fce6be76881ec890a65a1e9b12fea583e', 'complete_tree_entries': 3013,
 'delta_entries': 359, 'nonhcsn_entries': 341, 'retrieved_source_paths': 216, 'retrieved_unique_blobs': 211,
 'full_text_semantic_blobs_in_original_review': 41, 'field_semantic_blobs_in_original_review': 9,
 'fixed_c_worlds': 305, 'eta_subproblems': 1044, 'joint_pass': 232, 'own_pass': 239,
 'independent_pass': 235, 'own_saved_negative_margin_equalities': 66, 'independent_tail_failures': 12,
 'new_test_methods_in_source_not_executed': test_names, 'authority': authority,
 'new_model_or_solver_or_training_runs': 0, 'all_341_file_bodies_semantically_reviewed': False,
 'all_original_LP_optimality_proofs_recomputed': False, 'checker_sha256': sha(Path(__file__).read_bytes())}
(OUT / 'ROOT_D636_NONHCSN_CHECK.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
print(json.dumps({'report_sha256': sha((OUT / 'ROOT_D636_NONHCSN_CHECK.json').read_bytes())}))
