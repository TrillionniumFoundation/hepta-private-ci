"""Verify review-package bytes; optionally read the retained private native evidence.

This performs no model inference, fitting, network access or filesystem publication.
Receipt consistency is distinct from re-running the native artifact owner.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

def sha(b):
    return hashlib.sha256(b).hexdigest()

def check_manifest(root, manifest):
    for name, entry in manifest['files'].items():
        b = (root / name).read_bytes()
        assert len(b) == entry['bytes'] and sha(b) == entry['sha256'], name

def network_words(model):
    n = model['network']
    return [v for r in n['w1'] for v in r] + n['b1'] + [v for r in n['w2'] for v in r] + n['b2']

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--package', type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument('--private-evidence', type=Path)
    parser.add_argument('--structural-evidence', type=Path)
    args = parser.parse_args()
    root = args.package.resolve()
    manifest = json.loads((root / 'MANIFEST.json').read_bytes())
    check_manifest(root, manifest)
    primary = json.loads((root / 'primary/PRIMARY_RESULT.json').read_bytes())
    successor = json.loads((root / 'successor/PRIMARY_RESULT.json').read_bytes())
    aggregate = json.loads((root / 'successor/NATIVE_AGGREGATE.json').read_bytes())
    assert not primary['candidate_created']
    assert primary['status'] == 'proposal_rejected_by_exact_represented_word_check'
    assert primary['proposal_check']['exact_domain_violation_count'] == 7
    assert successor['candidate_created'] and successor['proposal_check']['exact_domain_violation_count'] == 0
    assert successor['proposal_check']['budget_verified']
    assert primary['lp_solve_count'] == successor['lp_solve_count'] == 1
    assert aggregate['status'] == 'passed' and aggregate['recorded_checks'] == 49
    assert aggregate['actual_changed_words'] == 12 and aggregate['protected_words'] == 4275
    assert aggregate['reader_variants']['candidate']['target_action_mismatches'] == 0
    assert aggregate['reader_variants']['candidate']['state_counts'] == [442, 350]
    assert aggregate['reader_variants']['no_op']['changed_actions'] == 0
    assert aggregate['reader_variants']['negated']['target_action_mismatches'] == 566
    assert aggregate['owner_roundtrips']['candidate']['accepted']
    # Actual negative-owner refusal was observed; do not infer it only from the reader.
    assert not aggregate['owner_roundtrips']['negated']['accepted']
    assert aggregate['owner_roundtrips']['negated']['quality']['states_enumerated'] == 442
    assert not aggregate['owner_roundtrips']['negated']['quality']['complete_requested_cohort_evaluated']
    assert all(v['restored_original_bytes'] for v in aggregate['owner_roundtrips'].values())
    private_files = 0
    native_rows = 0
    structural_matches = 0
    if args.private_evidence:
        private = args.private_evidence.resolve()
        pm = json.loads((private / 'NATIVE_EVIDENCE_FILES.json').read_bytes())
        check_manifest(private, pm)
        private_files = len(pm['files'])
        result_bytes = (private / 'RESULT.json').read_bytes()
        assert sha(result_bytes) == aggregate['raw_result_sha256']
        result = json.loads(result_bytes)
        assert result['status'] == 'passed' and all(x['passed'] for x in result['checks'])
        assert result['owned_runtime_reaped_exit_code'] == 0
        for name in ['candidate', 'no_op', 'negated']:
            request = json.loads((private / f'reader-{name}.request.json').read_bytes())
            response = json.loads((private / f'reader-{name}.response.json').read_bytes())
            assert sha((private / f'reader-{name}.response.json').read_bytes()) == aggregate['reader_variants'][name]['response_sha256']
            old = json.loads(request['original_json'])
            proposed = json.loads(request['candidate_json'])
            before, after = network_words(old), network_words(proposed)
            assert len(before) == len(after) == 4324
            editable = set(range(4272, 4320)) | {4323}
            changed = [i for i, (a, b) in enumerate(zip(before, after))
                       if struct.pack('<d', a) != struct.pack('<d', b)]
            assert set(changed) <= editable
            proposed['network'] = old['network']
            assert proposed == old
            if name == 'candidate':
                assert changed == result['changed_word_indices']
            if name == 'no_op':
                assert not changed
            assert [len(w['rows']) for w in response['worlds']] == [442, 350]
            native_rows += sum(len(w['rows']) for w in response['worlds'])
            if args.structural_evidence:
                for filename, world in zip(['01-audit-0000.json','02-audit-0032.json'],response['worlds']):
                    source_bytes = (args.structural_evidence / 'output' / filename).read_bytes()
                    binding = json.loads((root/'primary/PLAN_INPUTS.json').read_bytes())['files']
                    meta = next(v for k,v in binding.items() if k.endswith('/output/' + filename))
                    assert len(source_bytes) == meta['bytes'] and sha(source_bytes) == meta['sha256']
                    original_rows = json.loads(source_bytes)['rows']
                    for a, e in zip(world['rows'], original_rows):
                        assert a['state_key_hex'] == e['state_key_hex']
                        assert a['baseline_scores_f64_le_hex'] == e['baseline_scores_f64_le_hex']
                        if name == 'candidate':
                            assert a['candidate_action'] == e['candidate_action']
                            structural_matches += 1
            if name == 'no_op':
                for world in response['worlds']:
                    assert all(r['candidate_scores_f64_le_hex'] == r['baseline_scores_f64_le_hex'] for r in world['rows'])
                    assert world['quality']['worlds'][0]['root_gross_gain'] == {'lo':0.,'hi':0.}
        for name in ['candidate','negated']:
            owner = json.loads((private/f'owner-{name}.json').read_bytes())
            assert owner['accepted'] == (name == 'candidate')
            assert owner['restored_original_bytes']
            assert owner['restoration']['sha256'] == owner['source_sha256']
    print(json.dumps({'status':'verified','package_files':len(manifest['files']),
        'private_files_verified':private_files,'native_reader_rows_checked':native_rows,
        'candidate_structural_action_matches':structural_matches,
        'new_lp_solves':0,'new_model_executions':0},indent=2))

if __name__ == '__main__':
    main()
