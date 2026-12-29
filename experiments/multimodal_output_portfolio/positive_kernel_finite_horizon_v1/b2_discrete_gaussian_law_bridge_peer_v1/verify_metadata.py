"""Local read-only identities/JSON/AST only; no candidate or numeric calls."""
import ast
import difflib
import hashlib
import json
import os
from pathlib import Path

ROOT = Path('/workspace/scratch/29c21622cfa1')
SOURCE = ROOT / 'repo_audit_b2_discrete_gaussian_law_bridge_v1'
OUT = ROOT / 'runtime_hia_b2_law_bridge_peer_v1'
checks = []

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def check(name, matched, scope='metadata'):
    checks.append({'name': name, 'matched': bool(matched), 'scope': scope})

def write(name, raw):
    path = OUT / name
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    assert path.read_bytes() == raw
    return {'path': str(path), 'bytes': len(raw), 'sha256': sha(raw)}

def save(name, value):
    return write(name, (json.dumps(value, sort_keys=True, ensure_ascii=False,
        indent=2, allow_nan=False) + '\n').encode('utf-8'))

def pin(path, raw):
    return {'path': str(path), 'bytes': len(raw), 'sha256': sha(raw)}

def main():
    before = {p.name: p.read_bytes() for p in sorted(SOURCE.iterdir()) if p.is_file()}
    check('original_package_exactly_10_files', len(before) == 10)
    index = json.loads(before['INDEX.json'])
    check('index_eight_nonself_members', index['member_count'] == len(index['members']) == 8)
    for item in index['members']:
        raw = before[item['path']]
        check('package:' + item['path'] + ':bytes', len(raw) == item['bytes'])
        check('package:' + item['path'] + ':sha256', sha(raw) == item['sha256'])
    sources = json.loads(before['SOURCE_PINS.json'])['files']
    check('source_pin_count_20', len(sources) == 20)
    bodies, external, trees = {}, [], {}
    for item in sources:
        path, ref = Path(item['path']), item['ref']
        raw = path.read_bytes()
        bodies[ref] = raw
        check(ref + ':bytes', len(raw) == item['bytes'])
        check(ref + ':sha256', sha(raw) == item['sha256'])
        if path.suffix == '.py':
            trees[ref] = ast.parse(raw.decode('utf-8'), filename=str(path))
            check(ref + ':AST_parse_only', True, 'static_representation')
        scope = ('complete manifest metadata; nine related members'
            if ref in ('S00', 'S00B') else 'complete handoff metadata'
            if ref == 'G00' else 'complete source/proof text read')
        external.append(dict(pin(path, raw), ref=ref, read_scope=scope,
            candidate_imported=False, candidate_called=False))
    outer = json.loads(bodies['S00'])['files']
    inner = json.loads(bodies['S00B'])['files']
    for item in sources:
        if 'manifest_member' not in item:
            continue
        rel, ref = item['manifest_member'], item['ref']
        for label, record in (('inner', inner[rel]), ('outer', outer['vendor_b2/' + rel])):
            check(ref + ':' + label + ':bytes', record['bytes'] == item['bytes'])
            check(ref + ':' + label + ':sha256', record['sha256'] == item['sha256'])
    classes = lambda ref: [n.name for n in trees[ref].body if isinstance(n, ast.ClassDef)]
    functions = lambda ref: [n.name for n in trees[ref].body if isinstance(n, ast.FunctionDef)]
    check('F01_defines_Action', 'Action' in classes('F01'), 'ABI_evidence')
    check('C03_has_no_Action', 'Action' not in classes('C03'), 'ABI_evidence')
    check('C03_three_interfaces', all(n in functions('C03') for n in
        ('action_errors', 'node_envelope', 'uniform_envelope')), 'ABI_evidence')
    check('S04_keeps_whole_box_failure', "gates.append({'passed':False,'reason':str(error),'no_contraction_claim':True})"
        in bodies['S04'].decode(), 'source_scope')
    check('S06_no_invariance_certificate', "'input_box_invariance_proved_here':False"
        in bodies['S06'].decode(), 'source_scope')
    check('S06_no_IEEE_certificate', "'IEEE_enclosure_proved_here':False"
        in bodies['S06'].decode(), 'source_scope')
    theory = before['THEORY_ZH.md'].decode()
    interface = before['INTERFACE_DESIGN_ZH.md'].decode()
    replacements = [
        ('在原支持和原权重上可以定义 `E_tau,P(v)=-tau log(qbar exp(-v_-/tau)+pbar exp(-v_+/tau))`。它正、平移等变、1-Lipschitz，',
         '固定 `tau>0`。在原支持和原权重上可以定义 `E_tau,P(v)=-tau log(qbar exp(-v_-/tau)+pbar exp(-v_+/tau))`。它单调、平移等变、1-Lipschitz，'),
        ('已有 value epsilon 则直接给 C03 `Action.epsilon`，不再做一次 inverse。',
         '已有 value 层局部 epsilon 可直接给 F01 `Action.epsilon`；接 C03 时先填 `action_errors(local_errors=...)`，合成后由 `node_envelope` 消费相应两组五动作误差。两条接口都不再做一次 inverse。'),
    ]
    revised = theory
    for number, (old, new) in enumerate(replacements, 1):
        check('theory_unique_correction_anchor_' + str(number), revised.count(old) == 1,
              'textual_patch_only')
        if revised.count(old) != 1:
            raise ValueError('Frozen theory anchor differs')
        revised = revised.replace(old, new)
    old = '| 已经完成 inverse 的全部 value epsilon | value | 直接 `Action.epsilon`，不能再做一次 inverse |'
    new = '| 已经完成 inverse 的局部 value epsilon | value | F01 `Action.epsilon`；或 C03 `action_errors(local_errors=...)` 后交其 `node_envelope`，不能再做一次 inverse |'
    check('interface_unique_correction_anchor', interface.count(old) == 1, 'textual_patch_only')
    if interface.count(old) != 1:
        raise ValueError('Frozen interface anchor differs')
    revised_interface = interface.replace(old, new)
    patch = ''.join(difflib.unified_diff(theory.splitlines(True), revised.splitlines(True),
        fromfile='a/THEORY_ZH.md', tofile='b/THEORY_ZH.md'))
    patch += ''.join(difflib.unified_diff(interface.splitlines(True), revised_interface.splitlines(True),
        fromfile='a/INTERFACE_DESIGN_ZH.md', tofile='b/INTERFACE_DESIGN_ZH.md'))
    write('CORRIGENDUM.minimal.patch', patch.encode())
    for name, raw in before.items():
        check('original_unchanged:' + name, (SOURCE / name).read_bytes() == raw)
    for item in sources:
        check('external_unchanged:' + item['ref'], Path(item['path']).read_bytes() == bodies[item['ref']])
    save('SOURCE_READ_LIST.json', {
        'schema': 'runtime-hia.b2-law-bridge.independent-read-list.v1',
        'primary_package': [dict(pin(SOURCE / name, raw), read_scope='complete text/JSON metadata')
                            for name, raw in before.items()],
        'external_pins': external, 'native_Rust_body_reaudited': False,
        'actual_B2_results_or_targets_read': False,
        'prior_peer_approval_used_instead_of_independent_read': False,
    })
    save('METADATA_CHECKS.json', {
        'schema': 'runtime-hia.b2-law-bridge.independent-metadata-checks.v1',
        'checks': checks, 'count': len(checks), 'all_matched': all(x['matched'] for x in checks),
        'classification': 'file_identity_JSON_AST_and_exact_interface_text_only',
        'mathematical_claims_numerically_tested': False, 'AST_only_files': len(trees),
        'candidate_imports': 0, 'candidate_calls': 0, 'new_numeric_examples': 0,
        'model_native_target_H_Git_Rust_calls': 0,
    })
    save('FINDINGS.json', {
        'schema': 'runtime-hia.b2-law-bridge.independent-findings.v1',
        'status': 'CONDITIONAL_CORE_SUPPORTED_TWO_TEXT_CORRIGENDA_REQUIRED',
        'central_formula_blocker_found': False,
        'corrigenda': [
            {'id': 'C01', 'location': 'THEORY section 3.4',
             'kind': 'necessary_temperature_domain', 'required': 'Explicit tau > 0',
             'reason': 'Zero tau undefined; negative tau reverses Q-minus-entropic sign'},
            {'id': 'C02', 'location': 'THEORY section 9 and INTERFACE section 3',
             'kind': 'wrong_module_API_reference',
             'required': 'Action.epsilon is F01; C03 uses action_errors/node_envelope'},
        ],
        'conditional_results_reviewed': [
            'exact_two_atom_B_over_C_for_positive_raw_law', 'fixed_domain_positive_inf_sup',
            'strict_vs_weak_whole_box_and_global_partial_condition',
            'distinct_47_over_120_ideal_and_17_over_120_raw_word_margins',
            'prefee_and_conditional_postfee_box_invariance', 'one_layer_13P0_fee_placement',
            'same_center_variance_W1_W2_Q_Z_bounds', 'native_sqrt_h_over_c_scaling',
            'moment_cancellation_and_discrete_Stein_defect',
            'affine_special_case_and_single_inverse_conversion', 'fixed_policy_CE_scope'],
        'actual_premises_not_verified_here': ['B2_saved_word_and_fee_gates',
            'common_Gaussian_continuation_global_derivatives',
            'actual_Wasserstein_tail_moment_constants', 'complete_IEEE_graph'],
        'root_provided_16_saved_whole_box_passes_independently_recomputed_here': False,
        'frozen_sources_or_results_modified': False, 'patch_applied': False,
        'scientific_experiments': 0,
    })
    result = {
        'schema': 'runtime-hia.b2-law-bridge.independent-peer-result.v1',
        'original_theory': pin(SOURCE / 'THEORY_ZH.md', before['THEORY_ZH.md']),
        'original_interface': pin(SOURCE / 'INTERFACE_DESIGN_ZH.md', before['INTERFACE_DESIGN_ZH.md']),
        'original_handoff': pin(SOURCE / 'HANDOFF.json', before['HANDOFF.json']),
        'original_10_files_preserved': True, 'external_pin_count': len(sources),
        'metadata_checks': len(checks), 'all_metadata_checks_passed': all(x['matched'] for x in checks),
        'AST_only_files': len(trees), 'corrigendum_count': 2,
        'status': 'CONDITIONAL_MATHEMATICS_SUPPORTED_WITH_TWO_TEXT_CORRIGENDA',
        'new_scientific_experiments': 0, 'candidate_imports': 0, 'candidate_calls': 0,
        'new_numerical_examples': 0, 'source_or_original_mutations': 0,
        'not_actual_B2_gate_or_IEEE_approval': True,
    }
    save('RESULT.json', result)
    if not result['all_metadata_checks_passed']:
        raise ValueError('Read-only identity/representation check failed')
    print(json.dumps({'metadata_checks': len(checks), 'all_metadata_checks_passed': True,
        'AST_only_files': len(trees), 'corrigenda_required': 2,
        'candidate_calls': 0, 'output': str(OUT)}, sort_keys=True))

if __name__ == '__main__':
    main()
