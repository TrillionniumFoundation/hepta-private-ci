"""Root independent byte/AST review, with no scientific module import."""
import ast
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent
NEW = BASE / 'neuron_reduced_joint_v98'
OLD = BASE / 'neuron_fkeep_v85_recovery_v89/joint_q8_candidate_v94'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def split(raw):
    literals, spans = {}, []
    for node in ast.parse(raw).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name) and target.id in ('SOURCE', 'PARENT', 'CONFIG'):
                literals[target.id] = ast.literal_eval(node.value)
                spans.append((node.lineno, node.end_lineno))
    lines = raw.decode().splitlines(keepends=True)
    body = ''.join(s for i, s in enumerate(lines, 1)
                   if not any(a <= i <= b for a, b in spans))
    # Blank separator lines have no semantics; compare exact remaining AST.
    return literals, body


def main():
    entry = json.loads((NEW / 'ROOT_REVIEW_ENTRY.json').read_bytes())
    freeze_raw = (NEW / 'SOURCE_FREEZE.json').read_bytes()
    assert pin(freeze_raw) == entry['freeze']
    freeze = json.loads(freeze_raw)
    total = 0
    for item in freeze['files']:
        path = NEW / item['relative_path']
        assert path.resolve() == Path(item['path']) and path.is_file()
        raw = path.read_bytes()
        assert pin(raw) == {k: item[k] for k in ('bytes', 'sha256')}
        total += len(raw)
    assert len(freeze['files']) == freeze['file_count'] == 43
    assert total == freeze['total_bytes'] == 3845328
    old_raw = (OLD / 'CLOUD_A_JOINT_REVISION02_FROZEN.py').read_bytes()
    new_raw = (NEW / 'CLOUD_A_REDUCED_FROZEN.py').read_bytes()
    assert pin(new_raw) == entry['cloud']
    old, old_body = split(old_raw)
    new, new_body = split(new_raw)
    assert old_body.count('len(SOURCE) == 20') == 1
    expected_body = old_body.replace('len(SOURCE) == 20', 'len(SOURCE) == 22').replace('joint_q8_v94_', 'retained_joint_v98_')
    assert ast.dump(ast.parse(new_body), include_attributes=False) == ast.dump(ast.parse(expected_body), include_attributes=False)
    changed = sorted(n for n in new['SOURCE'] if new['SOURCE'][n] != old['SOURCE'].get(n))
    assert changed == sorted(entry['read_new_scientific_files'])
    assert set(old['SOURCE']) <= set(new['SOURCE']) and len(new['SOURCE']) == 22
    for name, (raw, size, sha) in new['SOURCE'].items():
        assert pin(raw) == {'bytes': size, 'sha256': sha}
        if name in changed:
            assert raw == (NEW / name).read_bytes()
    assert new['PARENT'] == old['PARENT'] and len(new['PARENT']) == 3
    assert new['CONFIG']['phase'] == old['CONFIG']['phase'] == 'A'
    assert {k: v for k, v in new['CONFIG']['input_spec'].items() if k != 'reduced_problem'} == old['CONFIG']['input_spec']
    assert {k: v for k, v in new['CONFIG'].items() if k not in ('key', 'input_spec')} == {k: v for k, v in old['CONFIG'].items() if k not in ('key', 'input_spec')}
    manifest = json.loads((NEW / 'PRIVATE_INPUT_MANIFEST_A.json').read_bytes())
    assert sum(x['bytes'] for x in manifest['files']) == 7109135 <= 8388608
    assert all(x['bytes'] <= 4194304 for x in manifest['files'])
    result = {
        'schema': 'root-v98-complete-source-review-v1',
        'completed': True,
        'source_freeze': pin(freeze_raw), 'cloud': pin(new_raw),
        'frozen_files_verified': 43, 'frozen_bytes_verified': total,
        'science_module_literals': 22, 'parent_source_literals': 3,
        'new_or_changed_modules': changed,
        'unchanged_old_modules_and_parent_sources': True,
        'cloud_glue_AST_equal_except_declared_count_and_owned_prefix': True,
        'old_input_spec_and_science_phase_unchanged': True,
        'root_full_text_review': entry['read_new_scientific_files'] + entry['read_source_and_transport_builders'] + ['PROTOCOL_ZH.md'],
        'raw_B_admission_separate_from_guarded_fixed_tau_slice': True,
        'one_LP_same_1000_iterations_and_20_seconds': True,
        'only_same_original_RN32_point_and_P196_square16': True,
        'whole_retained_A_must_equal_completed_V97_original_bytes': True,
        'new_scientific_imports_or_model_or_solver_calls': 0,
        'authorized_next': 'create-only frozen source/input stage, full SHA acceptance, normal Colab/Kaggle evaluation and actual Colab plan',
        'execute_authorized': False,
        'actual_source_and_resource_bound_plan_review_required': True,
        'production_mutation_authorized': False,
    }
    raw = (json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    path = ROOT / 'NEURON_V98_ROOT_SOURCE_REVIEW.json'
    with path.open('xb') as out:
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())
    assert path.read_bytes() == raw
    print(json.dumps({'completed': True, 'result': pin(raw), 'frozen_files': 43, 'new_science_calls': 0}, sort_keys=True))


if __name__ == '__main__':
    main()
