"""Pin the root-reviewed public V94 increment; no experiment is imported."""
from pathlib import Path
import ast
import hashlib
import json
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PREFIX = 'qualification/wsp_research_continuation_20261220_v94_6016'
CURRENT = 'qualification/wsp_current_checkpoint_study_20261218_6016/Hepta_Weight_Space_Programming_Research_20261218_ZH.md'
BASE = '8dfcedc2f4fc5dc19a04590c583505463b018399'
HBASE = ROOT / 'root_wsp_v72/native_cohort3072_v76/hia_owned_bridge_v86_recovered/f64_target012_source_plan_v10/fresh_quality_v11'
files, groups = [], []


def add(source, target, expected=None):
    source = Path(source)
    assert source.is_file() and not source.is_symlink(), source
    raw = source.read_bytes()
    pin = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
    if expected:
        assert pin == {k: expected[k] for k in pin}, source
    path = target if target == CURRENT else PREFIX + '/' + target
    assert path not in {e['path'] for e in files}, path
    assert not Path(path).is_absolute() and '..' not in Path(path).parts
    assert '.private.' not in source.name
    assert source.suffix not in ('.safetensors', '.f32le', '.f64le', '.bin')
    if source.suffix == '.zip':
        assert target == 'native_hia/q147_native_preflight_v12/provenance/PUBLIC_EXECUTED_SOURCE.zip'
        assert pin == {'bytes': 39744, 'sha256': 'f5422a0bcf4d39bec265723b5073d81bbdd940fa8f35846129f35f8fe029e66e'}
        with zipfile.ZipFile(source) as archive:
            for name in archive.namelist():
                assert not Path(name).is_absolute() and '..' not in Path(name).parts
                assert Path(name).suffix in ('.py', '.json', '.md', '.hepta', '.diff')
                archive.read(name)
    elif source.suffix != '.png':
        raw.decode('utf-8')
    if source.suffix == '.py':
        ast.parse(raw, filename=str(source))
    files.append({'source': str(source), 'path': path, **pin})


maps = [
    ('b49', HERE / 'b49_boundary_repair/PUBLIC_WHITELIST.json', '1e6e6b1c9a218b3face7d1d542f8f266795e930d40555fb4b0e1b0a9b5d2c52f'),
    ('neuron_v98', ROOT / 'neuron_reduced_joint_v98/PUBLIC_WHITELIST.json', '83a2c5934e2e37d7be8b337cdd8fc4158e5396e5110a710dc2a8600934c32ab9'),
    ('affine', ROOT / 'neuron_reduced_joint_v98/AFFINE_CELL_PUBLIC_WHITELIST.json', '747b0c5d196727f542ee8a8af05bf08d09bd88ba9e37b0c5bafc81e3068f6465'),
    ('new32_tokenizer', ROOT / 'wsp_new_country_benchmark_v93/tokenizer_transport_recovery_v2r1/public_actual/PUBLIC_WHITELIST.json', '325868c1fb5d7a187358981e4150ce73568dde350b8931eba98a36b60ebd3ab3'),
    ('hia_v12', HBASE / 'hia_numeric_preflight_v12/public_v94/PUBLICATION_MAP.json', 'b737748020c925b2506b11e04d2c3b58067d8662289abf315f2640d85b7a4ee4'),
    ('hia_v11_recovery', HBASE / 'afteronly_retained_v1/public_recovery_v94/PUBLICATION_MAP.json', '0815c446ac36884b01ff5847f31ee322f0cbb132598000f3e33b9b8e088188cf'),
]
for kind, path, sha in maps:
    raw = path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == sha, path
    entries = json.loads(raw)['files']
    first = len(files)
    for item in entries:
        if kind == 'b49':
            source, target = item['source'], item['target']
        elif kind == 'neuron_v98':
            source, target = item['source_path'], item['public_path']
        elif kind == 'affine':
            source, target = ROOT / item['path'], 'neuron_reduced_joint_v98/' + item['public_name']
        elif kind == 'new32_tokenizer':
            assert item['repository_relative_path'].startswith(PREFIX + '/')
            source, target = item['local_path'], item['repository_relative_path'][len(PREFIX) + 1:]
        else:
            source, target = item['source'], item['relative_target']
        add(source, target, item)
    groups.append({'name': kind, 'map_bytes': len(raw), 'map_sha256': sha,
                   'files': len(files) - first, 'payload_bytes': sum(e['bytes'] for e in files[first:])})

