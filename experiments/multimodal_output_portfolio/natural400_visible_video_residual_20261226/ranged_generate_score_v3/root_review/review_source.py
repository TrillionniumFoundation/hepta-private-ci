"""Read-only source and evidence review; never imports a candidate module."""
from pathlib import Path
import ast
import hashlib
import json

W = Path('/workspace/scratch/29c21622cfa1')
R = Path(__file__).resolve().parent
G = W / 'repo_audit_range_generate_group_v3'
S = G / 'source'
OLD = W / 'repo_audit_range_generate_recovered_v2'
CHECKS = []

def read(path):
    return json.loads(path.read_bytes())

def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def check(name, condition, details=None):
    CHECKS.append({'name': name, 'passed': bool(condition), 'details': details})
    if not condition:
        raise AssertionError(name)

def put(name, obj):
    (R / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n')

mf = read(S / 'SOURCE_MANIFEST.json')
check('explicit_v3_manifest', mf['schema'] == 'natural400.ranged-generate-score.source.v3')
check('manifest_original_identity', pin((S / 'SOURCE_MANIFEST.json').read_bytes()) == {
    'bytes': 8509, 'sha256': 'bf6ee97c714432e53f594b57b787700d039ca52fd6b4f9ded7c695340c3bd254'})
members = {x['path']: {k: x[k] for k in ('bytes', 'sha256')} for x in mf['members']}
check('complete_source_members', len(members) == 54 and set(p.name for p in S.iterdir()) == set(members) | {'SOURCE_MANIFEST.json'})
asts = {}
for name, expected in members.items():
    raw = (S / name).read_bytes()
    check('source_identity:' + name, pin(raw) == expected)
    if name.endswith('.py'):
        tree = ast.parse(raw, filename=name)
        compile(tree, name, 'exec')
        asts[name] = tree
check('37_python_ast_compile_only', len(asts) == 37)

delta = read(G / 'metadata/REVIEW_MAP.json')
for row in delta['unchanged']:
    name = row['path']
    check('unchanged_v2:' + name, (S / name).read_bytes() == (OLD / name).read_bytes())
oldmf = read(OLD / 'SOURCE_MANIFEST.json')
for row in oldmf['members']:
    check('frozen_v2_original:' + row['path'], pin((OLD / row['path']).read_bytes()) == {k: row[k] for k in ('bytes', 'sha256')})
check('complete_v2_old_manifest_identity', pin((OLD / 'SOURCE_MANIFEST.json').read_bytes()) == {
    'bytes': 8187, 'sha256': 'b85b417b91cc11a8bf75e0357229fc1d86feb4bb88bee0f94d866872bb908d20'})
protocol = read(S / 'PROTOCOL.json')
for row in protocol['scientific_algorithms']['inherited_members']:
    check('unchanged_original_numeric:' + row['name'], pin((S / row['name']).read_bytes()) == {k: row[k] for k in ('bytes', 'sha256')})
check('V2_fresh_generate_exact', (S / 'fresh_generate.py').read_bytes() == (OLD / 'fresh_generate.py').read_bytes())
check('exact_prior_receipt_fix', (S / 'range_recovered_prior.py').read_bytes() == (W / 'repo_audit_generation_v2_first_failure/source_only_fix/range_recovered_prior.after.py').read_bytes())
check('exact_separate_patch', (G / 'metadata/MINIMAL_ADMISSION_FIX.patch').read_bytes() == (W / 'repo_audit_generation_v2_first_failure/source_only_fix/MINIMAL_ADMISSION_FIX.patch').read_bytes())

shared = read(S / 'GROUP_STORAGE_CONTRACT.json')['shared_modules']
check('five_qualified_modules', len(shared) == 5)
for name, expected in shared.items():
    check('qualified_shared_source:' + name, pin((S / name).read_bytes()) == expected)
check('same_recovered_encoder_storage', shared == read(S / 'ENCODER_RECOVERY_CONTRACT.json')['shared_storage_modules'])
plan = read(S / 'PLAN_FIXED.json')
oldplan = read(OLD / 'PLAN_FIXED.json')
resource_keys = ('work_seconds','cpu_seconds','child_wait_seconds','outer_cpu_seconds','normal_seconds',
    'normal_cpu_percent','normal_memory_bytes','child_memory_bytes','outer_memory_bytes','nice',
    'output_bytes','generation_return_bytes','scoring_return_bytes','prefix_bytes','archive_bytes','free_bytes',
    'network_calls','foundation_forwards','physical_ticks','actor_calls','innovation_calls','c0_calls',
    'parameter_updates','actual_rows','actual_bundles','actual_hard_payloads')
for key in resource_keys:
    check('same_budget_or_scope:' + key, plan[key] == oldplan[key], plan[key])
check('new_output_and_key', plan['output'] != oldplan['output'] and plan['normal_h_idempotency_key'] != oldplan['normal_h_idempotency_key'])
check('same_original_input_words', (G / 'metadata/INPUT_BINDING.proposed.json').read_bytes() == (W / 'root_generation_v2_actual/INPUT_BINDING.root.json').read_bytes())

runner = (S / 'run_range_generate_score.py').read_text()
order = ['payloads=export_payloads', 'stores["generation"].flush("generation_before_final_counts")',
    'actual_generation=gen.record()', 'gen.finish()', 'generation_close=stores["generation"].close()',
    'generation_proof=close_readback', 'targets=release_targets', 'scored=fresh_score.score']
positions = [runner.index(x) for x in order]
check('source_order_export_flush_finish_close_readback_release_score', positions == sorted(positions), order)
release = (S / 'range_target_release.py').read_text()
order2 = ['meter.store.flush("before_private_target_release")', 'private_gate.release(paths,proof,proof_raw)',
    'raw=stable(relative(root,record["name"]),4*1024**2)', 'body=stable(relative(root,item["name"]),32768)']
positions2 = [release.index(x) for x in order2]
check('source_order_durable_release_before_private_opens', positions2 == sorted(positions2), order2)
archive_before = (OLD / 'range_stage_archive.py').read_text()
archive_after = (S / 'range_stage_archive.py').read_text()
check('archive_only_schema_revision', archive_before.replace('.v2', '.v3') == archive_after)
peer = read(W / 'runtime_hia_generation_group_v3_narrow_review/REVIEW.json')
for row in peer['sources']:
    check('peer_pinned_source:' + row['name'], pin((S / row['name']).read_bytes()) == {k: row[k] for k in ('bytes', 'sha256')})
check('peer_zero_execution', peer['scientific_calls'] == peer['candidate_imports'] == peer['source_mutations'] == 0)

put('ROOT_CHECKS.json', CHECKS)
put('ROOT_SOURCE_REVIEW.json', {
    'schema': 'natural400.generation-v3.root-source-review.v1',
    'status': 'SOURCE_ACCEPTED_FOR_PUBLICATION_ACTUAL_EXECUTION_PENDING',
    'source_manifest': pin((S / 'SOURCE_MANIFEST.json').read_bytes()),
    'source_count_including_manifest': 55,
    'python_ast_compile_only': len(asts),
    'root_source_checks': len(CHECKS),
    'checks_passed': all(x['passed'] for x in CHECKS),
    'source_read_and_reviewed': ['run_range_generate_score.py', 'range_group_storage.py',
        'execute_range_generate_score.py', 'range_generation_gate.py', 'range_target_release.py',
        'range_recovered_prior.py delta', 'PLAN_FIXED.json', 'PROTOCOL.json',
        'ROOT_PUBLICATION_TEMPLATE.json', 'RUN_ZH.md', 'source identity and unchanged numerical closure'],
    'qualified_storage_reused_without_reexecution': True,
    'V2_actual_failure_and_all_originals_preserved': True,
    'generation_scoring_calls_expected': '560+18r and 176, r in 0..16',
    'expected_hard_output_scope': {'rows':16,'bundles':48,'payloads':192},
    'target_release_after_all_generation_close_and_readback': True,
    'work_childwait_normal_seconds': [300,330,450],
    'source_only': True,
    'candidate_modules_imported': 0,
    'new_numeric_model_codec_target_calls': 0,
    'remaining_execution_risks': plan['completion_risks'],
    'qualification_scope': 'Actual normal success, full archive and output quality remain separate observations.'})
print(json.dumps({'passed': True, 'source_checks': len(CHECKS), 'python_ast_compile_only': len(asts)}))
