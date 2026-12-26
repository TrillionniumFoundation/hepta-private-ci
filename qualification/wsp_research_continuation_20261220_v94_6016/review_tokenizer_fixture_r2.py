"""Root byte/AST review only; never imports or executes the qualification."""
import ast
import hashlib
import json
from pathlib import Path

ROOT = Path('/workspace/scratch/601614ff46a5')
BASE = ROOT / 'wsp_new_country_benchmark_v93/tokenizer_transport_recovery_v2r1'


def identity(path):
    raw = path.read_bytes()
    return {'path': str(path.relative_to(ROOT)), 'bytes': len(raw),
            'sha256': hashlib.sha256(raw).hexdigest()}


ready_path = BASE / 'FIXTURE_R2_READY_FOR_ROOT_REVIEW.json'
assert identity(ready_path)['sha256'] == '27c322c93dbab4aeaf654086c3ac173be002c40a71ed53e2be8fb8c0387d452b'
ready = json.loads(ready_path.read_bytes())
verified = []
for row in ready['files']:
    got = identity(ROOT / row['path'])
    assert got == row, (got, row)
    verified.append(got)
assert len(verified) == 9 and sum(x['bytes'] for x in verified) == 20456
prior = ready['prior_root_review']
assert identity(ROOT / prior['path']) == prior
old = ast.parse((BASE / 'qualify_import_guard_once.py').read_bytes())
new = ast.parse((BASE / 'qualify_import_guard_r2_once.py').read_bytes())


def tests(tree):
    return {n.name: ast.dump(n, include_attributes=False)
            for n in ast.walk(tree)
            if isinstance(n, ast.FunctionDef) and n.name.startswith('test_')}


assert tests(old) == tests(new) and len(tests(new)) == 8
request = json.loads((BASE / 'FINITE_QUALIFICATION_R2_REQUEST_AWAIT_ROOT_REVIEW.json').read_bytes())
assert request['fixture_total_maximum_invocations_including_failed_v1'] == 2
assert request['source']['sha256'] == identity(BASE / 'qualify_import_guard_r2_once.py')['sha256']
assert request['CPU_soft_hard'] == [2, 3]
assert request['AS_bytes'] == 256 * 1024**2 and request['signal_wall_seconds'] == 5
assert identity(BASE / 'source/tokenizer_only_worker.py')['sha256'] == 'bc95df54c11cbd5951b5eb5027f0d9aff99fb8094b1f1fa1310f23d6927e188b'
out = {
    'schema': 'root-new32-tokenizer-fixture-r2-review-v1',
    'source_only_review': True, 'qualification_executions_by_this_review': 0,
    'ready': identity(ready_path), 'prior_root_review': prior,
    'verified_file_count': len(verified), 'verified_bytes': 20456,
    'new_request': identity(BASE / 'FINITE_QUALIFICATION_R2_REQUEST_AWAIT_ROOT_REVIEW.json'),
    'all_eight_test_method_asts_unchanged': True,
    'reviewed_change': 'Invalidate caches while the original stdlib path is present, then isolate lookup; new output directory only.',
    'prior_failure_preserved': request['prior_fixture_failure_result'],
    'authorization': {
        'unique_owner': '/root/wsp_runtime_v72',
        'revised_fixture_invocations': 1,
        'including_failed_prior_fixture_maximum': 2,
        'conditional_original_stage_and_tokenizer_request': 'Only after actual exit 0, eight passing cases, source identity and complete result readback; retain the exact prior R2R1 stage and setup limits.',
        'gpu_scientific_execution_authorized': False,
        'automatic_retry_or_budget_expansion_authorized': False,
    },
}
dest = ROOT / 'root_wsp_v94_continuation/W_NEW32_TOKENIZER_FIXTURE_R2_ROOT_REVIEW.json'
with dest.open('x') as f:
    json.dump(out, f, sort_keys=True, indent=2)
    f.write('\n')
print(json.dumps(identity(dest), sort_keys=True))
