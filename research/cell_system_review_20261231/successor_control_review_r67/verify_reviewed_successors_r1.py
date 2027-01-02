#!/usr/bin/env python3
"""Independent byte/AST reconciliation of ACT preparation R1 and selection20 R1."""
from pathlib import Path
import ast
import hashlib
import json
import zipfile

ROOT = Path(__file__).resolve().parent
ACT = Path('/tmp/hepta-a77714-act-preparation-final-r1')
SEL = Path('/tmp/hepta-a77714-artifact-selection17-control-r1/final')
OLDSEL = Path('/tmp/hepta-a77714-r30/artifact_selection17_control_r0')


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def blob(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()


def functions(raw):
    tree = ast.parse(raw)
    text = raw.decode()
    return {n.name: (ast.dump(n, include_attributes=False), ast.get_source_segment(text, n))
            for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}


def main():
    actroot = ACT / 'frozen/capsule'
    manifest = json.loads((actroot / 'CAPSULE_MANIFEST.json').read_text())
    assert len(manifest['files']) == 77
    assert {p.relative_to(actroot).as_posix() for p in actroot.rglob('*') if p.is_file()} == set(manifest['files']) | {'CAPSULE_MANIFEST.json'}
    payload = {n: (actroot / n).read_bytes() for n in manifest['files']}
    assert all(pin(raw) == manifest['files'][n] for n, raw in payload.items())
    with zipfile.ZipFile('/tmp/hepta-a77714-act-preparation-original-r0/CLOSED_RAW.original.zip') as z:
        original_manifest = json.loads(z.read('published_capsule/CAPSULE_MANIFEST.json'))
        original = {n: z.read('published_capsule/' + n) for n in original_manifest['files']}
        assert len(original) == 64
        assert all(pin(raw) == original_manifest['files'][n] for n, raw in original.items())
        assert all(raw == (ACT / 'original_r0/capsule' / n).read_bytes() for n, raw in original.items())
    changed = {n for n, raw in original.items() if payload[n] != raw}
    four = {'controls/qualification_common.py', 'controls/preparation_common.py',
            'controls/read_preparation.py', 'controls/verify_download.py'}
    assert changed == four | {'PROTOCOL.json', 'BINDING.json'}
    repair = Path('/tmp/hepta-a77714-act-preparation-symlink-repair-r1/source')
    for n in four:
        raw = payload[n]
        if n.endswith('/qualification_common.py'):
            old = b'"preparation-only":"hepta-fee-act-production-preparation-r0"'
            new = b'"preparation-only":"hepta-fee-act-production-preparation-r1"'
            assert raw.count(new) == 1
            raw = raw.replace(new, old)
        assert raw == (repair / Path(n).name).read_bytes()
    protocol = json.loads(payload['PROTOCOL.json'])
    old_protocol = json.loads(original['PROTOCOL.json'])
    preserved = ['Core', 'resources', 'phases', 'post_download_reader', 'original_math', 'product_ABI',
                 'preparation_source_custody', 'preparation_phase_names', 'authority', 'custody',
                 'compiler', 'required_AGENTS_gates', 'reference_qualification_not_executed',
                 'candidate_source_files', 'production_modules', 'production_common_extent']
    assert all(protocol[k] == old_protocol[k] for k in preserved)
    assert protocol['ACT_application_calls'] == protocol['forecast_application_calls'] == protocol['test_runner_invocations'] == 0
    mechanical = json.loads(payload['checks/G_MECHANICAL_RESULT_R2.json'])
    assert mechanical['status'] == 'passed' and mechanical['passed_cases'] == 40
    assert len(mechanical['cases']) == 40 and all(r['passed'] for r in mechanical['cases'])
    assert mechanical['B3_Rust_native_model_calls'] == mechanical['actual_Git_processes'] == mechanical['actual_services_or_cgroups'] == 0
    assert pin(payload['checks/G_MECHANICAL_RESULT_R2.json']) == {'bytes': 10949, 'sha256': '5ffe796c9617f739051b6914f8c33af6bfaa24a34ce5e54e7b4959ff56646eab'}
    assert not any('FAILURE' in Path(n).name.upper() for n in payload)
    assert all(payload[n] == original[n] for n in original if n.startswith(('inputs/', 'harness/')))

    capsule = json.loads((SEL / 'SOURCE_CAPSULE.json').read_text())
    plan = json.loads((SEL / 'PROTOCOL.json').read_text())
    old_plan = json.loads((OLDSEL / 'PROTOCOL.json').read_text())
    with zipfile.ZipFile('/tmp/hepta-a77714-r31/artifact17_original/ORIGINAL_ARTIFACT.zip') as z:
        name = next(n for n in z.namelist() if n.endswith('/fmt_initial.source-capsule.json'))
        prior = json.loads(z.read(name))
    before = {r['path']: r for r in capsule['before_files']}
    after = {r['path']: r for r in capsule['files']}
    old_after = {r['path']: r for r in prior['files']}
    fifth = 'codex-rs/hepta-intelligence-eval/src/structural_comparison_tests.rs'
    assert len(before) == 3 and len(after) == 5 and set(after) == set(old_after) | {fifth}
    for name, row in old_after.items():
        assert after[name]['content'] == row['content']
        assert all(after[name][k] == row[k] for k in ('bytes', 'sha256', 'git_blob', 'mode'))
    assert after[fifth]['content'] == before[fifth]['content']
    assert after[fifth]['git_blob'] == '96536cf71b38bf36fa9b2d4ece9bed7dc06fc2dd'
    for row in list(before.values()) + list(after.values()):
        raw = row['content'].encode()
        assert pin(raw) == {k: row[k] for k in ('bytes', 'sha256')} and blob(raw) == row['git_blob']
    assert plan['resources'] == old_plan['resources'] and plan['tools'] == old_plan['tools']
    assert plan['fixed_source_commit'] == old_plan['fixed_source_commit']
    assert plan['fixed_codex_tree'] == old_plan['fixed_codex_tree']
    assert plan['required_tests'][:17] == old_plan['required_tests'] and len(plan['required_tests']) == 20
    expected_new = {
        'structural_comparison::tests::matched_compute_and_ablation_are_strict',
        'structural_comparison::tests::frozen_plan_future_window_and_observations_are_signed',
        'structural_comparison::tests::independent_signatures_bind_the_same_structural_design_and_later_observation'}
    assert {r['name'] for r in plan['required_tests'][17:]} == expected_new
    assert len(plan['commands']) == len(old_plan['commands']) == 13
    assert list(old_plan['commands']) == list(plan['commands'])
    for label, old in old_plan['commands'].items():
        new = plan['commands'][label]
        if label not in ('list_selected', 'selected_tests'):
            assert old == new
        else:
            assert {k: v for k, v in old.items() if k != 'argv'} == {k: v for k, v in new.items() if k != 'argv'}
            left, right = list(old['argv']), list(new['argv'])
            pos = left.index('-E') + 1
            assert right[pos - 1] == '-E'
            left[pos] = right[pos]
            assert left == right
            assert all(r['name'] in right[pos] for r in plan['required_tests'])
    unchanged = {}
    for name, permitted in [('qualify_ci.py', {'capture_source_mutation', 'selected_listing', 'main'}), ('source_guard.py', {'prepare'})]:
        left = functions((OLDSEL / name).read_bytes())
        right = functions((SEL / name).read_bytes())
        assert set(left) == set(right)
        assert {n for n in left if left[n] != right[n]} == permitted
        unchanged[name] = sorted(n for n in left if left[n] == right[n])
    assert len(unchanged['qualify_ci.py']) == 28 and len(unchanged['source_guard.py']) == 11
    assert (SEL / 'launch_ci.py').read_bytes() == (OLDSEL / 'launch_ci.py').read_bytes()
    result = {'schema': 'hepta.cell.successor-control-root-review.r1', 'status': 'passed_source_and_saved_result_only',
              'act_preparation': {'original_payloads_read_from_original_failed_zip': 64, 'new_payloads': 77,
                                  'original_payloads_byte_identical': 58, 'exact_changed_original_payloads': sorted(changed),
                                  'four_repair_sources_exact_after_one_work_prefix_inverse': True,
                                  'preserved_protocol_fields': preserved, 'mechanical_R2_cases_read': 40,
                                  'new_B3_Rust_native_or_scientific_executions': 0},
              'selection20': {'source_paths': 5, 'complete_parent_paths': 3, 'actual_original_fmt_sources_byte_identical': 4,
                              'original17_preserved': True, 'exact_tests': 20, 'original_commands': 13,
                              'resources_and_tools_unchanged': True, 'unchanged_helpers': unchanged,
                              'new_Rust_fmt_Clippy_or_CI_executions': 0}}
    (ROOT / 'ROOT_SUCCESSOR_CONTROL_REVIEW_R1.json').write_text(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + '\n')
    print(json.dumps({'status': result['status'], 'ACT_payloads': 77, 'selection_sources': 5, 'selection_tests': 20, 'new_candidate_executions': 0}))


if __name__ == '__main__':
    main()
