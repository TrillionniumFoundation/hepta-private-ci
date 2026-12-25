"""Prepare the root-reviewed allowlist; never import or run experiment code."""
from pathlib import Path
import ast
import hashlib
import json

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PREFIX = 'qualification/wsp_research_continuation_20261220_v93_6016'
CURRENT = 'qualification/wsp_current_checkpoint_study_20261218_6016/Hepta_Weight_Space_Programming_Research_20261218_ZH.md'
files, groups = [], []


def add(source, target, expected=None):
    source = Path(source)
    raw = source.read_bytes()
    pin = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
    if expected:
        assert pin == {k: expected[k] for k in pin}, source
    path = target if target == CURRENT else PREFIX + '/' + target
    assert path not in {e['path'] for e in files}, path
    assert not source.is_symlink()
    assert '.private.' not in source.name and source.suffix not in ('.zip', '.safetensors', '.f32le', '.f64le', '.bin')
    assert not any(p in ('inputs', 'retained_originals', '__pycache__') for p in source.relative_to(ROOT).parts)
    if source.suffix == '.py':
        ast.parse(raw, filename=str(source))
    files.append({'source': str(source), 'path': path, **pin})


act = [
    'RESULT_REPORT_ZH.md', 'METHOD_AND_PREFROZEN_SCOPE_ZH.md',
    'INPUT_RECOVERY.json', 'prepare_saved_act40_inputs_v1.py', 'freeze_exact_act40_v1.py',
    'exact_act40_radius_v1.py', 'PROTOCOL_FROZEN.json', 'EXECUTION_REQUEST.json',
    'EXECUTION_TOOL_RECEIPT.json', 'actual_radius_v1/RESULT.json', 'actual_radius_v1/PER_ROW.json',
    'derive_act40_cost_v1.py', 'COST_IMPLICATION_FROZEN.json', 'COST_EXECUTION_TOOL_RECEIPT.json',
    'actual_cost_implication_v1/RESULT.json',
    'derive_upstream_drift_v1.py', 'UPSTREAM_DRIFT_METHOD_ZH.md', 'UPSTREAM_DRIFT_FROZEN.json',
    'UPSTREAM_DRIFT_EXECUTION_REQUEST.json', 'UPSTREAM_DRIFT_ROOT_SOURCE_REVIEW.json',
    'UPSTREAM_DRIFT_EXECUTION_TOOL_RECEIPT.json', 'actual_upstream_drift_v1/RESULT.json',
    'actual_upstream_drift_v1/PER_ROW.json',
]
for name in act:
    add(HERE / 'pocket4_act_head' / name, 'pocket4_act_head/' + name)
for name in ['RESULT_REPORT_ZH.md', 'METHOD_AND_PROTOCOL_ZH.md', 'check_terminal_root_v1.py',
             'INPUT_PINS.json', 'PROTOCOL_FROZEN.json', 'EXECUTION_TOOL_RECEIPT.json',
             'actual_v1/RESULT.json', 'retained_source/exact_graph.py', 'retained_source/value_core.py']:
    add(HERE / 'terminal_reachability' / name, 'terminal_reachability/' + name)
for name in ['READONLY_FINDINGS_ZH.md', 'PUBLIC_SUMMARY.json', 'INPUT_FOLLOWUP_PUBLIC.json']:
    add(HERE / 'pocket4_readonly_v93' / name, 'pocket4_readonly_v93/' + name)
for name in ['INTEGRATION_FINDINGS_ZH.md', 'COMPLETE_CHANGED_PATHS.json', 'RESEARCH_SUBTREE_INVENTORY.json']:
    add(HERE / 'latest_main_f916' / name, 'latest_main_f916/' + name)
for name in ['HIA_V11_ROOT_HOST_REVIEW.json', 'HIA_V11_ROOT_LIVE_REVIEW.json',
             'HIA_V11_ROOT_STATISTICS_REVIEW.json', 'W_NEW32_ROOT_TOKENIZER_REVIEW.json']:
    add(HERE / name, name)
