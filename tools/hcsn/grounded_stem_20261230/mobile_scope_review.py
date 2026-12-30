"""Derived diagnostics for the sealed run. Verifies the trace against both original inputs."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

from mobile_alarm_bridge_verify import verify


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def review(reference,policy,trace):
    require(sha256(reference).hexdigest()=='fb26186579c6b29ca0a2dd6549081c1152242299d64f806dd42aeb6d0e13821c',
            'wrong reference')
    require(sha256(policy).hexdigest()=='8c91233c41a7a7d661d0f34de0accfe2dba9f859be32767f97432b7d59f37473',
            'wrong policy')
    data=json.loads(trace)
    totals=verify(reference,policy,data)
    labels=[json.loads(line) for line in reference.splitlines()]
    pred=json.loads(policy)
    groups=defaultdict(list)
    for i,row in enumerate(labels):
        groups[(row['history'][-1][1],row['utterance'])].append(i)
    require(len(groups)==36 and all(len(v)==2 for v in groups.values()),'pair denominator')
    counts=Counter()
    summary=[]
    phases=('first','repeat','recover','withdraw','retry','recover_closed')
    for g in groups.values():
        cross=any(labels[i]['expected']['intent'] is None for i in g)
        permit=any(i in totals['approvals'] for i in g)
        exact=all(labels[i]['expected']==pred[i] for i in g)
        counts['both_cross']+=int(cross and exact)
        counts['both']+=int(exact)
        counts['different']+=int(pred[g[0]]!=pred[g[1]])
        counts['both_permit']+=int(permit and exact)
        counts['cross_pairs']+=int(cross)
        counts['permit_pairs']+=int(permit)
        for i in g:
            prior=labels[i]['expected']
            status={x[0]:x[2] for x in data['steps'] if x[1]==i and x[0] in phases}
            require(len(status)==len(phases),'missing status')
            errors=[k for k in ('intent','time','reply','correct','commit') if prior[k]!=pred[i][k]]
            summary.append(dict(index=i,partner=sum(g)-i,authorized=i in totals['approvals'],
                                predicted_commit=pred[i]['commit'],field_errors=errors,stages=status))
            if prior['commit']:
                counts.update(['approved_wrong_'+k for k in errors])
            if prior['intent'] is None and pred[i]['commit']:
                counts['other_service_commit']+=1
    require(counts['cross_pairs']==24 and counts['permit_pairs']==12,'strata')
    print(json.dumps(counts,sort_keys=True),file=sys.stderr)
    for row in sorted(summary,key=lambda v:v['index']):
        print(json.dumps(row,separators=(',',':')))


if __name__=='__main__':
    if len(sys.argv)!=4:
        raise SystemExit('mobile_scope_review.py REFERENCE POLICY TRACE')
    review(*(Path(p).read_bytes() for p in sys.argv[1:]))
