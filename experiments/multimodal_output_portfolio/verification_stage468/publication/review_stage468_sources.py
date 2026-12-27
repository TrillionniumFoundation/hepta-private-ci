"""Read retained source/metadata identities; no candidate import or science."""
from pathlib import Path
import hashlib
import json
import zipfile

B = Path(__file__).resolve().parent
OUT = B / 'root_stage468_reviews'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read(p):
    return json.loads(p.read_bytes())


def main():
    OUT.mkdir(exist_ok=False)
    roots = ['ndu_radial_noise_basis_v1', 'repo_audit_main_complete_delta_v1',
             'ndu_main_hcsn_supplement_review_v1', 'repo_audit_runtime_capability_refresh_v2',
             'runtime_hia_multinoise_native_reference_v1', 'repo_audit_multinoise_native_reference_peer_v1',
             'repo_audit_multinoise_native_source_preparation_v1', 'runtime_hia_multinoise_native_qualification_v1',
             'ndu_modal4_actual_wiring_v1']
    checked = {}

    def verify_rows(value):
        if isinstance(value, dict):
            path = value.get('path')
            if isinstance(path, str) and path.startswith(str(B) + '/') and all(k in value for k in ('bytes', 'sha256')):
                p = Path(path)
                assert p.is_file(), path
                actual = pin(p.read_bytes())
                assert actual == {k: value[k] for k in ('bytes', 'sha256')}, path
                checked[path] = actual
            for v in value.values():
                verify_rows(v)
        elif isinstance(value, list):
            for v in value:
                verify_rows(v)

    handoffs = {}
    for name in roots:
        p = B / name / 'HANDOFF.json'
        raw = p.read_bytes(); value = json.loads(raw)
        verify_rows(value)
        handoffs[name] = {'path': str(p), **pin(raw), 'schema': value['schema']}
        mf = B / name / 'FILE_MANIFEST.json'
        if mf.exists():
            verify_rows(read(mf))
    packets = {}
    for name, expected in [('runtime_hia_multinoise_native_reference_v1', 15),
                           ('runtime_hia_multinoise_native_qualification_v1', 13)]:
        root = B / name; rows = read(root / 'SOURCE_PACKET.json')['files']
        for row in rows:
            actual = (root / row['name']).read_bytes()
            assert actual == row['text'].encode()
            assert pin(actual) == {k: row[k] for k in ('bytes', 'sha256')}
        assert len(rows) == expected, (name, len(rows), expected)
        packets[name] = {'complete_packet_members': len(rows), 'all_actual_source_bytes_equal': True}
    archive = B / 'repo_audit_multinoise_native_source_preparation_v1/source_install_v1.original.zip'
    hand = read(B / 'repo_audit_multinoise_native_source_preparation_v1/HANDOFF.json')
    assert pin(archive.read_bytes()) == {k: hand['archive'][k] for k in ('bytes', 'sha256')}
    archive_rows = []
    with zipfile.ZipFile(archive) as z:
        assert len(z.infolist()) == 28
        assert len(set(z.namelist())) == 28 and all(not n.startswith('/') and '..' not in Path(n).parts for n in z.namelist())
        for info in z.infolist():
            raw = z.read(info.filename)
            assert len(raw) == info.file_size
            archive_rows.append({'name': info.filename, **pin(raw), 'CRC_EOF_checked': True})
    assert hand['normal']['state'] == 'succeeded' and hand['normal']['exit_code'] == 0
    assert hand['normal']['complete'] and hand['normal']['durable']
    assert hand['rustc_calls'] == hand['numeric_or_target_calls'] == hand['Rust_product_calls'] == 0
    assert not hand['compile_normal_started']
    main_h = read(B / 'repo_audit_main_complete_delta_v1/HANDOFF.json')
    assert [main_h[k] for k in ('changed_paths','full_python_sources','full_substantive_documents','json_metadata','binary_or_figure_tree_only')] == [241,54,42,127,15]
    report = {
        'schema': 'ndu.root-stage468-source-and-theory-review.v1', 'passed': True,
        'handoffs': handoffs, 'complete_local_pin_matches': len(checked), 'matched_files': checked,
        'source_packet_actual_word_comparisons': packets, 'native_source_install_archive': archive_rows,
        'candidate_imports': 0, 'scientific_calls': 0, 'private_target_reads': 0,
        'radial_theory_review': {
            'full_statement_read': True,
            'continuous_invariance': 'Exact orthogonal O preserves Sigma Sigma^T and radial ||Sigma^T p||; state-dependent Ito equality alone does not prove SDE wellposedness.',
            'finite_axis_invariance': 'Generally false: x1^4+x2^4 gives means 4h^2/2h^2; x1+x1^3 gives norms 1+2h/1+h.',
            'one_step_bound': '(K_Q+nu*4/(3sqrt(3))*K_Z)*h^2/(1+h*beta) with stated C4 derivative bounds.',
            'monotonicity': '16*m*nu^2*h <= 27; equal boundary permits zero partials.',
            'global_rate': 'O(h) only with a common smooth classical solution, uniform O(h^2) residual, stable CFL and all boundary/interpolation/root/fee errors included.',
            'max_smoothness_not_assumed': True,
            'componentwise_risk_is_distinct_continuous_model': True,
            'eighteen_saved_exact_checks_not_rerun': True,
        },
        'main_review_scope': {'fixed_head': main_h['head'], 'changes': 241, 'full_Python': 54,
                              'full_substantive_Markdown': 42, 'parsed_JSON': 127,
                              'binary_figure_identity_provenance_only': 15,
                              'saved_metadata_checks_by_independent_agent': 1032,
                              'root_full_repository_semantic_reaudit_claimed': False},
        'HIA_observation': {'complete_coherent_discovery': True,
                            'manifest_catalog': '61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8',
                            'installation': '929d12c5e99c8df5cc8c138aad7e9d527560b31dd8953126beec0a2920f0febe',
                            'instruction_catalog_is_separate_identity_domain': True,
                            'direct_F64_tensor_tanh_primitive_available': False},
        'native_scope': {'reference_source_and_independent_peer_ready': True,
                         'actual_source_install_job': hand['normal_job_id'],
                         'actual_compilation': False, 'actual_qualification': False,
                         'qualification_source_packet_verified': True,
                         'qualification_own_peer_and_materialization_separate': True,
                         'reference_functional_hash_implementation_review_only': True},
    }
    (OUT / 'ROOT_REVIEW.json').write_text(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + '\n')
    print(json.dumps({'passed': True, 'handoffs': len(handoffs), 'local_pin_matches': len(checked),
                      'packets': packets, 'archive_members': len(archive_rows), 'candidate_calls': 0}))


if __name__ == '__main__':
    main()