for name in ['PROOF_ZH.md', 'RESULT_REPORT_ZH.md', 'analyze_saved_mixtures_v1.py',
             'freeze_inputs_only.py', 'FREEZE.json', 'EXECUTION_REQUEST.json',
             'ROOT_PREEXECUTION_REVIEW.json', 'ACTUAL_ACCEPTANCE.json', 'ACTUAL_TOOL_RECEIPT.json',
             'actual_v1/RESULT.json', 'actual_v1/EXACT_RESULTS.json', 'plot_saved_frontier.py',
             'figures/FIGURE_PROVENANCE.json', 'figures/VISUAL_REVIEW.json',
             'figures/NDU_Edit_Adam_Frontier.svg', 'figures/NDU_Edit_Adam_Frontier.png']:
    add(HERE / 'policy_mixture' / name, 'policy_mixture/' + name)
for name in ['INTEGRATION_FINDINGS_ZH.md', 'MAIN_AND_CHANGED_PATHS.json', 'INITIAL_SOURCE_INDEX.json', 'B49_DETAIL_INDEX.json']:
    add(HERE / 'latest_main_845' / name, 'latest_main_845/' + name)
for name in ['HIA_V12_25CASE_ROOT_REVIEW.json', 'HIA_V12_ROOT_ACTUAL_RESULT_REVIEW.json',
             'NEURON_V98_ROOT_SOURCE_REVIEW.json', 'NEURON_V98_ROOT_ACTUAL_PLAN_REVIEW.json',
             'NEURON_V99_ROOT_SOURCE_REVIEW.json', 'NEURON_V99_ROOT_ACTUAL_PLAN_REVIEW.json',
             'W_NEW32_TOKENIZER_R2R1_ROOT_REVIEW.json', 'W_NEW32_TOKENIZER_FIXTURE_R2_ROOT_REVIEW.json',
             'W_NEW32_R2R1_BINDER_ROOT_REVIEW.json', 'review_tokenizer_fixture_r2.py',
             'review_tokenizer_r2r1.py', 'review_v98_source.py', 'V94_DELTA_ZH.md']:
    add(HERE / name, name)
add(HERE / 'publication_document/README.md', 'README.md')
add(HERE / 'publication_document' / Path(CURRENT).name, CURRENT)
for name in ['prepare_publication_selection_v94.py', 'assemble_publication_v94.py', 'update_canonical_v94.py']:
    add(HERE / name, 'publication_source/' + name)

review = {
    'schema': 'wsp-v94-root-publication-review-v1', 'reviewer': 'root',
    'public_repository': True, 'base_commit': BASE, 'groups': groups,
    'file_count_before_this_review': len(files), 'all_declared_payload_pins_verified': True,
    'python_sources_AST_parsed_only': True, 'private_originals_excluded': True,
    'one_binary_source_archive_and_one_presentation_PNG_explicitly_allowed': True,
    'B49_actual_original_producer_accepted': True,
    'native_q147_arithmetic_qualified_but_transaction_integration_not_yet_executed': True,
    'V11_502_and_V12_166_originals_retained_and_afteronly_verified': True,
    'new32_status_at_report_freeze': 'tokenizer admitted; fixed three-arm quality not executed',
    'V98_actual_preworker_failure_not_solver_infeasibility': True,
    'no_new_scientific_execution_from_publication': True,
    'publication_scope': 'source, proofs, public projections, actual aggregate evidence, unchanged historical limits',
}
review_path = HERE / 'ROOT_PUBLICATION_REVIEW.json'
with review_path.open('x') as stream:
    json.dump(review, stream, ensure_ascii=False, indent=2)
    stream.write('\n')
add(review_path, 'ROOT_PUBLICATION_REVIEW.json')
selection = {'schema': 'wsp-v94-publication-selection-v1', 'reviewer': 'root',
             'public_repository': True, 'base_commit': BASE,
             'private_originals_excluded': True, 'files': files}
assert len(files) < 235
with (HERE / 'PUBLICATION_SELECTION.private.json').open('x') as stream:
    json.dump(selection, stream, ensure_ascii=False, indent=2)
    stream.write('\n')
print(json.dumps({'files': len(files), 'bytes': sum(e['bytes'] for e in files),
                  'groups': groups, 'scientific_calls': 0}))
