"""Accept an independently reviewed paper; read hashes and syntax only."""
from pathlib import Path
import ast
import hashlib
import json

W = Path('/workspace/scratch/ca8ebade3ce1')
B = W / 'root_persistent/continuation_moment_calibration_source_v1'
P = W / 'general_persistent/continuation_moment_calibration_source_review_v1'
O = Path(__file__).parent

def identity(p):
    b = p.read_bytes()
    return {'path': str(p), 'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}

def save(name, d):
    p = O / name
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2) + '\n')
    return identity(p)

freeze = B / 'SOURCE_FREEZE_V1.json'
assert identity(freeze)['sha256'] == '06561713bcb35dd003f8cda256bfa135766d00756bf236d0cf7ca1079b9e6db2'
f = json.loads(freeze.read_text())
before = [identity(Path(row['path'])) for row in f['files']]
assert len(before) == 8
for a, b in zip(f['files'], before):
    assert (a['bytes'], a['sha256']) == (b['bytes'], b['sha256'])
ast.parse((B / 'AUTHOR_SOURCE_FREEZE_V1.py').read_text())
peer = P / 'INDEPENDENT_SOURCE_REVIEW_V1.json'
assert identity(peer)['sha256'] == '91780431a509dfb51953748dba41cac49853b2f63e8c5cf4db63925e8f2bb6f2'
pr = json.loads(peer.read_text())
assert pr['status'] == 'PASS_SOURCE_WITH_SCOPE' and not pr['blockers'] and len(pr['checks']) == 32
assert before == [identity(Path(row['path'])) for row in f['files']]
gate = save('ROOT_SOURCE_ACCEPTANCE_V1.json', {
    'schema': 'hepta.root-continuation-moment-calibration-acceptance.v1',
    'status': 'ACCEPTED_AFTER_INDEPENDENT_MATHEMATICAL_REVIEW',
    'author': '/root', 'independent_reviewer': '/root/general_ndu_solver',
    'source_freeze': identity(freeze), 'paper': before[0], 'frozen_originals': before,
    'independent_peer': identity(peer), 'peer_checks': 32, 'peer_blockers': [],
    'peer_identity': identity(P / 'SOURCE_IDENTITY_READBACK_V1.json'),
    'peer_manifest': identity(P / 'REVIEW_MANIFEST_V1.json'),
    'root_read_scope': 'ROOT authored the paper and read the complete independent peer report; no additional independent review is claimed for the author.',
    'accepted_claims': [
        'Exact feasible first/second-moment envelope for all bounded continuation laws on [-M,0] under beta*M <= 1.',
        'Time-uniform moment intervals for a pre-frozen finite critic family under full-filtration conditional moment assumptions.',
        'Arbitrary missing outcomes widen bounded-sum intervals and are never dropped or renormalized.',
        'One-sided finite-history residual recursion bounds a single complete policy, including unequal leaf depth.',
        'Joint continuation moments are necessary; marginal modality moments do not determine portfolio NDU.',
        'Fresh adaptive versions require fresh data with error allocation or a separately justified uniform family.'
    ],
    'implementation_followup': 'Exact-rational MomentBox and outward P256 backup/residual source is being prepared separately; this paper is not an executed implementation.',
    'publication_authorized': True, 'source_implementation_authorized': True,
    'numerical_execution_authorized': False, 'candidate_imports': 0,
    'scientific_executions': 0, 'provider_calls': 0, 'same_bytes_before_after': True,
    'natural_conditional_coverage': None, 'actual_full_host_fee': None,
    'limitations': ['Conditional moments and costs still need identification on actual task data.',
                   'Finite outcome alphabets or coupled parameter sets can make the moment envelope an outer bound.',
                   'No global neural training optimum, natural quality improvement or IEEE implementation proof is claimed.']})
manifest = save('REVIEW_MANIFEST_V1.json', {'files': [identity(Path(__file__)), gate]})
print(json.dumps({'gate': gate, 'manifest': manifest}, ensure_ascii=False))
