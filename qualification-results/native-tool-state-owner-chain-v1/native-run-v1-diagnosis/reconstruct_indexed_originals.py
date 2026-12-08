"""Recover redundant original bytes only if the pre-existing index matches.

No original source module is imported; this is data encoding and hashing only.
No successful match grants native custody or changes the earlier timeout.
"""
import base64
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'index-bound-reconstruction-v1'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(value, newline=False):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True)
            + ('\n' if newline else '')).encode()


def main():
    OUT.mkdir()
    raw = json.loads((ROOT / 'ORIGINAL-H-READS.json').read_bytes())
    index_response = json.loads(raw['tool_native_v1_index_original']['content'][0]['text'])
    index_bytes = base64.b64decode(index_response['data_base64'], validate=True)
    assert sha(index_bytes) == '46c629f7ffff26bd411145686d0e1caa272b8d7c5807a79446ebed232f07b412'
    index = json.loads(index_bytes)
    originals = {}
    for key in ('tool_native_v1_small_originals', 'tool_native_v1_public_result_originals'):
        for f in json.loads(raw[key]['content'][0]['text'])['files']:
            data = f['text'].encode()
            assert len(data) == f['size'] and sha(data) == f['sha256']
            if '/native-run/' in f['path']:
                name = f['path'].split('/native-run/')[1]
                assert index[name] == {'bytes': len(data), 'sha256': sha(data)}
                originals[name] = data
    freeze_bytes = (ROOT / 'INITIAL-FREEZE.json').read_bytes()
    assert index['INITIAL-FREEZE.json'] == {'bytes': len(freeze_bytes), 'sha256': sha(freeze_bytes)}
    freeze = json.loads(freeze_bytes)
    descriptor = json.loads(freeze['complete_descriptor_utf8'])
    proposal = json.loads(freeze['complete_proposal_utf8'])
    expected = descriptor['complete_identity']
    legacy = json.loads(json.dumps(expected))
    legacy['schema'] = 'hepta.public-stage-cas-child-identity.v2'
    legacy['scope'] = 'only declared public modules/interpreter/runtime; not OS isolation or native custody'
    del legacy['derivation_profile']
    for name in ('stage_belief.py', 'stage_identity.py', 'stage_child.py'):
        del legacy['project_module_sha256'][name]
    # Exact deterministic empty-root shape from the original authored-root source.
    prior = {'schema': 'hepta.public-stage-cas-artifact.v2', 'identity': legacy,
        'checkpoint': {'schema': 'hepta.public-tool-conditional-memory.v2', 'sources': [], 'derived': {
            'hypothesis_profile': 'hepta.closed-eight-integer-transforms.stage-cas.v2', 'contexts': [],
            'quarantined_requests': [], 'ambiguous_source_ids': [], 'source_identities': 0,
            'exposure_body_variants': 0, 'functional_facts': 0, 'arithmetic_function_evaluations': 0,
            'enumeration_nodes': 0,
            'statement_scope': 'conditional deterministic bijections supported by supplied public v2 probe bodies',
            'native_authority': False, 'qualified_risk': None, 'adoption_status': 'NO_ADOPTION', 'independent_science_n': 0}}}
    prior_bytes = encode(prior, newline=True)
    public = json.loads(proposal['complete_public_inputs_utf8'])
    intent = json.loads(originals['initial/INTENT.json'])
    request = {'schema': 'hepta.public-stage-window-child-request.v1', 'operation_id': intent['transaction_id'],
        'mode': 'migrate', 'expected_identity': expected, 'prior_artifact': prior,
        'prior_artifact_sha256': sha(prior_bytes), 'sources': public['sources'], 'stage_windows': public['stage_windows']}
    request_bytes = encode(request, newline=True)
    stdout = json.loads(originals['initial/worker/stdout.json'])
    proof = {'schema': 'hepta.actual-tool-state-update-original-proof.v1', 'profile': 'hepta.native-conditional-tool-state-artifact.v1',
        'original_dataset_utf8': freeze['complete_descriptor_utf8'], 'original_request_utf8': request_bytes.decode(),
        'original_preparation_utf8': originals['initial/worker/PREPARATION.json'].decode(),
        'original_terminal_utf8': originals['initial/worker/TERMINAL.json'].decode(),
        'original_stdout_utf8': originals['initial/worker/stdout.json'].decode(), 'original_stderr_bytes': [],
        'original_model_admitted_utf8': originals['initial/ADMITTED.json'].decode(),
        'actual_model_lease': json.loads(originals['initial/MODEL-LEASE.json']),
        'original_capture': json.loads(originals['INITIAL-RETURN.json'])['original'],
        'prior_artifact_sha256': sha(prior_bytes), 'result_artifact_sha256': stdout['artifact_sha256'],
        'historical_tool_execution_custody': False, 'native_dataset_v3': False, 'independent_goal_error_labels': 0,
        'independent_science_n': 0, 'adoption_status': 'NO_ADOPTION'}
    candidates = {'AUTHORED-TOOL-ROOT.json': prior_bytes, 'initial/worker/REQUEST.json': request_bytes,
        'initial/tool-artifact-publication/ORIGINAL-PROOF.json': encode(proof)}
    records = {}
    for name, data in candidates.items():
        got = {'bytes': len(data), 'sha256': sha(data)}
        records[name] = {'expected': index[name], 'reconstructed': got, 'exact_original_index_match': got == index[name]}
        if got == index[name]:
            destination = OUT / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.open('xb').write(data)
        else:
            (OUT / (Path(name).name + '.UNMATCHED')).open('xb').write(data)
    result = {'schema': 'hepta.index-bound-original-byte-reconstruction.v1', 'records': records,
        'status': 'ALL_ORIGINAL_BYTES_MATCH' if all(r['exact_original_index_match'] for r in records.values()) else 'MISMATCH_RETAINED',
        'method': 'redundant complete recorded fields and original deterministic data encoding, accepted only under the original independent index SHA',
        'new_workers': 0, 'new_tool_calls': 0, 'independent_science_n': 0, 'new_native_authority': False}
    (OUT / 'RESULT.json').open('xb').write(encode(result, newline=True))
    print(json.dumps(result, sort_keys=True))
    if result['status'] != 'ALL_ORIGINAL_BYTES_MATCH':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
