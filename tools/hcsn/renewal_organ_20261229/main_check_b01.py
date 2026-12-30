"""Corroborate the upstream publication map. Never load private host paths from receipts."""
from pathlib import Path
from collections import Counter
from hashlib import sha1,sha256
import sys,json
ROOT='research/ndu_portfolio_continuation_20261229/natural_inputs/direct_stem_compatibility_v1'
def check(b):
    if not b:raise ValueError('publication map')
def inspect(root):
    d=root/ROOT
    m=(d/'PUBLIC_MEMBER_MAP_V1.json').read_bytes()
    mapping=json.loads(m)['members']
    seen=set()
    types=Counter()
    for x in mapping:
        n=Path(x['repository_path'])
        check(not n.is_absolute() and '..' not in n.parts and n not in seen)
        seen.add(n)
        p=(root/n).resolve()
        check(p.is_relative_to(root.resolve()))
        b=p.read_bytes()
        check(len(b)==x['bytes'] and sha256(b).hexdigest()==x['sha256'])
        check(sha1(b'blob %d\0'%len(b)+b).hexdigest()==x['git_blob_sha1'])
        types[x['mode']]+=1
    check(len(seen)==64)
    raw=(d/'actual/results/QUALIFICATION.json').read_bytes()
    q=json.loads(raw)
    v=q['result']
    c=json.loads((d/'observations/COMPACT_RESULT_OVERVIEW_V1.json').read_bytes())['collection']
    check(c['qual']['sha256']==sha256(raw).hexdigest() and c['qual']['bytes']==len(raw))
    check(c['passed'] and q['passed'] and v['passed'] and c['public_members']==len(seen))
    check(v['combined_meter']==v['expected_meter'])
    loads=v['load_receipts']+[v['child']['result']['loader']]
    check(v['actual_loader_calls']==len(loads)==4 and v['assigned_scalars']==37212*4)
    check(all(t['assigned_scalars']==37212 and t['cpu_rng_unchanged'] and
              t['artifact_all_bytes_verified'] for t in loads))
    keys=['actual_loader_calls','analytic_build_calls','assigned_scalars','backward_calls',
        'model_parameter_export_calls','native_calls','optimizer_steps','historical_payload_qualified',
        'cpu_rng_unchanged','quality_claim','total_rejection_cases','combined_meter']
    return dict(qualified_receipt=c['qual']['sha256'],member_map_sha256=sha256(m).hexdigest(),
        modes=dict(types),public_matched=len(seen),private_unexamined=c['private_members'],
        upstream_qualification={k:v[k] for k in keys})
if __name__=='__main__':print(json.dumps(inspect(Path(sys.argv[1])),sort_keys=True,indent=2))
