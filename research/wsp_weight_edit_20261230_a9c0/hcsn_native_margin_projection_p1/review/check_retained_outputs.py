"""Read retained P1 bytes; do not import the candidate, reference or native loader."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import struct
import zipfile


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def normalized_source(raw):
    tree = ast.parse(raw.decode())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in
                                                {'R1', 'R2', 'COMPILER'} for t in node.targets):
            node.value = ast.Constant('DECLARED_ENVIRONMENT_BINDING')
    return ast.dump(tree, include_attributes=False)


def run(archive, public, output):
    raw_archive = archive.read_bytes()
    assert digest(raw_archive) == '89b405834a0b203fa762113594fa66c8c3c945344363f40cba1f92d78808d257'
    with zipfile.ZipFile(archive) as z:
        manifest = json.loads(z.read('ARCHIVE_MANIFEST.json'))
        assert set(z.namelist()) == {r['path'] for r in manifest['files']} | {'ARCHIVE_MANIFEST.json'}
        for item in manifest['files']:
            raw = z.read(item['path'])
            assert len(raw) == item['bytes'] and digest(raw) == item['sha256']
        protocol_raw = z.read('PROTOCOL.private.json')
        assert digest(protocol_raw) == 'a82e7a755a4a06a5a5daf03426cbfeee02f55721eaee0e935ff049fb0bd8025a'
        p = json.loads(protocol_raw)
        result = json.loads(z.read('run_p1/RESULT.private.json'))
        assert result['protocol_sha256'] == digest(protocol_raw) and result['status'] == 'PASS'
        for name in ['METHOD_ZH.md', 'margin_project10_q28.hepta']:
            assert z.read(name) == (public / name).read_bytes()
        for name in ['build_projection.py', 'qualify_projection.py']:
            assert normalized_source(z.read(name)) == normalized_source((public / name).read_bytes())
        calls = []
        for i in range(25):
            prefix = 'run_p1/call_%03d/' % i
            receipt = json.loads(z.read(prefix + 'RECEIPT.private.json'))
            before = [z.read(prefix + 'owner_%d.before.bin' % k) for k in range(3)]
            after = [z.read(prefix + 'owner_%d.after.bin' % k) for k in range(3)]
            assert receipt['call'] == i and receipt['native_call'] is True
            assert receipt['returned'] == receipt['expected_return']
            assert receipt['abi_status'] == receipt['returned'] >> 32
            assert receipt['core_status'] == receipt['returned'] & 0xffffffff
            assert before[:2] == after[:2]
            assert before[2][:32] == after[2][:32] and before[2][-32:] == after[2][-32:]
            if receipt['returned'] != 1:
                assert before == after
            assert digest(after[2][32:32 + receipt['view_bytes'][2]]) == receipt['output_sha256']
            calls.append({'index': i, 'name': receipt['name'], 'returned': receipt['returned']})
        assert sum(c['returned'] == 1 for c in calls) == 15
        rows, max_defect, words = 0, 0, 0
        for case in p['cases']:
            prefix = 'run_p1/' + case['name']
            actual = z.read(prefix + '.actual.private.i64le')
            reference = z.read(prefix + '.reference.private.i64le')
            assert actual == reference
            qraw = z.read('inputs_p1/' + Path(case['scores']['path']).name)
            yraw = z.read('inputs_p1/' + Path(case['labels']['path']).name)
            assert digest(qraw) == case['scores']['sha256'] and digest(yraw) == case['labels']['sha256']
            scores = list(struct.iter_unpack('<10q', qraw))
            targets = list(struct.iter_unpack('<10q', actual))
            labels = [v[0] for v in struct.iter_unpack('<Q', yraw)]
            assert len(scores) == len(targets) == len(labels) == case['rows']
            for s, t, label in zip(scores, targets, labels):
                wrong = [j for j in range(10) if j != label]
                dual = [s[j] - t[j] for j in wrong]
                slack = [t[label] - t[j] - p['gap_integer'] for j in wrong]
                assert min(dual) >= 0 and min(slack) >= 0
                assert all(a * b == 0 for a, b in zip(dual, slack))
                defect = t[label] - s[label] - sum(dual)
                assert abs(defect) <= p['integer_stationarity_limit']
                max_defect = max(max_defect, abs(defect))
            rows += len(scores)
            words += len(actual) // 8
        assert (rows, words, max_defect) == (6491, 64910, 5)
        assert result['real_rows'] == 5000 and result['synthetic_rows'] == 1491
        assert result['native_calls'] == 25 and result['fits'] == result['test_reads'] == 0
        summary = {'schema': 'hepta.wsp.p1.root-retained-output-review.v1', 'status': 'PASS',
                   'archive_sha256': digest(raw_archive), 'manifest_files_verified': len(manifest['files']),
                   'native_receipts_checked': 25, 'successful_receipts': 15, 'rejected_receipts': 10,
                   'retained_rows_checked': rows, 'retained_output_words_checked': words,
                   'integer_KKT_max_stationarity_defect': max_defect,
                   'public_execution_AST_equal_except_declared_environment_bindings': True,
                   'review_native_calls': 0, 'review_fit_calls': 0, 'review_reference_solver_calls': 0,
                   'review_checkpoint_writes': 0, 'all_input_machine_proof': False,
                   'scope': 'Independent read of retained source and output; not a new native execution.',
                   'calls': calls}
    output.write_text(json.dumps(summary, indent=2, sort_keys=True) + '\n')
    print(json.dumps({k: v for k, v in summary.items() if k != 'calls'}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--public', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    run(args.archive, args.public, args.output)
