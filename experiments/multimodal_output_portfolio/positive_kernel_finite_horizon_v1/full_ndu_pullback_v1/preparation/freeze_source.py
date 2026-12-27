"""Local metadata/AST freeze only. Never import or execute candidate modules."""
import ast
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
PUBLISHED = WORKSPACE / 'hepta-private-ci/experiments/multimodal_output_portfolio'
OLD = PUBLISHED / 'four_modal_training_20261227/recovery_source_v2r2/source'


def pin(path):
    raw = path.read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def create(name, value):
    raw = (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False)+'\n').encode()
    path = ROOT/name
    with path.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    assert path.read_bytes() == raw
    return pin(path)


assert not (ROOT/'actual_v1').exists()
members = []; trees = {}; imports = {}
for path in sorted((ROOT/'source').rglob('*')):
    if not path.is_file():
        continue
    assert not path.is_symlink()
    name = path.relative_to(ROOT/'source').as_posix()
    raw = path.read_bytes()
    tree = ast.parse(raw, filename=str(path))
    compile(raw, str(path), 'exec')
    trees[name] = tree
    imports[name] = sorted({alias.name for node in ast.walk(tree)
                           if isinstance(node, ast.Import) for alias in node.names}
        | {node.module or '' for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)})
    members.append(dict(name=name, **pin(path)))
assert len(members) == 13 and sum(v['bytes'] for v in members) == 128389
inherited = json.loads((ROOT/'INHERITED_STRICT_SOURCES.json').read_bytes())
for item in inherited['members']:
    expected = {k: item[k] for k in ('bytes', 'sha256')}
    assert pin(ROOT/item['member']) == expected == pin(Path(item['source']))
protocol = json.loads((ROOT/'PROTOCOL.json').read_bytes())
literal = {}
for node in trees['experiment.py'].body:
    if isinstance(node, ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0], ast.Name):
        if node.targets[0].id in ('EXPECTED_MAIN', 'EXPECTED_INNER'):
            literal[node.targets[0].id] = ast.literal_eval(node.value)
assert literal['EXPECTED_MAIN'] == protocol['expected_main_by_case']
assert literal['EXPECTED_INNER'] == protocol['expected_inner_returns']
assert sum(literal['EXPECTED_MAIN'].values()) == 89
assert protocol['expected_named_returns'] + protocol['expected_named_rejections'] == 89
pure = set(trees)-{'mm4_live_reverse.py', 'mm4_training_port.py'}
for name in pure:
    assert not set(imports[name]) & {'numpy', 'torch', 'mm4_live_reverse', 'mm4_training_port'}
manifest = {'schema':'ndu.full-pullback.source-manifest.v1',
    'members':members,'count':len(members),'source_bytes':sum(v['bytes'] for v in members),
    'pure_entry':'run_once.py','pure_child':'experiment.py',
    'vector_entries_not_imported_by_pure':['mm4_live_reverse.py','mm4_training_port.py']}
mf = create('SOURCE_MANIFEST.json', manifest)
old_manifest = OLD/'SOURCE_MANIFEST.json'
assert pin(old_manifest)['sha256'] == '128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0'
declared = json.loads(old_manifest.read_bytes())['files']
assert len(declared) == 80
old_members = []
for name, expected in sorted(declared.items()):
    identity = pin(OLD/name)
    assert identity == {k:expected[k] for k in ('bytes','sha256')}
    old_members.append(dict(name=name, **identity))
old_members.append(dict(name='SOURCE_MANIFEST.json', **pin(old_manifest)))
create('VECTOR_DEPENDENCY_MANIFEST.json', {
    'schema':'ndu.full-pullback.vector-dependencies.v1','root':str(OLD),
    'source_manifest':dict(path=str(old_manifest),**pin(old_manifest)),
    'declared_source_members':80,'manifest_including_members':81,'members':old_members,
    'identity_check_not_full_semantic_rereview':True,
    'future_python_path':[str(OLD/'core'),str(OLD/'research'),str(OLD/'vendor')],
    'pure_qualification_requires_this_tree':False,
    'native_binary_owner_tapes_environment_and_durable_normal_require_separate_admission':True})
full_read = [
 'research/mm4_training.py','research/mm4_direction_math.py','research/mm4_fees.py',
 'core/modal_proposals.py','core/modal_recording.py','core/visible_modal_critic.py',
 'core/modal_execution.py','core/modal_actuators.py','core/modal_finite_objective.py',
 'core/modal_finite_table.py','core/modal_native_adapter.py','core/modal_path_budget.py',
 'vendor/natural400_adaptive_actor_core.py','vendor/natural400_kernel.py',
 'vendor/natural400_input.py','vendor/natural400_learned_composed.py',
 'vendor/natural400_heads.py','vendor/natural400_media.py','vendor/hcsn_weighted_adapter.py',
 'vendor/ndu_weighted_driver.py','vendor/initial_walsh_field.py',
 'vendor/learned_mass_readout.py','vendor/qvi_batch.py',
 'vendor/natural400_objective_adaptive_actor_native.py','vendor/native_c0_client.py']
pins = [dict(path=str(OLD/name),relative=name,read_scope='full during authoring; selected interfaces reread in closure',**pin(OLD/name)) for name in full_read]
extra = [
 (WORKSPACE/'runtime_hia_desktop_cpu_encoder_v1/source/cpu_encode_calls.py','full CPU forward/pooling source; inference_mode boundary'),
 (PUBLISHED/'walsh_native_ndu_real_tree_20261226/input_selection_v2/source/vendor_c0/native_baseline/finite_law_sensitivity.rs','VJP section 339..491 only; rest identity-pinned'),
 (PUBLISHED/'walsh_native_ndu_real_tree_20261226/input_selection_v2/source/vendor_c0/native_patch/codex-rs/hepta-ndu/src/bin/ndu-finite-law-numeric.rs','LINEARIZE/VJP section 58..130 only; rest identity-pinned')]
for path,scope in extra:
    pins.append(dict(path=str(path),read_scope=scope,**pin(path)))
create('SOURCE_PINS.json', {'schema':'ndu.full-pullback.authoring-source-pins.v1',
    'members':pins,'candidate_or_Rust_execution':0,'new_target_body_reads':0,
    'whole_vector_dependency_inventory_is_separate':True})
create('STATIC_REPORT.json', {'schema':'ndu.full-pullback.static-report.v1',
    'passed':True,'source_manifest':mf,'AST_compile_only_modules':len(trees),
    'source_imports_AST':imports,'exact_inherited_strict_modules':2,
    'old_vector_declared_source_identity_checks':80,
    'fixed_named_matrix_from_AST_literals':literal['EXPECTED_MAIN'],
    'fixed_inner_matrix_from_AST_literals':literal['EXPECTED_INNER'],
    'candidate_imports':0,'candidate_calls':0,'cases_or_fixtures_executed':0,
    'FD_VJP_or_native_executions':0,'model_encoder_codec_target_executions':0,
    'actual_output_directory_existed_at_freeze':False,
    'python':sys.version,'static_compilation_is_not_numeric_qualification':True})
print(json.dumps({'passed':True,'source_manifest':mf,'source_members':13,
                  'source_bytes':128389,'candidate_imports':0,'candidate_calls':0},sort_keys=True))