add(HERE / 'ROOT_PRIMARY_SOURCE_REVIEW_ZH.md', 'official_country_holdout_source/ROOT_PRIMARY_SOURCE_REVIEW_ZH.md')
add(HERE / 'V93_DELTA_ZH.md', 'V93_DELTA_ZH.md')
add(HERE / 'publication_document/README.md', 'README.md')
add(HERE / 'publication_document' / Path(CURRENT).name, CURRENT)
for name in ['assemble_publication_v93.py', 'prepare_publication_selection_v93.py', 'update_canonical_v93.py']:
    add(HERE / name, 'publication_source/' + name)

maps = [
    ('official_country_holdout_source', ROOT / 'wsp_D8_v92_official_holdout_source/PUBLICATION_WHITELIST.json',
     'ebdb37b4a761218853b18a7b26c1ab33e85b58a9d8c2cd712cbbf47e2c2855e0', 'official'),
    ('hia_fresh_quality_v11', ROOT / 'root_wsp_v72/native_cohort3072_v76/hia_owned_bridge_v86_recovered/f64_target012_source_plan_v10/fresh_quality_v11/publication_v93_core/PUBLICATION_MAP.json',
     'd7dbfe8a2ef1e26f89d2a21a01f1303b719b0c07f69610aa24e94679b66d828a', 'hia'),
    ('neuron_lp_reduction_v97', ROOT / 'neuron_lp_reduction_v97/PUBLIC_WHITELIST.json',
     'b50cdccef25b0c23dfa00017cdaa00670312bea32fd5eb4cd3380a8eac3a0d04', 'neuron'),
    ('new32_benchmark_source', ROOT / 'wsp_new_country_benchmark_v93/PUBLICATION_WHITELIST_V93.json',
     '27312b211495fdc807ed1d3d629e7cffa065ddcc89ad5f601b800693fbaac7f1', 'new32'),
]
for name, path, expected, kind in maps:
    raw = path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == expected, path
    entries = json.loads(raw)['files']
    first = len(files)
    for item in entries:
        if kind == 'official':
            target, source = 'official_country_holdout_source/' + item['destination'], item['source']
        elif kind == 'hia':
            target, source = item['relative_target'], item['source']
        elif kind == 'neuron':
            target, source = item['target'], item['source']
        else:
            assert item['repository_relative_path'].startswith(PREFIX + '/')
            target = item['repository_relative_path'][len(PREFIX) + 1:]
            source = item['local_path']
        add(source, target, item)
    groups.append({'name': name, 'source_map_bytes': len(raw), 'source_map_sha256': expected,
                   'files': len(files) - first,
                   'payload_bytes': sum(e['bytes'] for e in files[first:])})

review = {
    'schema': 'wsp-v93-root-publication-review-v1', 'reviewer': 'root',
    'public_repository': True, 'base_commit': '9d7ca3f8ad8ba3cb2064d35fa703a7a394c52c22',
    'groups': groups, 'file_count_before_this_review': len(files),
    'all_declared_payload_pins_verified': True, 'python_sources_AST_parsed_only': True,
    'private_originals_excluded': True, 'full_runtime_native_claimed': False,
    'new32_status_in_this_increment': 'fixed source only; tokenizer separately authorized, no new quality result',
    'hia_archive_scope': 'remote complete502 originals; local recovery tracked separately',
    'neuron_archive_scope': 'complete37 originals and68 blocks locally verified',
    'no_new_scientific_execution_from_publication': True,
    'publication_scope': 'source, public projections, exact aggregate results and retained historical limitations',
}
review_path = HERE / 'ROOT_PUBLICATION_REVIEW.json'
with review_path.open('x') as stream:
    json.dump(review, stream, ensure_ascii=False, indent=2)
    stream.write('\n')
add(review_path, 'ROOT_PUBLICATION_REVIEW.json')
selection = {'schema': 'wsp-v93-publication-selection-v1', 'reviewer': 'root',
             'public_repository': True, 'base_commit': review['base_commit'],
             'private_originals_excluded': True, 'files': files}
assert len(files) < 235
with (HERE / 'PUBLICATION_SELECTION.private.json').open('x') as stream:
    json.dump(selection, stream, ensure_ascii=False, indent=2)
    stream.write('\n')
print(json.dumps({'files': len(files), 'bytes': sum(e['bytes'] for e in files),
                  'groups': groups, 'scientific_calls': 0}))
