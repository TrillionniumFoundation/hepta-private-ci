"""Copy existing provenance and freeze file identities; no actual PMF arithmetic."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OLD = Path('/workspace/scratch/0b80cd98f64f/old196_joint_gate_filter_proposal_v1')
REMOTE_OLD = '/home/qian-qi/wsp0b80-old196-joint-gate-filter177-v1'
REMOTE_NEW = '/home/qian-qi/wsp0b80-filter177-stoploss-order-v1'


def pin(path, raw):
    return dict(path=path, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def main():
    dest = HERE / 'metadata'
    dest.mkdir(exist_ok=False)
    manifest_raw = (OLD / 'downloaded_output/OUTPUT_MANIFEST.json').read_bytes()
    manifest = {r['name']: r for r in json.loads(manifest_raw)}
    cases_raw = (OLD / 'downloaded_output/CASE_INDEX.json').read_bytes()
    cases = json.loads(cases_raw)
    assert len(cases) == 177 and sum(c['states'] for c in cases) == 76984
    assert len({c['case_id'] for c in cases}) == 177
    for i, case in enumerate(cases):
        assert case['ordinal'] == i and case['group'] == 'development177'
        assert case['output'] == manifest[f'development_{i:03d}_POLICY_EVALUATION.json']
    assert sum(c['output']['bytes'] for c in cases) == 6922514
    assert max(c['output']['bytes'] for c in cases) == 137600
    metadata = {}
    roles = {
        'original_manifest': ('downloaded_output/OUTPUT_MANIFEST.json', 'OUTPUT_MANIFEST.json'),
        'original_case_index': ('downloaded_output/CASE_INDEX.json', 'CASE_INDEX.json'),
        'original_result': ('downloaded_output/RESULT.json', 'RESULT.json'),
        'original_protocol': ('PROTOCOL_FROZEN.json', 'PROTOCOL_FROZEN.json'),
        'original_H_status': ('execution/ORIGINAL_SCIENCE_STATUS_01.json', 'ORIGINAL_H_STATUS.json'),
        'original_H_read': ('execution/ORIGINAL_SCIENCE_LOG_READ_01.json', 'ORIGINAL_H_READ.json'),
        'original_H_request': ('execution/ORIGINAL_SCIENCE_REQUEST.json', 'ORIGINAL_H_REQUEST.json'),
    }
    for role, (src, name) in roles.items():
        raw = (OLD / src).read_bytes()
        with (dest / name).open('xb') as out:
            out.write(raw)
        metadata[role] = pin(REMOTE_NEW + '/metadata/' + name, raw)
    sealed = manifest['GLOBAL_FILTER_SEAL.json']
    metadata['original_global_seal'] = dict(path=REMOTE_OLD + '/filter_once/GLOBAL_FILTER_SEAL.json',
        bytes=sealed['bytes'], sha256=sealed['sha256'])
    payloads = [dict(case={k: c[k] for k in ('ordinal', 'case_id', 'group', 'split', 'states')},
        ref=dict(path=REMOTE_OLD + '/filter_once/' + c['output']['name'],
                 bytes=c['output']['bytes'], sha256=c['output']['sha256'])) for c in cases]
    result = dict(schema='hepta.saved-stoploss.fixed-inputs.v1', metadata=metadata,
        selected_roles=['E6_BASELINE'] + ['filtered_' + a for a in
            ('direct_q147', 'direct_belief49', 'direct_joint196', 'pgd20', 'pgd100', 'pgd500', 'pgd2000')],
        cases=payloads, payload_files=177, payload_bytes=6922514,
        maximum_payload_bytes=137600, original_seal=sealed,
        original_job='1a29d46afea-d253-976e',
        original_event='wsp0b80-old196-joint-gate-filter-development177-once-v1',
        metadata_bytes=sum(r['bytes'] for r in metadata.values()),
        parsed_actual_fraction_strings=0, actual_hinge_evaluations=0,
        model_DP_PMF_fit_calls=0)
    path = HERE / 'FIXED_INPUTS.json'
    with path.open('x') as out:
        json.dump(result, out, indent=2, sort_keys=True)
        out.write('\n')
    print(json.dumps(dict(files=177, payload_bytes=result['payload_bytes'],
        metadata_bytes=result['metadata_bytes'], manifest=pin(str(path), path.read_bytes()),
        actual_hinge_evaluations=0, model_DP_PMF_fit_calls=0)))


if __name__ == '__main__':
    main()
