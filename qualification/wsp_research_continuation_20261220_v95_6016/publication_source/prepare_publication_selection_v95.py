"""Pin the reviewed public V95 increment, without scientific execution."""
from pathlib import Path
import ast
import hashlib
import json

HERE = Path(__file__).resolve().parent
PREFIX = 'qualification/wsp_research_continuation_20261220_v95_6016'
CURRENT = 'qualification/wsp_current_checkpoint_study_20261218_6016/Hepta_Weight_Space_Programming_Research_20261218_ZH.md'
BASE = '149aca7947b89795f64b836481c9c6b151d6b8c4'
entries, groups = [], []


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def add(source, target, expected=None):
    source = Path(source)
    assert source.is_file() and not source.is_symlink()
    assert '.private.' not in source.name
    assert source.suffix not in ('.zip', '.xz', '.gz', '.bin', '.safetensors', '.f32le', '.f64le', '.u8')
    raw = source.read_bytes()
    raw.decode('utf-8')
    if expected is not None:
        assert pin(raw) == {k: expected[k] for k in ('bytes', 'sha256')}, source
    if source.suffix == '.py':
        ast.parse(raw, filename=str(source))
    path = target if target == CURRENT else PREFIX + '/' + target
    assert not Path(path).is_absolute() and '..' not in Path(path).parts
    assert path not in {x['path'] for x in entries}, path
    entries.append({'source': str(source.resolve()), 'path': path, **pin(raw)})


approved_raw = (HERE / 'APPROVED_PUBLIC_GROUPS.private.json').read_bytes()
approved = json.loads(approved_raw)
assert approved['root_reviewed'] is True and approved['base_commit'] == BASE
for group in approved['groups']:
    raw = Path(group['map_path']).read_bytes()
    assert pin(raw) == group['map_identity']
    first = len(entries)
    for item in json.loads(raw)['files']:
        add(item[group['source_key']], item[group['target_key']], item)
    groups.append({'name': group['name'], 'map': pin(raw), 'files': len(entries)-first,
                   'bytes': sum(x['bytes'] for x in entries[first:])})

for name in ('STORAGE32_OPTIMALITY_ZH.md', 'STORAGE32_OPTIMALITY_BOUND.json', 'bound_storage32_saved.py'):
    add(HERE / 'b49_storage32' / name, 'b49_storage32/' + name)
for name in ('Q147_B49_COMPOSITION_ZH.md', 'Q147_B49_DISJOINT_BUDGET_RESULT.json', 'analyze_disjoint_q_b_budget.py'):
    add(HERE / name, name)
for name in ('INTEGRATION_FINDINGS_ZH.md', 'INITIAL_INDEX.json', 'SOURCE_INDEX.json'):
    add(HERE / 'latest_main_165' / name, 'latest_main_165/' + name)
for source in sorted((HERE / 'latest_main_165/sources').rglob('*')):
    if source.is_file():
        add(source, 'latest_main_165/' + str(source.relative_to(HERE / 'latest_main_165')))
for name in ('READONLY_FINDINGS_ZH.md', 'PUBLIC_SUMMARY.json', 'project_readonly_status.py'):
    add(HERE / 'pocket4_readonly_v95' / name, 'pocket4_readonly_v95/' + name)

review_names = [
    'HIA_B49_NATIVE_ACTUAL_ROOT_REVIEW.json', 'HIA_B49_NORMAL_CARRIER_ROOT_REVIEW.json',
    'HIA_B49_PROFILE_ROOT_SOURCE_REVIEW.json', 'HIA_V13_HOST_ACTUAL_ROOT_REVIEW.json',
    'HIA_V13_HOST_ROOT_REVIEW.json', 'HIA_V13_LIFECYCLE_SOURCE_ROOT_REVIEW.json',
    'HIA_V13_ADMISSION_R2_ROOT_SOURCE_REVIEW.json', 'HIA_V13_R2_LIFECYCLE_ROOT_SOURCE_REVIEW.json',
    'HIA_V13_R2_LIVE_FAILURE_PUBLIC.json',
    'NEURON_V99_ACTUAL_ROOT_REVIEW.json', 'NEURON_V101_SOURCE_ROOT_REVIEW.json',
    'NEURON_V101_ACTUAL_PLAN_ROOT_REVIEW.json', 'NEURON_V101_ACTUAL_ROOT_REVIEW.json',
    'NEURON_V100_FULL_SOURCE_ROOT_REVIEW.json', 'W_H2_ACTUAL_PLAN_ROOT_REVIEW.json',
    'W_H2_AFTER_ONLY_SOURCE_ROOT_REVIEW.json', 'W_H2_EXECUTE_CONTROL_ROOT_REVIEW.json',
    'W_H2_PARENT_MEASUREMENT_ROOT_REVIEW.json', 'H13_SOURCE_HOST_AND_H2_STATUS_PUBLIC_ROOT_REVIEW.json',
    'review_hia_b49_actual.py', 'review_v101_actual.py', 'review_v100_frozen_source.py',
    'V95_DELTA_ZH.md', 'V95_RUNTIME_AND_VALIDATION_ZH.md', 'V95_STATUS_CLOSEOUT_ZH.md']
for name in review_names:
    add(HERE / name, name)
add(HERE / 'publication_document/README.md', 'README.md')
add(HERE / 'publication_document' / Path(CURRENT).name, CURRENT)
for name in ('prepare_publication_selection_v95.py', 'assemble_publication_v95.py', 'update_canonical_v95.py'):
    add(HERE / name, 'publication_source/' + name)
review = {'schema': 'wsp-v95-root-publication-review-v1', 'reviewer': 'root',
    'base_commit': BASE, 'public_repository': True, 'approved_group_manifest': pin(approved_raw),
    'groups': groups, 'file_count_before_this_review': len(entries),
    'all_declared_payload_pins_verified': True, 'Python_AST_parsing_only': True,
    'private_originals_and_model_weights_excluded': True,
    'B49_actual_RN32_and_original_producer_results_complete': True,
    'B49_continuous_lower_bound_reused_with_explicit_provenance_limit': True,
    'Q_B_joint_budget_is_not_joint_NDU_result': True,
    'HIA_native_math_host_fixtures_and_failed_live_reported_separately': True,
    'V101_diagnostic_does_not_admit_full_runtime': True,
    'new32_cloud_finished_but_collect_failed_quality_unread_at_snapshot': True,
    'Pocket4_three_independent_files_full_read_and_adapter_identity_unchanged': True,
    'no_new_scientific_execution_from_publication': True}
path = HERE / 'ROOT_PUBLICATION_REVIEW.json'
with path.open('x') as stream:
    json.dump(review, stream, ensure_ascii=False, indent=2)
    stream.write('\n')
add(path, path.name)
assert len(entries) < 235 and sum(x['bytes'] for x in entries) < 15000000
selection = {'schema': 'wsp-v95-publication-selection-v1', 'reviewer': 'root',
    'public_repository': True, 'base_commit': BASE, 'private_originals_excluded': True, 'files': entries}
with (HERE / 'PUBLICATION_SELECTION.private.json').open('x') as stream:
    json.dump(selection, stream, ensure_ascii=False, indent=2)
    stream.write('\n')
print(json.dumps({'files': len(entries), 'bytes': sum(x['bytes'] for x in entries), 'groups': groups, 'scientific_calls': 0}))
